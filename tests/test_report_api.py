"""Issue #11: the web report API, recording proxy and contest button."""

import httpx
import pytest

from under150.api import app as appmod
from under150.domain.clock import compute_intervals
from under150.domain.debrief import tagged_feedback
from under150.store import repo


@pytest.fixture
def conn(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "r.db"))
    for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN"):
        monkeypatch.setenv(k, "")
    return appmod.db()


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test")


def _saved_call(conn, s1, card, make_event):
    cid = repo.create_call(conn, "s1_gasping_bed", "dial_in", "t_abc", "CA77")
    evs = [
        make_event("asked_address", 2, "911, what is the address?"),
        make_event("recognized_arrest", 112),
        make_event("instructed_floor", 125),
        make_event("instructed_hands", 140),
        make_event("instructed_push", 151),
    ]
    repo.save_events(conn, cid, evs)
    repo.save_utterance(conn, cid, "trainee", 2000, "911, what is the address?")
    iv = compute_intervals(evs, s1.compressions_require)
    repo.save_feedback(conn, cid, tagged_feedback(s1, evs, iv, card))
    repo.finish_call(conn, cid, iv, "trainee_ended")
    return cid


async def test_report_payload(conn, s1, card, make_event):
    cid = _saved_call(conn, s1, card, make_event)
    async with _client() as c:
        r = (await c.get(f"/api/report/{cid}")).json()
        assert (await c.get("/api/report/nope")).status_code == 404
    assert r["intervals"]["recognition_ms"] == 112_000 and r["targets"]["recognition_ms"] == 90_000
    assert all(f["quoted_line"] == card[f["protocol_line_id"]].text for f in r["feedback"])
    assert r["recording_url"] == f"/api/report/{cid}/audio"
    assert "CA77" not in str(r) and "t_abc" not in str(r)  # no Twilio ids, no trainee id


async def test_contest_is_logged(conn, s1, card, make_event):
    cid = _saved_call(conn, s1, card, make_event)
    async with _client() as c:
        assert (await c.post(f"/api/report/{cid}/contest", json={"event_index": 1, "note": "too early"})).json() == {
            "ok": True
        }
        assert (await c.post(f"/api/report/{cid}/contest", json={"event_index": 42})).status_code == 400
        assert (await c.post(f"/api/report/{cid}/contest", json={"event_index": "1"})).status_code == 400
        assert (await c.post("/api/report/nope/contest", json={"event_index": 0})).status_code == 404
    assert '"contested_event": "recognized_arrest"' in repo.contests_as_eval_cases(conn)[0]


async def test_audio_proxy_keeps_credentials(conn, s1, card, make_event, monkeypatch):
    cid = _saved_call(conn, s1, card, make_event)
    async with _client() as c:
        assert (await c.get(f"/api/report/{cid}/audio")).status_code == 404  # no Twilio account set
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC_test")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "secret-token")
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.path.endswith("Recordings.json"):
            return httpx.Response(200, json={"recordings": [{"sid": "RE1"}]})
        return httpx.Response(200, content=b"ID3fake-mp3")

    real = appmod.TwilioVoice.__init__
    monkeypatch.setattr(
        appmod.TwilioVoice,
        "__init__",
        lambda self, a, t, f: real(self, a, t, f, transport=httpx.MockTransport(handler)),
    )
    async with _client() as c:
        r = await c.get(f"/api/report/{cid}/audio")
    assert r.status_code == 200 and r.content == b"ID3fake-mp3" and r.headers["content-type"] == "audio/mpeg"
    assert "secret-token" not in str(r.headers) and all("authorization" in q.headers for q in seen)


def test_report_page_escapes_call_text():
    from pathlib import Path

    js = (Path(__file__).resolve().parents[1] / "web" / "report.js").read_text()
    assert (
        "Protocol line ${esc(f.protocol_line_id)}" in js
        and "${esc(e.utterance)}" in js
        and "${esc(f.evidence_text)}" in js
    )
