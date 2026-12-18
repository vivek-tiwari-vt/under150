"""What the line has cost on Twilio today and this month, and how many calls it took (D44).

  uv run python scripts/usage_report.py                 # print the numbers
  uv run python scripts/usage_report.py --max-today 5   # exit 1 if today's Twilio spend is over 5 (account currency)

Reads the Twilio Usage Records API (twilio.com/docs/usage/api/usage-record, read Dec 18, 2026): the Today and
ThisMonth subresources with Category=totalprice. Signs in with TWILIO_API_KEY_SID + TWILIO_API_KEY_SECRET when
set (a key can be revoked alone), else TWILIO_ACCOUNT_SID + TWILIO_AUTH_TOKEN. Never prints a credential.
LLM spend is not here: the provider's own dashboard and spend limit are the source for that. This prints the
count of caller lines in the local database as a rough guide to LLM use, when that database exists.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sqlite3
import sys
import urllib.error
import urllib.request

API = "https://api.twilio.com/2010-04-01/Accounts/{sid}/Usage/Records/{span}.json?Category={category}"


def total_price(body: dict) -> tuple[float, str]:
    """(price, unit) of the first usage record; (0, usd) when Twilio returns none for the span."""
    rows = body.get("usage_records") or []
    if not rows:
        return 0.0, "usd"
    return float(rows[0].get("price") or 0), rows[0].get("price_unit") or "usd"


def over_limit(price: float, limit: float | None) -> bool:
    return limit is not None and price > limit


def _get(sid: str, user: str, secret: str, span: str, category: str) -> dict:
    req = urllib.request.Request(API.format(sid=sid, span=span, category=category))
    req.add_header("Authorization", "Basic " + base64.b64encode(f"{user}:{secret}".encode()).decode())
    with urllib.request.urlopen(req, timeout=20) as r:  # noqa: S310 - fixed https host above
        return json.load(r)


def _local_counts(path: str) -> str | None:
    if not os.path.exists(path):
        return None
    conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        calls = conn.execute("SELECT kind, COUNT(*) FROM calls GROUP BY kind ORDER BY 2 DESC").fetchall()
        lines = conn.execute("SELECT COUNT(*) FROM utterances WHERE speaker = 'caller'").fetchone()[0]
    except sqlite3.Error:
        return None
    finally:
        conn.close()
    return f"local database: {', '.join(f'{n} {k}' for k, n in calls) or 'no calls'}; {lines} caller lines"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--max-today", type=float, help="exit 1 when today's Twilio spend is above this")
    args = ap.parse_args()
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass
    sid = os.environ.get("TWILIO_ACCOUNT_SID", "")
    user, secret = os.environ.get("TWILIO_API_KEY_SID", ""), os.environ.get("TWILIO_API_KEY_SECRET", "")
    if not (user and secret):
        user, secret = sid, os.environ.get("TWILIO_AUTH_TOKEN", "")
    if not (sid and user and secret):
        print("usage report: set TWILIO_ACCOUNT_SID and an API key or the auth token; nothing checked")
        return 2
    try:
        today, unit = total_price(_get(sid, user, secret, "Today", "totalprice"))
        month, _ = total_price(_get(sid, user, secret, "ThisMonth", "totalprice"))
        calls = (_get(sid, user, secret, "Today", "calls").get("usage_records") or [{}])[0]
    except urllib.error.HTTPError as e:
        print(f"usage report: Twilio answered {e.code}; check the account sid and key")
        return 2
    except (urllib.error.URLError, TimeoutError, ValueError) as e:
        print(f"usage report: could not reach Twilio ({type(e).__name__})")
        return 2
    print(f"Twilio today: {today:.2f} {unit}; this month: {month:.2f} {unit}")
    print(f"Twilio calls today: {calls.get('count') or 0} calls, {calls.get('usage') or 0} minutes")
    if local := _local_counts(os.environ.get("DATABASE_PATH", "./under150.db")):
        print(local)
    if over_limit(today, args.max_today):
        print(f"OVER LIMIT: today's spend {today:.2f} is above {args.max_today:.2f} {unit}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
