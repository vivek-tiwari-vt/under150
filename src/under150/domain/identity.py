"""Trainee identity. Phone numbers are never stored: only hmac_sha256(SERVER_SALT, number). Pure."""

from __future__ import annotations

import hashlib
import hmac


def trainee_id(server_salt: str, phone_e164: str) -> str:
    if not server_salt:
        raise ValueError("SERVER_SALT is required")
    return "t_" + hmac.new(server_salt.encode(), phone_e164.encode(), hashlib.sha256).hexdigest()[:20]
