"""Drill the miss through the API: a report offers its first slip, a drill replays the real call up to it,
and the drill gets its own cited mini-debrief with before and after times."""
import httpx
import pytest

from under150.api import app as appmod
from under150.api import sim
from tests.test_drill import S1_CALL


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "drill.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.chdir(tmp_path)
    sim.SESSIONS.clear()


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test")


async def _late_call(c):
    sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).json()["session_id"]
    for t, text in S1_CALL:
        assert (await c.post("/api/sim/turn", json={"session_id": sid, "text": text, "t_ms": t})).status_code == 200
    await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 150_000})
    return sid


async def test_report_offers_the_first_slip_and_the_drill_scores_only_that_step():
    async with _client() as c:
        parent = await _late_call(c)
        rep = (await c.get(f"/api/report/{parent}")).json()
        m = rep["drill_moment"]
        assert m["target"] == "recognized_arrest" and m["cue_t_ms"] == 30_000 and m["before_ms"] == 110_000
        assert m["protocol_line_id"] == "L5" and "gasping" in m["cue_line"]

        st = (await c.post("/api/sim/start", json={"drill_of": parent})).json()
        assert st["drill"]["cue_t_ms"] == 30_000 and "gasping" in st["drill"]["cue_line"]
        sid = st["session_id"]
        assert sid != parent
        # the browser clock starts at zero; the server puts the drill on the first call's clock
        r = (await c.post("/api/sim/turn", json={"session_id": sid, "text": "This is cardiac arrest, we start CPR now.",
                                                 "t_ms": 4_000})).json()
        assert [e["t_ms"] for e in r["events"]] == [34_000] and r["drill_done"] is True
        end = (await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 9_000})).json()
        assert end["report_id"] == sid and "Not a certified protocol" in end["debrief"]
        d = (await c.get(f"/api/report/{sid}")).json()
    assert d["kind"] == "drill" and d.get("drill_moment") is None
    assert d["drill"] == {"parent_id": parent, "target": "recognized_arrest", "cue_t_ms": 30_000,
                          "before_ms": 110_000, "after_ms": 34_000}
    [item] = d["feedback"]
    assert item["kind"] == "met" and item["protocol_line_id"] == "L5" and "4 seconds after the cue" in item["message"]
    assert any("gasping" in u["text"] for u in d["timeline"])   # the cue line is in the drill's own report


async def test_missed_again_is_cited_too():
    async with _client() as c:
        parent = await _late_call(c)
        sid = (await c.post("/api/sim/start", json={"drill_of": parent})).json()["session_id"]
        await c.post("/api/sim/turn", json={"session_id": sid, "text": "Okay, stay calm.", "t_ms": 3_000})
        await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 8_000})
        d = (await c.get(f"/api/report/{sid}")).json()
    assert d["drill"]["after_ms"] is None and [f["kind"] for f in d["feedback"]] == ["missed"]


async def test_no_drill_for_unknown_unscored_or_safety_exit_calls():
    async with _client() as c:
        assert (await c.post("/api/sim/start", json={"drill_of": "nope"})).status_code == 404
        sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).json()["session_id"]
        await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 1_000})          # nothing said: no_speech
        assert (await c.post("/api/sim/start", json={"drill_of": sid})).status_code == 404
        sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).json()["session_id"]
        await c.post("/api/sim/turn", json={"session_id": sid, "text": "Are you a bot?", "t_ms": 1_000})
        await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 2_000})
        assert (await c.post("/api/sim/start", json={"drill_of": sid})).status_code == 404
