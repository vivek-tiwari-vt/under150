"""US1: a trainee dials the number, hears the disclaimer, and the scenario starts with the trainee speaking."""
import httpx
import pytest

from under150.adapters.twilio.signature import compute_signature
from under150.api.app import app, db

URL = "http://test/twiml/voice"


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "d.db"))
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


async def test_rotation_and_kind(env):
    seen = set()
    for i in range(3):
        params = {"CallSid": f"CA{i}"}
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            r = await c.post("/twiml/voice?kind=ring_me", data=params,
                             headers={"X-Twilio-Signature": compute_signature("tok", URL + "?kind=ring_me", params)})
        assert r.status_code == 200 and '<Parameter name="call_kind" value="ring_me"/>' in r.text
        seen.add(r.text.split('name="scenario_id" value="')[1].split('"')[0])
    assert seen == {"s1_gasping_bed", "s2_speakerphone", "s3_says_breathing"}


async def test_unknown_kind_falls_back_to_dial_in(env):
    params = {"CallSid": "CA1"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post("/twiml/voice?kind=evil", data=params,
                         headers={"X-Twilio-Signature": compute_signature("tok", URL + "?kind=evil", params)})
    assert '<Parameter name="call_kind" value="dial_in"/>' in r.text


def test_pick_prefers_weakest_trap():
    from under150.domain.pick import pick_scenario
    traps = {"s1_gasping_bed": ["agonal_breathing"], "s2_speakerphone": [], "s3_says_breathing": ["agonal_breathing"]}
    picks = {pick_scenario(n, weakest_trap="agonal_breathing", traps_by_scenario=traps) for n in range(4)}
    assert picks == {"s1_gasping_bed", "s3_says_breathing"}
    assert pick_scenario(1, weakest_trap="unknown", traps_by_scenario=traps) == "s2_speakerphone"

async def test_retry_preserves_scenario_and_does_not_advance_rotation(env):
    def sign(params):
        return compute_signature("tok", URL, params)

    first = {"CallSid": "CA1"}
    second = {"CallSid": "CA2"}
    before = await _post(first, sign(first))
    after = await _post(first, sign(first))
    another = await _post(second, sign(second))
    assert before.status_code == after.status_code == another.status_code == 200
    assert before.text == after.text and another.text != before.text
    assert db().execute("SELECT count(*) FROM calls").fetchone()[0] == 2


async def test_missing_call_sid_creates_no_orphan(env):
    p = {"From": "+13125550100"}
    r = await _post(p, compute_signature("tok", URL, p))
    assert r.status_code == 400
    assert db().execute("SELECT count(*) FROM calls").fetchone()[0] == 0
