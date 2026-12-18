"""US10 memory: the debrief says which trap the call was picked to test, only when the weakest-trap pick chose
it. Fixed copy; no LLM decides it. The caller never greets a returning trainee (removed Dec 17)."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from under150.adapters.twilio.signature import compute_signature
from under150.api import app as appmod
from under150.domain.debrief import TRAP_PICKED
from under150.domain.identity import trainee_id
from under150.store import repo
from tests.test_relay_socket import WS, connect, prompt, setup, until_last

PHONE = "+13125550100"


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


def test_a_known_trainee_calling_back_gets_no_special_greeting(env):
    """Removed Dec 17: "Oh, it's you again" told a trainee the caller knew them; a scared caller would not."""
    tid = trainee_id("pepper", PHONE)
    env.execute("INSERT INTO trainees(id) VALUES (?)", (tid,))
    first = _relay_first_line(env, tid, "CA" + "1" * 32)
    env.execute("UPDATE calls SET end_reason = 'trainee_ended'")
    assert "again" not in first.lower()
    assert "again" not in _relay_first_line(env, tid, "CA" + "2" * 32).lower()  # called back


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
