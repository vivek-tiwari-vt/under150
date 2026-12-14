"""Issue #7: through the real FastAPI entry points, with fictional Twilio frames and no provider calls."""
import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from under150.adapters.twilio.signature import compute_signature
from under150.api import app as appmod, relay_ws
from under150.domain.safety import BREAK_CHARACTER
from under150.store import repo

BASE = "https://line.example"
WS = "wss://line.example/ws/relay"
HEADERS = {"X-Twilio-Signature": compute_signature("test-token", WS)}


@pytest.fixture
def client(monkeypatch, tmp_path):
    for key, value in {
        "DATABASE_PATH": str(tmp_path / "test.db"), "TWILIO_AUTH_TOKEN": "test-token",
        "PUBLIC_BASE_URL": BASE, "PUBLIC_WS_URL": WS, "LLM_API_KEY": "", "CALLER_MODEL_ID": "",
    }.items():
        monkeypatch.setenv(key, value)
    with TestClient(appmod.app, base_url=BASE) as c:
        yield c


def post(client, path, data):
    return client.post(path, data=data,
                       headers={"X-Twilio-Signature": compute_signature("test-token", BASE + path, data)})


def setup(ws, call_sid="CA_train", **params):
    ws.send_json({"type": "setup", "sessionId": "VX_train", "callSid": call_sid,
                  "customParameters": params})


def prompt(ws, text, last=True):
    ws.send_json({"type": "prompt", "voicePrompt": text, "last": last})


def read_turn(ws):
    frames = []
    while True:
        frame = ws.receive_json()
        assert frame["type"] == "text"
        frames.append(frame["token"])
        if frame["last"]:
            return "".join(frames).strip()


def test_signed_dial_in_partial_prompt_and_star_reach_report(client):
    xml = post(client, "/twiml/voice", {"CallSid": "CA_train"}).text
    assert xml.index("<Say>") < xml.index("<Connect")
    with client.websocket_connect("/ws/relay", headers=HEADERS) as ws:
        setup(ws)
        prompt(ws, "This is a real emergency", last=False)
        prompt(ws, "What is the address?")
        assert read_turn(ws)
        ws.send_json({"type": "dtmf", "digit": "*"})
        end = ws.receive_json()
        assert end["type"] == "end" and json.loads(end["handoffData"])["reason"] == "trainee_ended"
    row = repo.call_by_sid(appmod.db(), "CA_train")
    assert row["end_reason"] == "trainee_ended"
    after = post(client, "/twiml/after", {"CallSid": "CA_train", "HandoffData": end["handoffData"]})
    assert after.status_code == 200 and "<Say>" in after.text
    report = client.get(f"/api/report/{row['id']}").json()
    trainees = [x["text"] for x in report["timeline"] if x["speaker"] == "trainee"]
    assert trainees == ["What is the address?"]
    assert any(e["type"] == "asked_address" for e in report["events"])


def test_interrupt_cancels_in_flight_generation(client, monkeypatch):
    cancelled = []

    async def blocked(session, action, t_ms, settings):
        try:
            yield "Please help."
            await asyncio.Event().wait()
        finally:
            cancelled.append(True)
            session.accept_caller_line("Please help.", t_ms)

    monkeypatch.setattr(relay_ws, "caller_reply", blocked)
    post(client, "/twiml/voice", {"CallSid": "CA_train"})
    with client.websocket_connect("/ws/relay", headers=HEADERS) as ws:
        setup(ws)
        prompt(ws, "Can you hear me?")
        assert ws.receive_json()["token"].strip() == "Please help."
        ws.send_json({"type": "interrupt", "utteranceUntilInterrupt": "Please"})
        ws.send_json({"type": "dtmf", "digit": "*"})
        assert ws.receive_json()["type"] == "end"
    row = repo.call_by_sid(appmod.db(), "CA_train")
    report = repo.load_report(appmod.db(), row["id"])
    assert cancelled == [True]
    assert report["timeline"][-1]["heard_text"] == "Please"


@pytest.mark.parametrize("case", ["missing-signature", "no-setup", "unknown-call", "mismatched-scenario"])
def test_invalid_socket_is_refused(client, case):
    post(client, "/twiml/voice", {"CallSid": "CA_train"})
    if case == "missing-signature":
        with pytest.raises(WebSocketDisconnect) as exc, client.websocket_connect("/ws/relay"):
            pytest.fail("socket authenticated without a signature")
    else:
        with client.websocket_connect("/ws/relay", headers=HEADERS) as ws:
            if case == "no-setup":
                prompt(ws, "Hello?")
            elif case == "unknown-call":
                setup(ws, "CA_unknown")
            else:
                setup(ws, scenario_id="unexpected")
            with pytest.raises(WebSocketDisconnect) as exc:
                ws.receive_json()
    assert exc.value.code == 1008
    row = repo.call_by_sid(appmod.db(), "CA_train")
    assert not row["end_reason"]


def test_reality_check_uses_fixed_twiml_and_stores_no_transcript(client):
    post(client, "/twiml/voice", {"CallSid": "CA_train"})
    with client.websocket_connect("/ws/relay", headers=HEADERS) as ws:
        setup(ws)
        prompt(ws, "This is a real emergency")
        end = ws.receive_json()
        assert end["type"] == "end" and json.loads(end["handoffData"])["reason"] == "break_character"
    row = repo.call_by_sid(appmod.db(), "CA_train")
    assert row["end_reason"] == "break_character"
    assert repo.load_report(appmod.db(), row["id"])["timeline"] == []
    assert client.get(f"/api/report/{row['id']}").status_code == 404
    after = post(client, "/twiml/after", {"CallSid": "CA_train"})
    assert BREAK_CHARACTER in after.text and "<Hangup/>" in after.text


def test_provider_failure_never_reads_a_score(client):
    post(client, "/twiml/voice", {"CallSid": "CA_train"})
    with client.websocket_connect("/ws/relay", headers=HEADERS) as ws:
        setup(ws)
        ws.send_json({"type": "error", "description": "fictional provider error"})
        end = ws.receive_json()
        assert json.loads(end["handoffData"])["reason"] == "failed"
    result = post(client, "/twiml/after", {"CallSid": "CA_train", "HandoffData": end["handoffData"]})
    assert "ended before scoring" in result.text
    row = repo.call_by_sid(appmod.db(), "CA_train")
    assert repo.load_report(appmod.db(), row["id"])["feedback"] == []


def test_disconnect_stops_and_keeps_completed_turn(client):
    post(client, "/twiml/voice", {"CallSid": "CA_train"})
    with client.websocket_connect("/ws/relay", headers=HEADERS) as ws:
        setup(ws)
        prompt(ws, "Can you hear me?")
        assert read_turn(ws)
    row = repo.call_by_sid(appmod.db(), "CA_train")
    assert row["end_reason"] == "hangup"
    assert len(repo.load_report(appmod.db(), row["id"])["timeline"]) == 2
