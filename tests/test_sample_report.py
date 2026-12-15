"""web/sample-report.json is a saved /api/report response that the landing page links to. Replay its
trainee lines through the simulator API and check the saved copy still has the live report's shape,
so report.html never renders a sample the current report code would not produce."""

import json
from pathlib import Path

import httpx
import pytest

from under150.api import app as appmod
from under150.api import sim

SAMPLE = json.loads((Path(__file__).parents[1] / "web" / "sample-report.json").read_text())


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "sample.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.chdir(tmp_path)
    sim.SESSIONS.clear()


async def _live_report():
    lines = [(u["t_ms"], u["text"]) for u in SAMPLE["timeline"] if u["speaker"] == "trainee"]
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test") as c:
        sid = (await c.post("/api/sim/start", json={"scenario_id": SAMPLE["scenario_id"]})).json()["session_id"]
        for t, text in lines:
            assert (await c.post("/api/sim/turn", json={"session_id": sid, "text": text, "t_ms": t})).status_code == 200
        await c.post("/api/sim/end", json={"session_id": sid, "t_ms": lines[-1][0] + 4_000})
        r = await c.get(f"/api/report/{sid}")
    assert r.status_code == 200
    return r.json()


def _shape(v):
    """Keys all the way down; list items must all share one shape."""
    if isinstance(v, dict):
        return {k: _shape(x) for k, x in v.items()}
    if isinstance(v, list):
        shapes = {json.dumps(_shape(x), sort_keys=True) for x in v}
        assert len(shapes) <= 1, f"mixed item shapes: {shapes}"
        return [json.loads(shapes.pop())] if shapes else []
    return None


async def test_sample_has_the_live_report_shape_and_the_same_missed_step():
    live = await _live_report()
    assert SAMPLE.keys() == live.keys()
    for k in SAMPLE:
        if isinstance(SAMPLE[k], (dict, list)) or isinstance(live[k], (dict, list)):
            assert _shape(SAMPLE[k]) == _shape(live[k]), k
    # same call, same verdicts: the page shows what the code would say today
    assert SAMPLE["scenario_id"] == "s1_gasping_bed" and SAMPLE["kind"] == live["kind"] == "simulator"
    assert SAMPLE["drill_moment"]["target"] == live["drill_moment"]["target"] == "asked_apartment"
    assert [f["kind"] for f in SAMPLE["feedback"]] == [f["kind"] for f in live["feedback"]]
    assert [f["protocol_line_id"] for f in SAMPLE["feedback"]] == [f["protocol_line_id"] for f in live["feedback"]]
    assert SAMPLE["intervals"] == live["intervals"]
    assert SAMPLE["recording_url"] is None and SAMPLE["call_id"] == "sample"


def test_landing_copy_quotes_the_sample():
    """The Judges section quotes the sample's times and its missed card line; keep them in step."""
    page = (Path(__file__).parents[1] / "web" / "index.html").read_text()

    def mmss(ms):
        return f"{ms // 60_000}:{ms // 1000 % 60:02d}"

    iv = SAMPLE["intervals"]
    assert f"recognition at {mmss(iv['recognition_ms'])}" in page
    assert f"instructions complete at {mmss(iv['first_compression_ms'])}" in page
    assert f"card line {SAMPLE['drill_moment']['protocol_line_id']}, the apartment number" in page
