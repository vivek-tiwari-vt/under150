"""X-Twilio-Signature validation. Real code, cross-checked against twilio-python's RequestValidator
on Dec 13, 2026 (scripts/bench/check_signature_vs_sdk.py). ConversationRelay signs the initial
WebSocket handshake the same way as a webhook (onboarding docs, verified Dec 13): URL + no params.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
from urllib.parse import urlparse, urlunparse


def compute_signature(auth_token: str, url: str, params: dict[str, str] | None = None) -> str:
    data = url + "".join(f"{k}{v}" for k, v in sorted((params or {}).items()))
    mac = hmac.new(auth_token.encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(mac).decode()


def _port_variants(url: str) -> list[str]:
    """Twilio may sign with or without the default port; accept both, like the official helper."""
    p = urlparse(url)
    default = {"https": 443, "wss": 443, "http": 80, "ws": 80}.get(p.scheme)
    host = p.hostname or ""
    with_port = p._replace(netloc=f"{host}:{p.port or default}") if default else p
    without = p._replace(netloc=host)
    return list(dict.fromkeys([url, urlunparse(with_port), urlunparse(without)]))


def validate(auth_token: str, url: str, params: dict[str, str] | None, signature: str | None) -> bool:
    if not auth_token or not signature:
        return False
    return any(hmac.compare_digest(compute_signature(auth_token, u, params), signature) for u in _port_variants(url))
