"""US10 memory, the two parts the PRD promised: a known trainee calling back hears a fixed in-character opener
("You again?") on the caller's first line only, and the debrief says which trap the call was picked to test,
only when the weakest-trap pick chose it. Both are fixed copy; no LLM decides either."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from under150 import config
from under150.adapters.llm.caller import caller_reply
from under150.adapters.twilio.signature import compute_signature
from under150.api import app as appmod
from under150.domain.caller_script import REPEAT_OPENERS
from under150.domain.debrief import TRAP_PICKED
from under150.domain.identity import trainee_id
from under150.domain.protocol import card_path, load_card
from under150.domain.scenario import initial_state, load_scenario
from under150.domain.session import CallSession
from under150.store import repo
from tests.test_relay_socket import WS, connect, prompt, setup, until_last

PHONE = "+13125550100"


def _session(sid: str, repeat: bool) -> CallSession:
    s = load_scenario(sid)
    return CallSession(
        scenario=s,
        card=load_card(card_path(s.call_type.value)),
        state=initial_state(s),
        seed="c1",
        repeat_caller=repeat,
    )


async def _first_chunk(ses, text, t_ms, settings):
    out = [c async for c in caller_reply(ses, ses.on_prompt(text, t_ms), t_ms, settings, guard_log=None)]
    return out[0]


async def test_a_repeat_caller_opens_her_first_line_with_a_fixed_opener_once(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "")
    settings = config.load()
    ses = _session("s1_gasping_bed", repeat=True)
    assert await _first_chunk(ses, "911, what is the address of your emergency?", 1000, settings) in REPEAT_OPENERS
    assert await _first_chunk(ses, "What's the address?", 5000, settings) not in REPEAT_OPENERS
    new = _session("s1_gasping_bed", repeat=False)
    assert await _first_chunk(new, "911, what is the address of your emergency?", 1000, settings) not in REPEAT_OPENERS


@pytest.mark.parametrize("sid", ["s1_gasping_bed", "s2_speakerphone", "s3_says_breathing", "st1_woke_up_this_way"])
def test_every_repeat_opener_passes_the_caller_guards_and_names_no_fact(sid):
    ses = _session(sid, repeat=True)
    facts = " ".join(f.text.lower() for f in ses.scenario.facts)
    for line in REPEAT_OPENERS:
        assert ses.guard(line, 0) is None, line
        assert not [w for w in line.lower().strip("?.!").replace(",", "").split() if len(w) > 4 and w in facts], line


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    monkeypatch.setenv("PUBLIC_WS_URL", WS)
    monkeypatch.setenv("SERVER_SALT", "pepper")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "r.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    return appmod.db()


def _relay_first_line(env, tid, sid):
    repo.create_call(env, "s1_gasping_bed", "dial_in", tid, sid)
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(call_sid=sid))
        ws.send_text(prompt("911, what is the address of your emergency?"))
        return until_last(ws)[0]["token"].strip()


def test_the_phone_line_greets_a_known_trainee_and_not_a_new_one(env):
    tid = trainee_id("pepper", PHONE)
    env.execute("INSERT INTO trainees(id) VALUES (?)", (tid,))
    assert _relay_first_line(env, tid, "CA" + "1" * 32) not in REPEAT_OPENERS  # first call ever
    env.execute("UPDATE calls SET end_reason = 'trainee_ended'")
    assert _relay_first_line(env, tid, "CA" + "2" * 32) in REPEAT_OPENERS  # called back
    assert _relay_first_line(env, None, "CA" + "3" * 32) not in REPEAT_OPENERS  # no trainee id: a browser call


async def _dial(frm, query=""):
    params = {"CallSid": "CA" + frm[-4:] + query[-2:], "From": frm, "To": "+13125550199"}
    url = f"https://line.example/twiml/voice{query}"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="https://line.example") as c:
        await c.post(
            f"/twiml/voice{query}", data=params, headers={"X-Twilio-Signature": compute_signature("tok", url, params)}
        )
    return params["CallSid"]


async def test_the_debrief_names_the_trap_only_when_the_pick_chose_it(env):
    tid = trainee_id("pepper", PHONE)
    env.execute("INSERT INTO trainees(id) VALUES (?)", (tid,))
    for i in range(2):
        env.execute("INSERT INTO calls(id, trainee_id, scenario_id) VALUES (?, ?, 's3_says_breathing')", (f"m{i}", tid))
        env.execute(
            "INSERT INTO feedback(call_id, kind, trap) VALUES (?, 'missed', 'breathing_yes_but_agonal')", (f"m{i}",)
        )
    picked = repo.call_by_sid(env, await _dial(PHONE))
    other = repo.call_by_sid(env, await _dial("+13125550111"))  # a new trainee: plain rotation
    named = repo.call_by_sid(env, await _dial(PHONE, "?scenario=s3_says_breathing"))  # Ring me named it: no pick
    line = TRAP_PICKED["breathing_yes_but_agonal"]
    for call, want in ((picked, True), (other, False), (named, False)):
        repo.save_utterance(env, call["id"], "trainee", 1000, "What's the address?")
        said = appmod.close_call(env, call["id"], "trainee_ended")
        report = repo.load_report(env, call["id"])
        assert (line in said) is want, said
        assert report.get("picked_trap", "absent") == (
            {"trap": "breathing_yes_but_agonal", "line": line} if want else "absent"
        )
    assert set(TRAP_PICKED) >= {t for traps in ("MISSED_TRAP", "TRAP_LINE_TRAPS") for t in _traps(traps)}
    json.dumps(report)


def _traps(name):
    from under150.domain import debrief

    out = set()
    for v in getattr(debrief, name).values():
        out |= {v} if isinstance(v, str) else set(v)
    return out
