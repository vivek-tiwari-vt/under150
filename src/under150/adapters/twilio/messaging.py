"""SMS scorecard (nice-to-have). US 10DLC traffic must be A2P registered or it is blocked
(Twilio changelog, verified Dec 13, 2026), so this is off unless SMS_ENABLED=true (DECISIONS D7).
POST /Accounts/{sid}/Messages.json with To, From, Body (twilio.com/docs/messaging/api/message-resource,
read Dec 15, 2026). The number is checked like Ring me's and never logged or stored."""
from __future__ import annotations

import httpx

from under150.config import Settings
from under150.domain.safety import validate_ring_target

API = "https://api.twilio.com/2010-04-01"
MAX_BODY = 320


async def send_scorecard(settings: Settings, to: str, body: str,
                         transport: httpx.AsyncBaseTransport | None = None) -> str | None:
    """Returns the Message SID, or None when SMS is off. Raises ValueError for an emergency number, a short
    code, a partial number, a number off the tester allowlist, or a body over 320 characters."""
    if not settings.sms_enabled:
        return None
    to_e164 = validate_ring_target(to, set(settings.ring_me_allowlist) or None)
    if len(body) > MAX_BODY:
        raise ValueError(f"refused: text over {MAX_BODY} characters")
    sid = settings.twilio_account_sid
    async with httpx.AsyncClient(base_url=API, auth=(sid, settings.twilio_auth_token), timeout=10,
                                 transport=transport) as http:
        r = await http.post(f"/Accounts/{sid}/Messages.json",
                            data={"To": to_e164, "From": settings.twilio_phone_number, "Body": body})
        r.raise_for_status()
        return r.json()["sid"]
