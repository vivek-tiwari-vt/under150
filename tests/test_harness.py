"""#19 offline harness: scripted calls through the simulator engine, scored like run_evals."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "harness"))
import run_harness  # noqa: E402


async def test_harness_scores_seed_calls_through_the_engine(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "h.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    seed = {
        json.loads(line)["id"]: json.loads(line)
        for line in (ROOT / "evals" / "seed_cases.jsonl").read_text().splitlines()
    }
    cases = [seed["s1-good"], seed["s1-missed-gasp"]]
    runs = await run_harness.run_all(cases)
    assert runs[0]["report"]["intervals"] == {"recognition_ms": 38000, "first_compression_ms": 64000}
    assert runs[1]["report"]["intervals"] == {"recognition_ms": None, "first_compression_ms": None}
    m = run_harness.score(cases, runs)
    assert (m["scored_fc"], m["interval_mismatches"], m["recall"], m["pass"]) == (0, 0, 1.0, True)
    md = run_harness.table(cases, runs, "cmd", "src")
    assert "| **all** | 2 | 19 |" in md and "**PASS**" in md


def test_live_flag_only_says_it_needs_twilio(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["run_harness.py", "--live"])
    assert run_harness.main() == 2
    assert "TWILIO_AUTH_TOKEN" in capsys.readouterr().out
