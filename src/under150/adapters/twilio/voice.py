"""Outbound Twilio REST calls: 'Ring me' (outbound call) and recordings. Network code.
Every target passes domain.safety.validate_ring_target first (no emergency or short codes)."""
from __future__ import annotations

import httpx

API = "https://api.twilio.com/2010-04-01"


class TwilioVoice:
    def __init__(self, account_sid: str, auth_token: str, from_number: str,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._sid, self._from = account_sid, from_number
        self._http = httpx.AsyncClient(base_url=API, auth=(account_sid, auth_token), timeout=10, transport=transport)

    async def ring(self, to_e164: str, twiml_url: str, record: bool = False) -> str:
        """POST /Accounts/{sid}/Calls.json with To, From, Url, and optional explicit recording. Returns the CallSid.
        The caller must have run safety.validate_ring_target on to_e164."""
        data = {"To": to_e164, "From": self._from, "Url": twiml_url, "Method": "POST"}
        if record:
            data["Record"] = "true"
        r = await self._http.post(f"/Accounts/{self._sid}/Calls.json", data=data)
        r.raise_for_status()
        return r.json()["sid"]

    async def recording_url(self, call_sid: str) -> str | None:
        """GET /Accounts/{sid}/Recordings.json?CallSid=... -> media URL for the report player.
        The media URL needs auth: proxy it through our server, never expose credentials to the page."""
        r = await self._http.get(f"/Accounts/{self._sid}/Recordings.json", params={"CallSid": call_sid})
        r.raise_for_status()
        recs = r.json().get("recordings") or []
        if not recs:
            return None
        return f"{API}/Accounts/{self._sid}/Recordings/{recs[0]['sid']}.mp3"

    async def stream(self, media_url: str):
        """Yield the recording bytes with our credentials, for /api/report/{id}/audio."""
        if not media_url.startswith(f"{API}/Accounts/{self._sid}/Recordings/"):
            raise ValueError("refused: not one of our recordings")
        async with self._http.stream("GET", media_url) as r:
            r.raise_for_status()
            async for chunk in r.aiter_bytes():
                yield chunk

    async def aclose(self) -> None:
        await self._http.aclose()
