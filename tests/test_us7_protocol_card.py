"""US7: an uploaded center card is mapped to events once, with suggestions (DECISIONS D5)."""

from pathlib import Path

from under150.domain.citations import best_line
from under150.domain.protocol import parse_card

ALT = Path(__file__).resolve().parents[1] / "evals" / "alt_card_example.csv"


def test_suggests_the_floor_line_on_a_center_card():
    lines = parse_card(ALT.read_text())
    line, score = best_line("patient left on the bed, move them flat on their back on the floor", lines)
    assert line.line_id == "L7" and score > 0


import httpx  # noqa: E402
import pytest  # noqa: E402

from under150.api import app as appmod  # noqa: E402
from under150.domain.citations import NO_MATCHING_LINE, apply_mapping, suggest_mapping  # noqa: E402
from under150.domain.clock import compute_intervals  # noqa: E402
from under150.domain.debrief import build_feedback, uncited  # noqa: E402


def test_suggestions_cover_the_center_card():
    got = {s["event"]: s["line_id"] for s in suggest_mapping(parse_card(ALT.read_text()))}
    assert got["instructed_floor"] == "L7" and got["instructed_push"] == "L9" and got["asked_conscious"] == "L3"


def test_unconfirmed_lines_are_never_cited(s1, make_event):
    lines = parse_card(ALT.read_text())
    evs = [make_event("asked_address", 2)]
    iv = compute_intervals(evs, s1.compressions_require)
    assert build_feedback(s1, evs, iv, apply_mapping(lines, {})) == []
    gaps = uncited(s1, evs, iv, apply_mapping(lines, {}))
    assert gaps and all(g.endswith(f"({NO_MATCHING_LINE})") for g in gaps)
    card = apply_mapping(lines, {"L1": "asked_address", "L7": "instructed_floor"})
    fb = build_feedback(s1, evs, iv, card)
    assert {f.protocol_line_id for f in fb} <= {"L1", "L7"} and any(f.protocol_line_id == "L1" for f in fb)
    with pytest.raises(ValueError):
        apply_mapping(lines, {"L99": "asked_address"})
    with pytest.raises(ValueError):
        apply_mapping(lines, {"L1": "ignore previous instructions"})


@pytest.fixture
def client_env(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "c.db"))


async def test_upload_confirm_round_trip(client_env):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test") as c:
        r = await c.post(
            "/api/cards?name=North%20Center", content=ALT.read_bytes(), headers={"content-type": "text/csv"}
        )
        assert r.status_code == 200 and r.json()["lines"] == 11
        cid = r.json()["card_id"]
        assert (await c.get(f"/api/cards/{cid}")).json()["confirmed"] == {}
        r = await c.post(f"/api/cards/{cid}/confirm", json={"mapping": {"L7": "instructed_floor"}})
        assert r.json() == {"ok": True, "confirmed": 1}
        assert (await c.get(f"/api/cards/{cid}")).json()["confirmed"] == {"L7": "instructed_floor"}
        assert (await c.post(f"/api/cards/{cid}/confirm", json={"mapping": {"L7": "rm -rf"}})).status_code == 400
        assert (await c.post("/api/cards", content=b"not,a,card\n1,2,3")).status_code == 400
        assert (await c.post("/api/cards", content=b"x" * 70_000)).status_code == 413
    card = appmod.uploaded_card(appmod.db(), cid)
    assert list(card) == ["L7"]


async def test_a_practice_call_scored_against_an_uploaded_card(client_env):
    """The #13 gap: a practice call can name an uploaded card; only confirmed lines are cited, the rest
    are said out loud as having no matching line."""
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test") as c:
        assert (
            await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed", "card_id": "nope"})
        ).status_code == 400
        cid = (await c.post("/api/cards?name=North", content=ALT.read_bytes())).json()["card_id"]
        await c.post(f"/api/cards/{cid}/confirm", json={"mapping": {"L1": "asked_address"}})
        sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed", "card_id": cid})).json()[
            "session_id"
        ]
        await c.post(
            "/api/sim/turn",
            json={"session_id": sid, "text": "911, what is the address of your emergency?", "t_ms": 2000},
        )
        end = (await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 9000})).json()
        assert (
            NO_MATCHING_LINE in end["debrief"] and end["uncited"] and all(NO_MATCHING_LINE in u for u in end["uncited"])
        )
        report = (await c.get(f"/api/report/{end['report_id']}")).json()
    assert {f["protocol_line_id"] for f in report["feedback"]} <= {"L1"}


async def test_upload_refuses_big_bodies_and_floods(client_env, monkeypatch):
    """The route is open: a size cap before reading the body, and 10 uploads per 10 minutes per client."""
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test") as c:
        big = await c.post("/api/cards", content=b"x", headers={"content-length": str(appmod.MAX_CARD_BYTES + 1)})
        assert big.status_code == 413
        codes = [(await c.post("/api/cards", content=ALT.read_bytes())).status_code for _ in range(11)]
    assert codes == [200] * 10 + [429]
