"""D38: background clips between the caller's lines on the phone."""

import json
import wave

import httpx
from fastapi.testclient import TestClient

from tests.test_relay_socket import connect, env, prompt, setup, until_last  # noqa: F401  (env is a fixture)
from under150.api import app as appmod
from under150.domain.ambience import cue_for
from under150.domain.models import Cue
from under150.domain.safety import BREAK_CHARACTER
from under150.domain.scenario import SCENARIOS, initial_state, load_scenario

AUDIO = appmod.WEB / "audio"


def test_every_clip_a_scenario_names_is_committed_short_and_small():
    clips = {c.clip for f in SCENARIOS.glob("*.json") for c in load_scenario(f.stem).ambience}
    assert clips == set(Cue.model_fields["clip"].annotation.__args__)
    for clip in clips:
        p = AUDIO / f"{clip}.wav"
        with wave.open(str(p)) as w:
            assert w.getframerate() == 8000 and w.getnchannels() == 1
            assert 1.0 <= w.getnframes() / 8000 <= 3.0, clip
        assert p.stat().st_size < 64_000, clip


def test_a_turn_cue_repeats_and_a_compressions_cue_fires_only_while_compressing():
    fi1, s1 = load_scenario("fi1_kitchen_fire_grandfather"), load_scenario("s1_gasping_bed")
    st = initial_state(fi1)
    assert [cue_for(fi1, st, n) for n in range(1, 8)] == [
        "smoke_alarm",
        None,
        None,
        "smoke_alarm",
        None,
        None,
        "smoke_alarm",
    ]
    st = initial_state(s1)
    assert cue_for(s1, st, 2) is None
    on = [cue_for(s1, st.model_copy(update={"compressing": True, "compress_turns": n}), 9) for n in range(1, 7)]
    assert on == [None, "siren_far", None, None, "siren_near", None]
    assert cue_for(s1, st.model_copy(update={"compressing": False, "compress_turns": 2}), 9) is None


def test_at_most_one_cue_per_turn():
    s = load_scenario("s1_gasping_bed").model_copy(
        update={"ambience": [Cue(clip="siren_far", on="turn", at=1), Cue(clip="siren_near", on="turn", at=1)]}
    )
    assert cue_for(s, initial_state(s), 1) == "siren_far"


def test_the_clips_are_served():
    with TestClient(appmod.app) as c:
        r = c.get("/audio/smoke_alarm.wav")
    assert r.status_code == 200 and r.headers["content-type"] in {"audio/wav", "audio/x-wav"}


def test_a_clip_follows_the_spoken_line_by_absolute_url_and_is_preemptible(env):  # noqa: F811
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(scenario_id="fi1_kitchen_fire_grandfather"))
        ws.send_text(prompt("911, what is the address of your emergency?"))
        turn = until_last(ws)
        after = json.loads(ws.receive_text())
    assert turn[-1] == {"type": "text", "token": "", "last": True, "interruptible": True}
    assert after == {
        "type": "play",
        "source": "https://line.example/audio/smoke_alarm.wav",
        "loop": 1,
        "preemptible": True,
        "interruptible": True,
    }


def test_no_clip_with_the_break_character_line(env):  # noqa: F811
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(scenario_id="fi1_kitchen_fire_grandfather"))
        ws.send_text(prompt("Are you a real person?"))
        frames = [json.loads(ws.receive_text()) for _ in range(2)]
    assert frames[0]["token"] == BREAK_CHARACTER and frames[1]["type"] == "end"


async def test_the_simulator_never_gets_a_clip_frame(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "s.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://t") as c:
        sid = (await c.post("/api/sim/start", json={"scenario_id": "fi1_kitchen_fire_grandfather"})).json()
        r = await c.post(
            "/api/sim/turn",
            headers={"Accept": "application/x-ndjson"},
            json={"session_id": sid["session_id"], "text": "What's the address?", "t_ms": 3000},
        )
    assert "audio/" not in r.text


def _interrupt(text):
    return json.dumps({"type": "interrupt", "utteranceUntilInterrupt": text, "durationUntilInterruptMs": 900})


def _heard(env, utterance):  # noqa: F811
    from under150.store import repo

    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(scenario_id="fi1_kitchen_fire_grandfather"))
        ws.send_text(prompt("911, what is the address of your emergency?"))
        until_last(ws)
        assert json.loads(ws.receive_text())["type"] == "play"
        ws.send_text(_interrupt(utterance))  # the socket then closes: the call is stored
    call = repo.call_by_sid(env, "CA00000000000000000000000000000001")
    return next(u for u in repo.load_utterances(env, call["id"]) if u.speaker.value == "caller")


def test_an_empty_interrupt_after_a_clip_leaves_the_line_heard_in_full(env):  # noqa: F811
    """Unverified on a live call: what Twilio reports when the trainee cuts a clip, not the line."""
    u = _heard(env, "")
    assert u.heard_text is None and u.text


def test_a_real_prefix_after_a_clip_still_marks_what_was_heard(env):  # noqa: F811
    u = _heard(env, "Oh")
    assert u.heard_text == "Oh"


def test_an_empty_heard_line_never_goes_to_the_llm_as_an_empty_message():
    from tests.test_emotion_tags import _session
    from under150.adapters.llm import caller

    ses = _session("s1_gasping_bed")
    ses.accept_caller_line("He's not waking up.", 1000)
    ses.on_interrupt("", 1200)
    assert all(m["content"] for m in caller.messages(ses))
