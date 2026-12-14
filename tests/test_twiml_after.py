"""Issue #9: /twiml/after speaks the cited debrief; a break_character end uses fixed notice without scoring."""
import json

import httpx
import pytest

from under150.adapters.twilio.signature import compute_signature
from under150.api import app as appmod
from under150.domain.safety import BREAK_CHARACTER, NOT_A_PROTOCOL
from under150.store import repo

URL = "http://test/twiml/after"


@pytest.fixture
def conn(monkeypatch, tmp_path):
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "http://test")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "t.db"))
    return appmod.db()


async def _post(params, sig=None):
    sig = sig or compute_signature("tok", URL, params)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test") as c:
        return await c.post("/twiml/after", data=params, headers={"X-Twilio-Signature": sig})


async def test_debrief_speaks_both_times(conn, make_event):
    cid = repo.create_call(conn, "s1_gasping_bed", call_sid="CA9")
    repo.save_events(conn, cid, [make_event("asked_address", 2), make_event("recognized_arrest", 112),
                                 make_event("instructed_floor", 125), make_event("instructed_hands", 140),
                                 make_event("instructed_push", 151)])
    r = await _post({"CallSid": "CA9", "SessionStatus": "ended",
                     "HandoffData": json.dumps({"reason": "trainee_ended"})})
    assert r.status_code == 200 and "1:52" in r.text and "2:31" in r.text and "<Hangup/>" in r.text
    assert NOT_A_PROTOCOL.replace("'", "&#x27;") in r.text or "Not a certified protocol" in r.text
    report = repo.load_report(conn, cid)
    assert report["end_reason"] == "trainee_ended" and report["feedback"]
    assert (await _post({"CallSid": "CA9", "SessionStatus": "ended", "HandoffData": json.dumps({"reason": "trainee_ended"})})).status_code == 200
    assert len(repo.load_report(conn, cid)["feedback"]) == len(report["feedback"])   # retry is idempotent


async def test_break_character_plays_fixed_notice_then_hangs_up(conn):
    r = await _post({"CallSid": "CA9", "HandoffData": json.dumps({"reason": "break_character"})})
    assert r.status_code == 200 and BREAK_CHARACTER in r.text and NOT_A_PROTOCOL not in r.text and "<Hangup/>" in r.text


async def test_unknown_call_and_bad_signature(conn):
    r = await _post({"CallSid": "CAx", "SessionStatus": "completed"})
    assert r.status_code == 200 and "Not a certified protocol" in r.text
    assert (await _post({"CallSid": "CAx"}, sig="bad")).status_code == 403
