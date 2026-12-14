"""US2: 'Ring me' calls a tester's phone, behind an access code, never an emergency number."""
import httpx

from under150.api.app import app


async def _ring(payload):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        return await c.post("/api/ring-me", json=payload)


async def test_refuses_emergency_number(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "judge-2027")
    r = await _ring({"to": "911", "access_code": "judge-2027"})
    assert r.status_code == 400


async def test_wrong_code(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "judge-2027")
    r = await _ring({"to": "+13125550100", "access_code": "nope"})
    assert r.status_code == 403


async def test_places_call(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "judge-2027")
    calls = []

    async def fake_ring(self, to_e164, twiml_url, record=True):
        calls.append(to_e164)
        return "CA_fake"

    monkeypatch.setattr("under150.adapters.twilio.voice.TwilioVoice.ring", fake_ring)
    r = await _ring({"to": "+1 312 555 0100", "access_code": "judge-2027"})
    assert r.status_code == 200 and calls == ["+13125550100"]
