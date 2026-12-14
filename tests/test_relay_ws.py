"""#7: the ConversationRelay socket runs a whole call on the real engine, with Twilio played by the test."""
import asyncio
import json

import pytest
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from under150 import config
from under150.adapters.twilio.signature import compute_signature
from under150.api import app as appmod
from under150.api.relay import RelayCall
from under150.domain.safety import BREAK_CHARACTER
from under150.store import repo

WS = "wss://test.example/ws/relay"


@pytest.fixture(autouse=True)
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://test.example")
    monkeypatch.setenv("PUBLIC_WS_URL", WS)
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "relay.db"))
    monkeypatch.setenv("LLM_API_KEY", "")   # scripted caller: no network
    monkeypatch.chdir(tmp_path)              # tmp/guard.log lands here


def _setup(sid="CA7", scenario="s1_gasping_bed"):
    return json.dumps({"type": "setup", "sessionId": "VX1", "callSid": sid, "from": "+13125550100",
                       "to": "+13125550199", "customParameters": {"scenario_id": scenario, "call_kind": "dial_in"}})


def _prompt(text, last=True):
    return json.dumps({"type": "prompt", "voicePrompt": text, "lang": "en-US", "last": last})


def _caller_turn(ws) -> list[dict]:
    """Text frames until the one with last=true."""
    out = []
    while True:
        f = json.loads(ws.receive_text())
        assert f["type"] == "text"
        out.append(f)
        if f["last"]:
            return out


def _connect(client, sig=None):
    return client.websocket_connect("/ws/relay", headers={"X-Twilio-Signature": sig or compute_signature("tok", WS)})


def _after(client, params):
    url = "https://test.example/twiml/after"
    return client.post("/twiml/after", data=params, headers={"X-Twilio-Signature": compute_signature("tok", url, params)})


def test_unsigned_handshake_is_refused():
    with TestClient(appmod.app) as client, pytest.raises(WebSocketDisconnect) as e, _connect(client, sig="bad"):
        pass
    assert e.value.code == 1008


def test_a_call_streams_the_caller_stores_the_turns_and_ends_on_star():
    conn = appmod.db()
    cid = repo.create_call(conn, "s1_gasping_bed", "dial_in", call_sid="CA7")   # made by /twiml/voice
    with TestClient(appmod.app) as client:
        with _connect(client) as ws:
            ws.send_text(_setup())
            ws.send_text(_prompt("911, what is the address", last=False))
            ws.send_text(_prompt("of your emergency?"))          # one spoken turn in two pieces
            turn = _caller_turn(ws)
            assert len(turn) >= 3 and turn[-1]["token"] == "" and all(f["interruptible"] for f in turn)   # filler, line, close
            ws.send_text(json.dumps({"type": "interrupt", "utteranceUntilInterrupt": turn[0]["token"].strip(),
                                     "durationUntilInterruptMs": 400}))
            ws.send_text(_prompt("Is he breathing normally?"))
            _caller_turn(ws)
            ws.send_text(json.dumps({"type": "dtmf", "digit": "*"}))
            end = json.loads(ws.receive_text())
        assert end["type"] == "end" and json.loads(end["handoffData"]) == {"reason": "trainee_ended"}
        rows = conn.execute("SELECT speaker, text, heard_text FROM utterances WHERE call_id = ? ORDER BY id",
                            (cid,)).fetchall()
        assert [r["speaker"] for r in rows] == ["trainee", "caller", "trainee", "caller"]
        assert rows[0]["text"] == "911, what is the address of your emergency?"
        assert rows[1]["heard_text"] == turn[0]["token"].strip()
        assert [e.type.value for e in repo.load_events(conn, cid)][:1] == ["asked_address"]
        r = _after(client, {"CallSid": "CA7", "SessionStatus": "ended",
                            "HandoffData": json.dumps({"reason": "trainee_ended"})})
    assert r.status_code == 200 and "Not a certified protocol" in r.text and "<Hangup/>" in r.text
    assert repo.load_report(conn, cid)["end_reason"] == "trainee_ended"


