"""Outbound Twilio REST calls: 'Ring me' (outbound call) and recordings. Network code.
Every target passes domain.safety.validate_ring_target first (no emergency or short codes)."""
from __future__ import annotations

import httpx

API = "https://api.twilio.com/2010-04-01"


class TwilioVoice:
    def __init__(self, account_sid: str, auth_token: str, from_number: str) -> None:
        self._sid, self._from = account_sid, from_number
        self._http = httpx.AsyncClient(base_url=API, auth=(account_sid, auth_token), timeout=10)

    async def ring(self, to_e164: str, twiml_url: str, record: bool = True) -> str:
        """POST /Accounts/{sid}/Calls.json with To, From, Url, Record. Returns the CallSid."""
        raise NotImplementedError("Phase 3: US2 ring me")

    async def recording_url(self, call_sid: str) -> str | None:
        """GET /Accounts/{sid}/Recordings.json?CallSid=... -> media URL for the report player.
        The media URL needs auth: proxy it through our server, never expose credentials to the page."""
        raise NotImplementedError("Phase 3")
