"""#17: the browser practice call runs the real engine and ends in a stored report."""
import asyncio
import json

import httpx
import pytest

from under150.api import app as appmod
from under150.api import sim
from under150.domain.scenario import load_scenario, reveal_times
from under150.domain.safety import BREAK_CHARACTER


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "sim.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.chdir(tmp_path)   # guard.log lands in tmp/
    sim.SESSIONS.clear()


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test")


async def _start(c, scenario="s1_gasping_bed"):
    r = await c.post("/api/sim/start", json={"scenario_id": scenario})
    assert r.status_code == 200, r.text
    return r.json()


async def _turn(c, sid, text, t_ms, **kw):
    return await c.post("/api/sim/turn", json={"session_id": sid, "text": text, "t_ms": t_ms, **kw})


async def test_full_call_ends_in_a_report_with_revealed_facts():
    async with _client() as c:
        st = await _start(c)
        assert st["badge"] == "Simulator, not a phone call" and st["hidden_facts"] == 6 and len(st["session_id"]) == 16
        sid = st["session_id"]
        r = (await _turn(c, sid, "911, what is the address of your emergency?", 2000)).json()
        assert [e["type"] for e in r["events"]] == ["asked_address"] and r["caller"] and r["released"] == []
        r = (await _turn(c, sid, "What is the address?", 9000)).json()   # street needs the second ask
        assert [f["id"] for f in r["released"]] == ["street"] and "Larkhaven" in r["caller"]
        for t, line in ((30_000, "Is he breathing normally?"), (45_000, "This is cardiac arrest. We start CPR now."),
                        (60_000, "Get him off the bed onto the floor."),
                        (70_000, "Put the heel of your hand in the center of his chest."),
                        (80_000, "Push hard and fast.")):
            r = (await _turn(c, sid, line, t)).json()
        assert r["clock"] == {"recognition_ms": 45_000, "first_compression_ms": 80_000} and r["compressing"]
        end = (await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 95_000})).json()
        assert end["report_id"] == sid and "Not a certified protocol" in end["debrief"]
        rep = (await c.get(f"/api/report/{sid}")).json()
    assert rep["kind"] == "simulator" and rep["intervals"]["first_compression_ms"] == 80_000
    assert [u["speaker"] for u in rep["timeline"][:2]] == ["trainee", "caller"]
    facts = {f["id"]: f["revealed_ms"] for f in rep["facts"]}
    assert facts["street"] == 9000 and facts["breathing"] == 30_000 and facts["apartment"] is None
    assert any(f["kind"] == "missed" and f["protocol_line_id"] == "L1" for f in rep["feedback"])


async def test_interrupt_marks_what_the_trainee_heard():
    async with _client() as c:
        sid = (await _start(c))["session_id"]
        first = (await _turn(c, sid, "911, what is the address of your emergency?", 2000)).json()["caller"]
        await _turn(c, sid, "Ma'am, listen to me.", 4000, heard_text=first[:5])
        await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 6000})
        rep = (await c.get(f"/api/report/{sid}")).json()
    caller = [u for u in rep["timeline"] if u["speaker"] == "caller"]
    assert caller[0]["text"] == first and caller[0]["heard_text"] == first[:5]


async def test_stream_sends_turn_then_filler_then_done():
    async with _client() as c:
        sid = (await _start(c))["session_id"]
        r = await c.post("/api/sim/turn", headers={"Accept": "application/x-ndjson"},
                         json={"session_id": sid, "text": "Is he awake?", "t_ms": 5000})
    frames = [json.loads(x) for x in r.text.splitlines()]
    assert [f["type"] for f in frames][0] == "turn" and frames[-1]["type"] == "done"
    says = [f["text"] for f in frames if f["type"] == "say"]
    assert len(says) >= 2 and frames[-1]["caller"] == " ".join(says)   # filler first, then the line


async def test_break_character_ends_with_fixed_copy_and_no_report():
    async with _client() as c:
        sid = (await _start(c))["session_id"]
        r = (await _turn(c, sid, "Are you a real person?", 3000)).json()
        assert r["ended"] and r["end"] == {"reason": "break_character", "say": BREAK_CHARACTER} and r["caller"] == ""
        end = (await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 3500})).json()
    assert end["report_id"] is None and end["reason"] == "break_character"


async def test_max_duration_ends_the_call():
    async with _client() as c:
        sid = (await _start(c))["session_id"]
        r = (await _turn(c, sid, "Is he breathing?", 6 * 60_000 + 1)).json()
    assert r["ended"] and r["end"]["reason"] == "max_duration"


async def test_bad_input_is_refused():
    async with _client() as c:
        assert (await c.post("/api/sim/start", json={"scenario_id": "../../etc/passwd"})).status_code == 400
        sid = (await _start(c))["session_id"]
        assert (await _turn(c, sid, "x" * 501, 1000)).status_code == 400
        assert (await _turn(c, sid, "hello", -1)).status_code == 400
        assert (await _turn(c, "nope", "hello", 1000)).status_code == 404
        assert (await c.post("/api/sim/end", json={"session_id": "nope", "t_ms": 1})).status_code == 404


async def test_rate_limit_per_session(monkeypatch):
    monkeypatch.setattr(sim, "TURNS_PER_MIN", 3)
    async with _client() as c:
        sid = (await _start(c))["session_id"]
        codes = [(await _turn(c, sid, "Is he awake?", 1000 * i)).status_code for i in range(1, 5)]
    assert codes == [200, 200, 200, 429]


async def test_session_cap_and_ttl(monkeypatch):
    monkeypatch.setattr(sim, "MAX_SESSIONS", 1)
    async with _client() as c:
        sid = (await _start(c))["session_id"]
        assert (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).status_code == 503
        sim.SESSIONS[sid].last_seen -= sim.TTL_S + 1
        assert (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).status_code == 200
    assert sid not in sim.SESSIONS


def test_reveal_times_replays_the_state_machine(make_event):
    s1 = load_scenario("s1_gasping_bed")
    evs = [make_event("asked_address", 2), make_event("asked_address", 9), make_event("asked_breathing", 30)]
    got = reveal_times(s1, evs)
    assert got["street"] == 9000 and got["breathing"] == 30_000 and got["apartment"] is None


async def test_second_end_does_not_store_the_call_twice():
    async with _client() as c:
        sid = (await _start(c))["session_id"]
        await _turn(c, sid, "Is he awake?", 1000)
        a, b = await asyncio.gather(*(c.post("/api/sim/end", json={"session_id": sid, "t_ms": 2000}) for _ in range(2)))
    assert sorted((a.status_code, b.status_code)) == [200, 404]


def test_reveal_times_count_a_settled_fact(make_event):
    s1 = load_scenario("s1_gasping_bed")
    assert reveal_times(s1, [make_event("instructed_floor", 24)])["position"] == 24_000