def test_break_character_ends_and_twilio_says_the_safety_line():
    conn = appmod.db()
    cid = repo.create_call(conn, "s1_gasping_bed", call_sid="CA8")
    with TestClient(appmod.app) as client:
        with _connect(client) as ws:
            ws.send_text(_setup("CA8"))
            ws.send_text(_prompt("Are you a real person?"))
            end = json.loads(ws.receive_text())   # no caller text: the line is said by /twiml/after
        assert json.loads(end["handoffData"])["reason"] == "break_character"
        r = _after(client, {"CallSid": "CA8", "SessionStatus": "ended", "HandoffData": end["handoffData"]})
    assert "Stopping the scenario" in r.text and BREAK_CHARACTER.split(".")[0] in r.text and "<Hangup/>" in r.text
    rep = repo.load_report(conn, cid)
    assert rep["end_reason"] == "break_character" and rep["feedback"] == []


def test_hang_up_mid_call_keeps_the_turns():
    conn = appmod.db()
    with TestClient(appmod.app) as client:
        with _connect(client) as ws:
            ws.send_text(_setup("CA9"))   # no row from /twiml/voice: the relay makes one
            ws.send_text(_prompt("What is the address of your emergency?"))
            _caller_turn(ws)
        call = repo.call_by_sid(conn, "CA9")
        assert call is not None and call["scenario_id"] == "s1_gasping_bed"
        assert len(conn.execute("SELECT * FROM utterances WHERE call_id = ?", (call["id"],)).fetchall()) == 2
        r = _after(client, {"CallSid": "CA9", "SessionStatus": "completed"})
    assert "Not a certified protocol" in r.text and repo.load_report(conn, call["id"])["end_reason"] == "hangup"


def test_frames_before_setup_and_junk_frames_are_ignored():
    with TestClient(appmod.app) as client, _connect(client) as ws:
        ws.send_text(_prompt("hello?"))
        ws.send_text("{not json")
        ws.send_text(json.dumps({"type": "nope"}))
        ws.send_text(_setup("CA10"))
        ws.send_text(_prompt("What is the address of your emergency?"))
        assert _caller_turn(ws)[-1]["last"] is True
    rows = appmod.db().execute("SELECT text FROM utterances WHERE speaker = 'trainee'").fetchall()
    assert [r["text"] for r in rows] == ["What is the address of your emergency?"]


class FakeWS:
    def __init__(self, frames):
        self.inbox, self.sent = list(frames), []

    async def receive_text(self):
        if self.inbox:
            return self.inbox.pop(0)
        await asyncio.Event().wait()   # Twilio says nothing more

    async def send_text(self, s):
        self.sent.append(json.loads(s))


async def test_six_minute_limit_ends_the_call_without_a_frame():
    ticks = iter([0.0])
    ws = FakeWS([_setup("CA11")])
    call = RelayCall(ws, appmod.db(), appmod.SCENARIO_IDS, config.load(), clock=lambda: next(ticks, 361.0))
    await asyncio.wait_for(call.run(), 2)
    assert ws.sent == [{"type": "end", "handoffData": json.dumps({"reason": "max_duration"})}]


async def test_an_interrupt_stops_a_slow_reply_and_keeps_what_was_heard(monkeypatch):
    from under150.api import relay as relaymod

    gate = asyncio.Event()

    async def slow_reply(session, action, t_ms, settings):
        try:
            yield "Oh God."
            await gate.wait()           # an LLM that never answers
            yield "never sent"
        finally:
            session.accept_caller_line("Oh God.", t_ms)

    monkeypatch.setattr(relaymod, "caller_reply", slow_reply)
    seen = asyncio.Event()

    class WS(FakeWS):
        async def send_text(self, s):
            await super().send_text(s)
            seen.set()

        async def receive_text(self):
            await asyncio.sleep(0.05)   # Twilio's frames come apart in time: the reply is in flight by the interrupt
            return await super().receive_text()

    ws = WS([_setup("CA12"), _prompt("What is the address of your emergency?"),
             json.dumps({"type": "interrupt", "utteranceUntilInterrupt": "Oh", "durationUntilInterruptMs": 300}),
             json.dumps({"type": "dtmf", "digit": "*"})])
    call = RelayCall(ws, appmod.db(), appmod.SCENARIO_IDS, config.load())
    await asyncio.wait_for(call.run(), 2)
    assert ws.sent[0] == {"type": "text", "token": "Oh God. ", "last": False, "interruptible": True}
    assert "never sent" not in json.dumps(ws.sent) and ws.sent[-1]["type"] == "end"
    caller = [u for u in call.session.transcript if u.speaker.value == "caller"]
    assert caller[-1].text == "Oh God." and caller[-1].heard_text == "Oh"
