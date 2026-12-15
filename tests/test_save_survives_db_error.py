"""A database error at the wrong moment must not lose a call: the practice call stays live so /end can be
retried, and a phone call keeps the transcript and events it already stored."""

import contextlib
import json
import sqlite3

import httpx
import pytest
from fastapi.testclient import TestClient

from under150.api import app as appmod
from under150.api import sim
from under150.store import repo
from test_relay_socket import connect, env, prompt, setup, until_last  # noqa: F401  (env is a fixture)


def _boom(*a, **k):
    raise sqlite3.OperationalError("disk I/O error")


@pytest.fixture
def sim_env(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "sim.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.chdir(tmp_path)
    sim.SESSIONS.clear()


async def test_a_failed_practice_save_keeps_the_call_for_a_retry(sim_env, monkeypatch):
    app = httpx.ASGITransport(app=appmod.app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=app, base_url="http://test") as c:
        sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).json()["session_id"]
        await c.post("/api/sim/turn", json={"session_id": sid, "text": "Is he breathing normally?", "t_ms": 3000})
        with monkeypatch.context() as m:
            m.setattr(repo, "save_events", _boom)  # fails after the call row and the transcript are written
            failed = await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 9000})
        assert failed.status_code >= 500
        assert sid in sim.SESSIONS and repo.get_call(appmod.db(), sid) is None  # nothing half-written
        retry = await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 9000})
        assert retry.status_code == 200 and retry.json()["report_id"] == sid
        rep = (await c.get(f"/api/report/{sid}")).json()
    assert rep["timeline"][0]["text"] == "Is he breathing normally?" and rep["events"]


def test_a_failed_rewrite_keeps_the_phone_calls_stored_turns(env, monkeypatch):  # noqa: F811  (env is a fixture)
    with contextlib.suppress(sqlite3.OperationalError), TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup(call_sid="CA77"))
        ws.send_text(prompt("Is he breathing normally?"))
        until_last(ws)
        ws.send_text(json.dumps({"type": "dtmf", "digit": "*"}))
        while json.loads(ws.receive_text())["type"] != "end":  # stored and scored before `end` goes out
            pass
        call_id = repo.call_by_sid(env, "CA77")["id"]
        stored = (repo.load_utterances(env, call_id), repo.load_events(env, call_id))
        assert stored[0] and stored[1]
        monkeypatch.setattr(repo, "save_events", _boom)  # the rewrite when the socket closes fails midway
    assert (repo.load_utterances(env, call_id), repo.load_events(env, call_id)) == stored
    assert repo.get_call(env, call_id)["end_reason"] == "trainee_ended"
