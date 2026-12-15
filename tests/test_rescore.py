"""Re-score audit (Law 2): every stored call, replayed through the engine, gives back its stored events and clock."""

import httpx
import pytest

from under150.api import app as appmod
from under150.api import sim
from under150.domain.models import EventType, ProtocolEvent
from under150.store import repo
from under150.store.rescore import rescore
from tests.test_drill import S1_CALL


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "rescore.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    sim.SESSIONS.clear()


async def _call(c, scenario, turns, end_ms, **start):
    sid = (await c.post("/api/sim/start", json={"scenario_id": scenario, **start})).json()["session_id"]
    for t, text in turns:
        await c.post("/api/sim/turn", json={"session_id": sid, "text": text, "t_ms": t})
    await c.post("/api/sim/end", json={"session_id": sid, "t_ms": end_ms})
    return sid


async def _seed():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test") as c:
        parent = await _call(c, "s1_gasping_bed", S1_CALL, 150_000)
        await _call(
            c,
            "s5_dropped_call",
            [
                (2_000, "What is the address?"),
                (9_000, "Is he awake?"),
                (15_000, "Is he breathing normally?"),
                (40_000, "This is cardiac arrest."),
            ],
            50_000,
        )
        await _call(c, "s6_bystander", [(2_000, "What is the address?"), (9_000, "What apartment?")], 20_000)
        await _call(c, "ch1_cant_speak_diner", [(2_000, "Can he speak or cough?")], 10_000)
        d = (await c.post("/api/sim/start", json={"drill_of": parent})).json()["session_id"]
        await c.post("/api/sim/turn", json={"session_id": d, "text": "This is cardiac arrest.", "t_ms": 4_000})
        await c.post("/api/sim/end", json={"session_id": d, "t_ms": 6_000})
        await _call(c, "s1_gasping_bed", [(1_000, "Are you a bot?")], 2_000)  # a safety exit: nothing to re-score
    return parent


async def test_every_stored_call_rescores_identically():
    await _seed()
    out = rescore(appmod.db())
    assert out["calls"] == 5 and out["identical"] == 5 and out["drift"] == []


async def test_a_changed_score_is_reported_with_what_moved():
    parent = await _seed()
    conn = appmod.db()
    repo.save_events(
        conn,
        parent,
        [
            ProtocolEvent(
                type=EventType.INSTRUCTED_CONTINUE, t_ms=140_000, utterance="push", detector="rule", rule_id="planted"
            )
        ],
    )
    conn.execute("UPDATE calls SET recognition_ms = 1 WHERE id = ?", (parent,))
    out = rescore(conn)
    assert out["identical"] == 4
    [d] = out["drift"]
    assert d["call_id"] == parent and d["stored_only"] == ["instructed_continue@140000:planted"]
    assert d["replayed_only"] == [] and d["clock"] == {"recognition_ms": [1, 110_000]}
