"""#7: the ConversationRelay socket, driven with Starlette's TestClient.

Frame shapes come from twilio.com/docs/voice/conversationrelay/websocket-messages (read Dec 14, 2026),
NOT from a live capture: tests/fixtures/live_samples/ is still empty. Unverified until a real call:
- that the handshake signature is computed over the bare wss URL with no params (SPONSOR_TECH says so),
- that a `text` frame with last=true followed at once by `end` is spoken in full before the session ends,
- the exact `info` / `error` payloads Twilio sends on a live call.
"""

import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from under150.adapters.twilio.signature import compute_signature
from under150.api import app as appmod
from under150.domain.safety import BREAK_CHARACTER
from under150.store import repo

WS = "wss://line.example/ws/relay"


@pytest.fixture
def env(monkeypatch, tmp_path):
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    monkeypatch.setenv("PUBLIC_WS_URL", WS)
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "r.db"))
    monkeypatch.setenv("LLM_API_KEY", "")  # scripted caller lines: no network
    return appmod.db()


def setup(call_sid="CA00000000000000000000000000000001", scenario_id="s1_gasping_bed"):
    return json.dumps(
        {
            "type": "setup",
            "sessionId": "VX00000000000000000000000000000000",
            "accountSid": "ACXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX",
            "parentCallSid": "",
            "callSid": call_sid,
            "from": "+15550000000",
            "to": "+15550000001",
            "forwardedFrom": "",
            "callType": "PSTN",
            "callerName": "Real Person",
            "direction": "inbound",
            "callStatus": "RINGING",
            "customParameters": {"scenario_id": scenario_id, "call_kind": "dial_in"},
        }
    )


def prompt(text, last=True):
    return json.dumps({"type": "prompt", "voicePrompt": text, "lang": "en-US", "last": last, "turnState": "end"})


def until_last(ws):
    """Caller text frames up to the one with last=true."""
    out = []
    while True:
        f = json.loads(ws.receive_text())
        out.append(f)
        if f["type"] != "text" or f["last"]:
            return out


def connect(client, sig=None):
    return client.websocket_connect(
        "/ws/relay", headers={"X-Twilio-Signature": sig or compute_signature("tok", WS, {})}
    )


def test_unsigned_handshake_is_refused(env):
    with TestClient(appmod.app) as c, pytest.raises(WebSocketDisconnect):
        with connect(c, sig="bad") as ws:
            ws.receive_text()


def test_a_call_end_to_end_then_the_star_key_debrief(env, monkeypatch):
    clock = iter(range(0, 10_000, 1))  # each read of the clock is one more second
    import under150.adapters.twilio.relay as relay

    real_serve = relay.serve
    monkeypatch.setattr(relay, "serve", lambda *a, **k: real_serve(*a, clock=lambda: next(clock), **k))
    cid = repo.create_call(env, "s1_gasping_bed", "dial_in", None, "CA00000000000000000000000000000001")
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup())
        ws.send_text(
            json.dumps({"type": "info", "name": "configUpdated", "value": {"session": {"ttsLanguage": "en-US"}}})
        )
        ws.send_text("{not json")  # untrusted frames never kill the call
        ws.send_text(prompt("911 what is the addr", last=False))  # partial: ignored
        ws.send_text(prompt("911, what is the address of your emergency?"))
        first = until_last(ws)
        assert first[0]["type"] == "text" and not first[0]["last"] and first[0]["token"].strip()  # filler first
        assert first[-1] == {"type": "text", "token": "", "last": True, "interruptible": True} and len(first) >= 3
        for line in (
            "Is he breathing normally?",
            "That's not normal breathing, this is cardiac arrest.",
            "Pull him off the bed onto the floor.",
            "Heel of your hand in the center of his chest. Push hard and fast.",
        ):
            ws.send_text(prompt(line))
            until_last(ws)
        ws.send_text(
            json.dumps({"type": "interrupt", "utteranceUntilInterrupt": "Okay. One", "durationUntilInterruptMs": 460})
        )
        ws.send_text(json.dumps({"type": "dtmf", "digit": "*"}))
        f = json.loads(ws.receive_text())
        assert f["type"] == "end" and json.loads(f["handoffData"])["reason"] == "trainee_ended"
    report = repo.load_report(env, cid)
    assert report["end_reason"] == "trainee_ended"
    assert report["intervals"]["recognition_ms"] is not None and report["intervals"]["first_compression_ms"] is not None
    assert [u["speaker"] for u in report["timeline"]][:2] == ["trainee", "caller"]
    assert report["timeline"][-1]["heard_text"] == "Okay. One"  # the interrupt cut the last caller line
    assert report["feedback"]


def test_real_emergency_breaks_character_and_is_not_scored(env):
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(call_sid="CA2"))
        ws.send_text(prompt("I need help, my husband is really not breathing"))
        f = json.loads(ws.receive_text())
        assert f["type"] == "text" and f["token"] == BREAK_CHARACTER and f["last"] and not f["interruptible"]
        assert json.loads(json.loads(ws.receive_text())["handoffData"])["reason"] == "break_character"
    call = repo.call_by_sid(env, "CA2")  # no /twiml/voice row: the socket stored one
    assert call["end_reason"] == "break_character" and repo.load_report(env, call["id"])["feedback"] == []


def test_a_hangup_with_nothing_said_is_not_debriefed_as_a_miss(env):
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(call_sid="CA3", scenario_id="../../etc/passwd"))  # unknown id: the rotation's first
    call = repo.call_by_sid(env, "CA3")
    assert call["scenario_id"] == "s1_gasping_bed" and call["end_reason"] == "no_speech"
    assert repo.load_report(env, call["id"])["feedback"] == []


