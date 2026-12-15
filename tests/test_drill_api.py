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


async def _late_call(c, **start):
    sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed", **start})).json()["session_id"]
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
        r = (
            await c.post(
                "/api/sim/turn",
                json={"session_id": sid, "text": "This is cardiac arrest, we start CPR now.", "t_ms": 4_000},
            )
        ).json()
        assert [e["t_ms"] for e in r["events"]] == [34_000] and r["drill_done"] is True
        end = (await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 9_000})).json()
        assert end["report_id"] == sid and "Not a certified protocol" in end["debrief"]
        d = (await c.get(f"/api/report/{sid}")).json()
    assert d["kind"] == "drill" and d.get("drill_moment") is None
    assert d["drill"] == {
        "parent_id": parent,
        "target": "recognized_arrest",
        "cue_t_ms": 30_000,
        "before_ms": 110_000,
        "after_ms": 34_000,
    }
    [item] = d["feedback"]
    assert item["kind"] == "met" and item["protocol_line_id"] == "L5" and "4 seconds after the cue" in item["message"]
    assert any("gasping" in u["text"] for u in d["timeline"])  # the cue line is in the drill's own report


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
        await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 1_000})  # nothing said: no_speech
        assert (await c.post("/api/sim/start", json={"drill_of": sid})).status_code == 404
        sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).json()["session_id"]
        await c.post("/api/sim/turn", json={"session_id": sid, "text": "Are you a bot?", "t_ms": 1_000})
        await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 2_000})
        assert (await c.post("/api/sim/start", json={"drill_of": sid})).status_code == 404


async def test_a_drill_of_an_uploaded_card_call_cites_that_card():
    from pathlib import Path

    alt = Path(__file__).resolve().parents[1] / "evals" / "alt_card_example.csv"
    async with _client() as c:
        card = (await c.post("/api/cards?name=North", content=alt.read_bytes())).json()["card_id"]
        await c.post(f"/api/cards/{card}/confirm", json={"mapping": {"L6": "recognized_arrest"}})
        parent = await _late_call(c, card_id=card)
        assert (await c.get(f"/api/report/{parent}")).json()["drill_moment"]["protocol_line_id"] == "L6"
        st = (await c.post("/api/sim/start", json={"drill_of": parent})).json()
        assert st["drill"]["protocol_line_id"] == "L6"
        await c.post(
            "/api/sim/turn", json={"session_id": st["session_id"], "text": "This is cardiac arrest.", "t_ms": 4000}
        )
        end = (await c.post("/api/sim/end", json={"session_id": st["session_id"], "t_ms": 6000})).json()
        rep = (await c.get(f"/api/report/{end['report_id']}")).json()
    assert [f["protocol_line_id"] for f in rep["feedback"]] == ["L6"]


async def test_a_safety_exit_leaves_no_card_or_drill_link():
    from pathlib import Path

    alt = Path(__file__).resolve().parents[1] / "evals" / "alt_card_example.csv"
    async with _client() as c:
        card = (await c.post("/api/cards?name=North", content=alt.read_bytes())).json()["card_id"]
        await c.post(f"/api/cards/{card}/confirm", json={"mapping": {"L6": "recognized_arrest"}})
        parent = await _late_call(c, card_id=card)
        for start in ({"scenario_id": "s1_gasping_bed", "card_id": card}, {"drill_of": parent}):
            sid = (await c.post("/api/sim/start", json=start)).json()["session_id"]
            await c.post(
                "/api/sim/turn",
                json={"session_id": sid, "text": "Are you a bot? Is this a real emergency?", "t_ms": 1000},
            )
            r = await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 2000})
            assert r.status_code == 200 and r.json()["report_id"] is None
            conn = appmod.db()
            assert conn.execute("SELECT 1 FROM call_cards WHERE call_id = ?", (sid,)).fetchone() is None
            assert conn.execute("SELECT 1 FROM drills WHERE call_id = ?", (sid,)).fetchone() is None


async def test_a_drill_after_the_handover_names_the_neighbor():
    async with _client() as c:
        sid = (await c.post("/api/sim/start", json={"scenario_id": "s6_bystander"})).json()["session_id"]
        for t, text in (
            (2_000, "What is the address?"),
            (9_000, "What apartment?"),
            (15_000, "Is he awake?"),
            (20_000, "Is he breathing normally?"),
            (100_000, "This is cardiac arrest."),
        ):
            await c.post("/api/sim/turn", json={"session_id": sid, "text": text, "t_ms": t})
        await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 110_000})
        st = (await c.post("/api/sim/start", json={"drill_of": sid})).json()
    assert st["caller"]["name"] == "Ray"


async def test_a_drill_of_a_dropped_call_restarts_after_the_reconnect_and_does_not_drop_again():
    turns = (
        (2_000, "What is the address?"),
        (5_000, "What apartment?"),
        (9_000, "Is he awake?"),
        (15_000, "Is he breathing normally?"),  # the line drops on this turn: not heard
        (40_000, "Is he breathing normally?"),  # the caller redialed: heard and scored
        (110_000, "This is cardiac arrest."),
    )  # late: 70 s after the gasping answer
    async with _client() as c:
        parent = await _call_s5(c, turns)
        m = (await c.get(f"/api/report/{parent}")).json()["drill_moment"]
        assert (m["target"], m["cue_t_ms"], m["before_ms"]) == ("recognized_arrest", 40_000, 110_000)
        assert m["cue_line"].startswith("Hello? It's me again")  # the reconnect hello opens the cue reply

        st = (await c.post("/api/sim/start", json={"drill_of": parent})).json()
        sid = st["session_id"]
        turn = (
            await c.post("/api/sim/turn", json={"session_id": sid, "text": "This is cardiac arrest.", "t_ms": 3000})
        ).json()
        assert turn["drill_done"] and not turn.get("system_line") and turn["events"][0]["t_ms"] == 43_000
        end = (await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 5000})).json()
        rep = (await c.get(f"/api/report/{end['report_id']}")).json()
    assert rep["drill"]["after_ms"] == 43_000 and rep["drill"]["before_ms"] == 110_000
    assert [f["kind"] for f in rep["feedback"]] == ["met"] and "3 seconds after the cue" in rep["feedback"][0][
        "message"
    ]
    assert any(u["speaker"] == "system" and "dropped" in u["text"] for u in rep["timeline"])  # the drop is kept


async def _call_s5(c, turns):
    sid = (await c.post("/api/sim/start", json={"scenario_id": "s5_dropped_call"})).json()["session_id"]
    for t, text in turns:
        assert (await c.post("/api/sim/turn", json={"session_id": sid, "text": text, "t_ms": t})).status_code == 200
    await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 120_000})
    return sid


async def test_the_simulator_end_message_skips_the_phone_line_cue():
    """The page leads with "You hung up at 2:30."; the phone's spoken "Scenario over." would repeat it."""
    async with _client() as c:
        sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).json()["session_id"]
        await c.post("/api/sim/turn", json={"session_id": sid, "text": "What's the address?", "t_ms": 2000})
        d = (await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 5000})).json()
    assert d["debrief"].startswith("You didn't recognize the arrest.") and "Scenario over" not in d["debrief"]
