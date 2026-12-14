"""US1: a trainee dials the number, hears the disclaimer, and the scenario starts with the trainee speaking."""
import httpx
import pytest

from under150.adapters.twilio.signature import compute_signature
from under150.api.app import app

URL = "http://test/twiml/voice"


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://test")
    monkeypatch.setenv("PUBLIC_WS_URL", "wss://test/ws/relay")


async def _post(params, sig):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        return await c.post("/twiml/voice", data=params, headers={"X-Twilio-Signature": sig})


async def test_signed_call_gets_disclaimer_then_relay(env):
    params = {"CallSid": "CA1", "From": "+13125550100", "To": "+13125550199"}
    r = await _post(params, compute_signature("tok", URL, params))
    assert r.status_code == 200 and "<Say>Training line." in r.text and "<ConversationRelay" in r.text
    assert 'name="scenario_id"' in r.text


async def test_unsigned_call_is_refused(env):
    r = await _post({"CallSid": "CA1"}, "bad")
    assert r.status_code == 403
