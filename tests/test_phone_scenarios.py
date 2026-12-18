"""The phone line can run any library scenario (curveballs stay simulator only, D22): Ring me and the browser
call name one; a plain dial-in draws from PHONE_ROTATION. Unknown ids fall back, logged, never an error to
the caller. Each scenario's caller voice comes from its voice_env, one of two configured voices."""

import logging

import httpx
import pytest

from under150.adapters.twilio.signature import compute_signature
from under150.api.app import app

URL = "http://test/twiml/voice"


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "d.db"))
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://test")
    monkeypatch.setenv("PUBLIC_WS_URL", "wss://test/ws/relay")
    monkeypatch.setenv("CALLER_VOICE_ID", "voice-one")
    monkeypatch.setenv("CALLER_VOICE_ID_2", "voice-two")


async def _voice(query="", form=None):
    form = {"CallSid": "CA1", **(form or {})}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post(
            "/twiml/voice" + query,
            data=form,
            headers={"X-Twilio-Signature": compute_signature("tok", URL + query, form)},
        )
    assert r.status_code == 200
    return r.text


def _sid(body):
    return body.split('name="scenario_id" value="')[1].split('"')[0]


async def test_ring_me_runs_the_scenario_it_names(env):
    body = await _voice("?kind=ring_me&scenario=st1_woke_up_this_way")
    assert _sid(body) == "st1_woke_up_this_way"


async def test_a_browser_call_runs_the_scenario_in_its_connect_params(env):
    body = await _voice("?kind=browser", {"From": "client:browser-ab12", "scenario_id": "fi2_trapped_bedroom"})
    assert _sid(body) == "fi2_trapped_bedroom"


@pytest.mark.parametrize("bad", ["nope", "s4_hard_to_calm", "../../etc/passwd", "S1_GASPING_BED"])
async def test_an_unknown_or_simulator_only_id_falls_back_with_a_log_line(env, bad, caplog):
    caplog.set_level(logging.WARNING)
    body = await _voice("?kind=ring_me", {"scenario_id": bad})
    assert _sid(body) in {"s1_gasping_bed", "s2_speakerphone", "s3_says_breathing"}
    assert "<Say>Training line." in body
    assert any("unknown scenario" in r.getMessage() for r in caplog.records)
    assert bad not in body


async def test_dial_in_draws_from_the_configured_rotation(env, monkeypatch):
    monkeypatch.setenv("PHONE_ROTATION", "st2_says_just_tired, nope, dv1_whispering_bathroom")
    seen = {_sid(await _voice()) for _ in range(4)}
    assert seen == {"st2_says_just_tired", "dv1_whispering_bathroom"}


async def test_a_rotation_with_no_known_id_keeps_the_default(env, monkeypatch):
    monkeypatch.setenv("PHONE_ROTATION", "nope,also_nope")
    seen = {_sid(await _voice()) for _ in range(3)}
    assert seen == {"s1_gasping_bed", "s2_speakerphone", "s3_says_breathing"}


async def test_each_scenario_speaks_in_its_own_configured_voice(env):
    assert 'voice="voice-one"' in await _voice("?kind=ring_me&scenario=s1_gasping_bed")
    assert 'voice="voice-two"' in await _voice("?kind=ring_me&scenario=ch2_coughing_then_worse")


async def test_ring_me_passes_a_known_scenario_into_the_call_url(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "code-s")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    urls = []

    async def fake_ring(self, to_e164, twiml_url, record=True):
        urls.append(twiml_url)
        return "CA_fake5678"

    monkeypatch.setattr("under150.adapters.twilio.voice.TwilioVoice.ring", fake_ring)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        for sid in ("od1_roommate_gurgling", "x&kind=harness"):
            r = await c.post("/api/ring-me", json={"to": "+13125550133", "access_code": "code-s", "scenario_id": sid})
            assert r.status_code == 200
    assert urls == [
        "https://line.example/twiml/voice?kind=ring_me&scenario=od1_roommate_gurgling",
        "https://line.example/twiml/voice?kind=ring_me",
    ]


async def test_the_library_phone_flag_and_the_twiml_check_agree(env):
    """web/common.js used to copy the simulator-only list; it reads `phone` now. Both come from one source."""
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        cards = (await c.get("/api/scenarios")).json()
    assert {type(x.get("phone")) for x in cards} == {bool}
    for card in cards:
        ran = _sid(await _voice(f"?kind=ring_me&scenario={card['id']}")) == card["id"]
        assert ran is card["phone"], card["id"]
    assert {x["id"] for x in cards if not x["phone"]} == {"s4_hard_to_calm", "s5_dropped_call", "s6_bystander"}


# Every phone caller's gender, by name. CALLER_VOICE_ID is the female voice, CALLER_VOICE_ID_2 the male one (D38).
GENDER = {
    "Priya": "f", "Dev": "m", "Renee": "f", "Tom": "m", "Mei": "f", "Luis": "m", "Jordan": "f", "Kayla": "f",
    "Teresa": "f", "Marcus": "m", "Ana": "f", "Dolores": "f", "Andre": "m", "Ray": "m", "Gloria": "f", "Sam": "m",
}  # fmt: skip


def test_each_caller_speaks_in_the_voice_of_their_gender():
    """The first real call had a son on the female slot. A new scenario's caller must be added here."""
    from under150.domain.scenario import SCENARIOS, load_scenario

    slot = {"f": "CALLER_VOICE_ID", "m": "CALLER_VOICE_ID_2"}
    for f in sorted(SCENARIOS.glob("*.json")):
        s = load_scenario(f.stem)
        people = [s.caller, *([s.curveball.bystander] if s.curveball and s.curveball.bystander else [])]
        for p in people:
            assert p.voice_env == slot[GENDER[p.name]], (s.id, p.name, p.voice_env)
