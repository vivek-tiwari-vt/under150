"""Check a deployed training line in one command, with no Twilio spend. Standard library only.

    uv run python scripts/smoke_live.py https://under150-XXXX.onrender.com

Needs TWILIO_AUTH_TOKEN (from the environment or the repo's .env) to sign one webhook request; the token is
never printed. Prints a pass/fail table and exits 1 if any check fails.
Side effects on the line: one stored call row of kind "harness" with no end (the signed TwiML request), and two
wrong-code tries on the access-code gate (a third run within 10 minutes may see 429, which still counts as
refused).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import http.client
import os
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from under150.domain.safety import DISCLAIMER  # noqa: E402  (pure module: no network, no env)

TIMEOUT_S = 15
STATIC = {"/": "no-cache", "/trainer": "no-cache", "/styles.css": "public, max-age=3600"}


def auth_token() -> str:
    if token := os.environ.get("TWILIO_AUTH_TOKEN"):
        return token
    env = ROOT / ".env"
    for line in env.read_text().splitlines() if env.exists() else []:
        key, _, value = line.partition("=")
        if key.strip() == "TWILIO_AUTH_TOKEN":
            return value.strip().strip("'\"")
    return ""


def sign(token: str, url: str, params: dict[str, str]) -> str:
    """X-Twilio-Signature: HMAC-SHA1 over the URL plus the sorted params, base64 (as Twilio signs webhooks)."""
    data = url + "".join(f"{k}{v}" for k, v in sorted(params.items()))
    return base64.b64encode(hmac.new(token.encode(), data.encode(), hashlib.sha1).digest()).decode()


def fetch(url: str, data: dict | bytes | None = None, headers: dict | None = None):
    """(status, headers, body bytes); an HTTP error status is a result, not an exception."""
    body = urllib.parse.urlencode(data).encode() if isinstance(data, dict) else data
    req = urllib.request.Request(url, data=body, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers, e.read()


def check_health(base: str, _pub: str, _tok: str) -> tuple[bool, str]:
    status, _, body = fetch(f"{base}/healthz")
    return status == 200 and b'"ok":true' in body.replace(b" ", b""), f"{status}"


def check_unsigned_twiml(base: str, _pub: str, _tok: str) -> tuple[bool, str]:
    status, _, _ = fetch(f"{base}/twiml/voice", {"CallSid": "CAsmokeunsigned"})
    return status == 403, f"{status} (want 403)"


def check_signed_twiml(base: str, pub: str, tok: str) -> tuple[bool, str]:
    if not tok:
        return False, "no TWILIO_AUTH_TOKEN in the environment or .env"
    path = "/twiml/voice?kind=harness"
    params = {"CallSid": "CAsmoke" + secrets.token_hex(13)}
    status, _, body = fetch(base + path, params, {"X-Twilio-Signature": sign(tok, pub + path, params)})
    if status != 200:
        return False, f"{status} (403: the token or PUBLIC_BASE_URL on the server differs from this run's)"
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return False, "not XML"
    say, connect = root.find("Say"), root.find("Connect")
    relay = connect.find("ConversationRelay") if connect is not None else None
    if relay is None:
        return False, "no <Connect><ConversationRelay> (server says: " + " ".join(root.itertext())[:80] + ")"
    ws = urllib.parse.urlparse(relay.get("url", ""))
    problems = [
        *(["disclaimer missing"] if say is None or say.text != DISCLAIMER else []),
        *(["<Connect> has no action"] if not connect.get("action") else []),
        *(
            [f"relay url {ws.scheme}://{ws.hostname}{ws.path}"]
            if (ws.scheme, ws.hostname, ws.path) != ("wss", urllib.parse.urlparse(pub).hostname, "/ws/relay")
            else []
        ),
    ]
    return not problems, "; ".join(problems) or "disclaimer, wss on this host, action URL"


def check_unsigned_socket(base: str, _pub: str, _tok: str) -> tuple[bool, str]:
    u = urllib.parse.urlparse(base)
    conn = (http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection)(
        u.netloc, timeout=TIMEOUT_S
    )
    try:
        conn.request(
            "GET",
            "/ws/relay",
            headers={
                "Upgrade": "websocket",
                "Connection": "Upgrade",
                "Sec-WebSocket-Version": "13",
                "Sec-WebSocket-Key": base64.b64encode(secrets.token_bytes(16)).decode(),
            },
        )
        status = conn.getresponse().status
    finally:
        conn.close()
    return status != 101 and status < 500, f"{status} (want a refusal, not 101 Switching Protocols)"


def check_static(base: str, _pub: str, _tok: str) -> tuple[bool, str]:
    bad = []
    for path, cache in STATIC.items():
        status, h, _ = fetch(base + path, headers={"Accept-Encoding": "gzip"})
        if status != 200 or h.get("Content-Encoding") != "gzip" or h.get("Cache-Control") != cache:
            bad.append(f"{path}: {status} {h.get('Content-Encoding')} {h.get('Cache-Control')}")
    return not bad, "; ".join(bad) or ", ".join(STATIC)


def check_gates(base: str, _pub: str, _tok: str) -> tuple[bool, str]:
    got = {}
    for path in ("/api/voice-token", "/api/ring-me"):
        got[path], _, _ = fetch(base + path, b"{}", {"Content-Type": "application/json"})
    return all(s in (403, 429) for s in got.values()), ", ".join(
        f"{p} {s}" for p, s in got.items()
    ) + " (want 403 or 429)"


CHECKS = [
    ("healthz answers 200", check_health),
    ("unsigned TwiML webhook refused", check_unsigned_twiml),
    ("signed TwiML webhook connects the relay", check_signed_twiml),
    ("unsigned /ws/relay handshake refused", check_unsigned_socket),
    ("pages gzipped with cache headers", check_static),
    ("voice token and Ring me need the code", check_gates),
]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("base_url", help="where to reach the line, e.g. https://under150-XXXX.onrender.com")
    ap.add_argument("--public-url", help="PUBLIC_BASE_URL on the server, if it differs from base_url")
    args = ap.parse_args(argv)
    base = args.base_url.rstrip("/")
    pub = (args.public_url or base).rstrip("/")
    tok = auth_token()
    rows = []
    for name, check in CHECKS:
        try:
            ok, detail = check(base, pub, tok)
        except OSError as e:  # refused, timeout, TLS: the check failed, the rest still run
            ok, detail = False, f"{type(e).__name__}: {e}"[:120]
        rows.append((ok, name, detail))
    width = max(len(n) for _, n, _ in rows)
    for ok, name, detail in rows:
        print(f"{'PASS' if ok else 'FAIL'}  {name:<{width}}  {detail}")
    failed = sum(not ok for ok, _, _ in rows)
    print(f"\n{len(rows) - failed}/{len(rows)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
