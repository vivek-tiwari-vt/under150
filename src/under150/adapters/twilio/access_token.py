"""Twilio Access Token (an HS256 JWT) for the Voice JavaScript SDK. Stdlib only, no twilio package.
Format: twilio.com/docs/iam/access-tokens and /docs/voice/sdks ("Decoded AccessToken payload")."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def voice_token(
    account_sid: str,
    api_key_sid: str,
    api_key_secret: str,
    app_sid: str,
    identity: str,
    ttl: int = 600,
    now: int | None = None,
) -> str:
    """Outgoing-only grant to one TwiML App. Signed with the API key secret, which never leaves the server."""
    now = int(time.time()) if now is None else now
    head = {"alg": "HS256", "typ": "JWT", "cty": "twilio-fpa;v=1"}
    body = {
        "jti": f"{api_key_sid}-{now}",
        "iss": api_key_sid,
        "sub": account_sid,
        "iat": now,
        "exp": now + ttl,
        "grants": {"identity": identity, "voice": {"outgoing": {"application_sid": app_sid}}},
    }
    signing = ".".join(_b64(json.dumps(p, separators=(",", ":")).encode()) for p in (head, body))
    return f"{signing}.{_b64(hmac.new(api_key_secret.encode(), signing.encode(), hashlib.sha256).digest())}"
