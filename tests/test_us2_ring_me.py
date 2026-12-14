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


async def test_allowlist_rate_limit_and_ring_url(monkeypatch):
    from under150.api import app as appmod
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "code-b")
    monkeypatch.setenv("RING_ME_ALLOWLIST", "+13125550100")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    monkeypatch.setattr(appmod, "_ring_log", __import__("collections").defaultdict(__import__("collections").deque))
    urls = []

    async def fake_ring(self, to_e164, twiml_url, record=True):
        urls.append(twiml_url)
        return "CA_fake1234"

    monkeypatch.setattr("under150.adapters.twilio.voice.TwilioVoice.ring", fake_ring)
    assert (await _ring({"to": "+13125550111", "access_code": "code-b"})).status_code == 400   # not allowlisted
    codes = [(await _ring({"to": "+13125550100", "access_code": "code-b"})).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert urls[0] == "https://line.example/twiml/voice?kind=ring_me"


async def test_no_code_configured_refuses_everyone(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "")
    assert (await _ring({"to": "+13125550100", "access_code": ""})).status_code == 403


async def test_twilio_rest_call_shape():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"], seen["body"] = str(request.url), request.content.decode()
        return httpx.Response(201, json={"sid": "CA0123456789"})

    from under150.adapters.twilio.voice import TwilioVoice
    v = TwilioVoice("AC_test", "tok", "+13125550199", transport=httpx.MockTransport(handler))
    assert await v.ring("+13125550100", "https://line.example/twiml/voice?kind=ring_me") == "CA0123456789"
    assert seen["url"].endswith("/Accounts/AC_test/Calls.json")
    assert "To=%2B13125550100" in seen["body"] and "Record=" not in seen["body"]
    await v.ring("+13125550100", "https://line.example/twiml/voice?kind=ring_me", record=True)
    assert "Record=true" in seen["body"]
    await v.aclose()


async def test_twilio_failure_is_not_echoed(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "code-c")

    async def boom(self, to_e164, twiml_url, record=True):
        raise httpx.HTTPStatusError("secret body", request=None, response=None)

    monkeypatch.setattr("under150.adapters.twilio.voice.TwilioVoice.ring", boom)
    r = await _ring({"to": "+13125550100", "access_code": "code-c"})
    assert r.status_code == 502 and "secret" not in r.text