def test_the_trainee_cuts_in_while_the_caller_is_still_talking(env, monkeypatch):
    """A slow LLM reply: the filler goes out at once; an interrupt stops the rest and records what was heard."""
    import asyncio

    async def slow(ses, action, t_ms, settings):
        said = ["Oh God, okay."]
        try:
            yield said[0]
            await asyncio.sleep(30)
            said.append("This line is never spoken.")
            yield said[-1]
        finally:
            ses.accept_caller_line(" ".join(said), t_ms)

    monkeypatch.setattr(appmod, "caller_reply", slow)
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(call_sid="CA4"))
        ws.send_text(prompt("What's the address?"))
        assert json.loads(ws.receive_text())["token"].startswith("Oh God")
        ws.send_text(
            json.dumps({"type": "interrupt", "utteranceUntilInterrupt": "Oh God", "durationUntilInterruptMs": 300})
        )
        ws.send_text(json.dumps({"type": "dtmf", "digit": "*"}))
        assert json.loads(ws.receive_text())["type"] == "end"  # no stray caller text after the cut
    report = repo.load_report(env, repo.call_by_sid(env, "CA4")["id"])
    caller = [u for u in report["timeline"] if u["speaker"] == "caller"]
    assert caller == [{"speaker": "caller", "t_ms": caller[0]["t_ms"], "text": "Oh God, okay.", "heard_text": "Oh God"}]


def test_capture_saves_one_redacted_frame_per_type(env, monkeypatch, tmp_path):
    monkeypatch.setenv("RELAY_CAPTURE_DIR", str(tmp_path / "cap"))
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(call_sid="CA5"))
        ws.send_text(json.dumps({"type": "dtmf", "digit": "*"}))
        ws.receive_text()
    saved = json.loads((tmp_path / "cap" / "setup.json").read_text())
    assert "accountSid" not in saved and saved["from"] == saved["to"] == "+15550000000" and saved["callerName"] == ""
    assert (tmp_path / "cap" / "dtmf.json").exists()


def test_a_silent_open_line_ends_at_six_minutes(env, monkeypatch):
    """No prompt ever comes: the socket's own timer ends the call with max_duration (Twilio bills an open line)."""
    times = iter([0.0] + [400.0] * 50)  # setup at 0 s, every later clock read is 6:40
    import under150.adapters.twilio.relay as relay

    real_serve = relay.serve
    monkeypatch.setattr(relay, "serve", lambda *a, **k: real_serve(*a, clock=lambda: next(times), **k))
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(call_sid="CA6"))
        f = json.loads(ws.receive_text())
        assert f["type"] == "end" and json.loads(f["handoffData"])["reason"] == "max_duration"
    assert repo.call_by_sid(env, "CA6")["end_reason"] == "no_speech"  # nothing said: not scored either


def test_reality_check_keeps_no_turns_events_or_report(env):
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(call_sid="CA_privacy"))
        ws.send_text(prompt("What is the address?"))
        until_last(ws)
        ws.send_text(prompt("This is a real emergency"))
        assert json.loads(ws.receive_text())["token"] == BREAK_CHARACTER
        assert json.loads(ws.receive_text())["type"] == "end"
    call = repo.call_by_sid(env, "CA_privacy")
    for table in ("utterances", "events", "feedback"):
        assert env.execute(f"SELECT count(*) FROM {table} WHERE call_id = ?", (call["id"],)).fetchone()[0] == 0
    with TestClient(appmod.app) as c:
        assert c.get(f"/api/report/{call['id']}").status_code == 404
        assert c.get(f"/api/report/{call['id']}/audio").status_code == 404
        assert c.post(f"/api/report/{call['id']}/contest", json={"event_index": 0}).status_code == 404
        payload = {"CallSid": "CA_privacy", "SessionStatus": "completed"}
        sig = compute_signature("tok", "https://line.example/twiml/after", payload)
        response = c.post("/twiml/after", data=payload, headers={"X-Twilio-Signature": sig})
        assert BREAK_CHARACTER in response.text


def test_simulator_reality_check_cannot_save_prior_turns(env):
    with TestClient(appmod.app) as c:
        sid = c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"}).json()["session_id"]
        for stamp, words in ((500, "What is the address?"), (1000, "This is a real emergency")):
            c.post("/api/sim/turn", json={"session_id": sid, "text": words, "t_ms": stamp})
        result = c.post("/api/sim/end", json={"session_id": sid, "t_ms": 1500}).json()
        assert result["reason"] == "break_character" and result["report_id"] is None
        assert c.get(f"/api/report/{sid}").status_code == 404
    for table in ("utterances", "events", "feedback"):
        assert env.execute(f"SELECT count(*) FROM {table} WHERE call_id = ?", (sid,)).fetchone()[0] == 0


def test_fixture_capture_never_copies_text_or_unknown_fields(tmp_path):
    from under150.adapters.twilio.relay import capture_to, parse_inbound

    capture = capture_to(str(tmp_path))
    frames = [
        dict(json.loads(setup(call_sid="private-identifier")), other_field="private-extra"),
        {"type": "prompt", "voicePrompt": "private-spoken", "last": False, "lang": "en-US"},
        {"type": "interrupt", "utteranceUntilInterrupt": "private-interrupt", "durationUntilInterruptMs": 24},
        {"type": "error", "description": "private-error"},
        {"type": "info", "name": "private-key", "value": {"data": "private-value"}},
    ]
    for frame in frames:
        raw = json.dumps(frame)
        capture(parse_inbound(raw), raw)
        saved = (tmp_path / f"{frame['type']}.json").read_text()
        assert "private-" not in saved
        assert parse_inbound(saved).type == frame["type"]
