"""Every `run_evals.py` row in the README numbers table matches what that command prints today.

The blind row quotes the one run of the current blind pack. When a later round fits rules to that pack, it
becomes seen and the row moves to the next blind pack, so this test failing then is the reminder.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ROW = re.compile(r"^\| `uv run python (scripts/run_evals\.py[^`]*)` \| (.+) \|$", re.M)
FIELDS = {  # README wording -> run_evals key
    r"(\d+) (?:cardiac )?calls": "calls",
    r"(\d+) (?:trainee )?turns": "turns",
    r"recall ([\d.]+)": "recall",
    r"precision ([\d.]+)": "precision",
    r"(?<!pack )false credits (\d+)": "false_credits",
    r"pack false credits (\d+)": "pack_false_credits",
    r"interval mismatches (\d+)": "interval_mismatches",
    r"max timer error ([\d.]+) s": "max_timer_error_s",
    r"(\d+) pack calls": "pack_calls_skipped",
    r"(\d+) calls with caller lines": "caller_line_calls_skipped",
    r"(\d+) opening-complaint labels": "complaint_labels_skipped",
    r"(\d+) training calls": "d33_training_calls_skipped",
}
ROWS = ROW.findall((ROOT / "README.md").read_text())


def test_readme_has_seed_blind_and_bench_rows():
    cmds = [c for c, _ in ROWS]
    assert "scripts/run_evals.py --engine src" in cmds
    assert "scripts/run_evals.py --engine spike" in cmds
    assert any("--cases evals/blind_packs_" in c for c in cmds)


@pytest.mark.parametrize(("cmd", "said"), ROWS, ids=[c for c, _ in ROWS])
def test_readme_row_matches_a_fresh_run(cmd, said):
    run = subprocess.run([sys.executable, *cmd.split()], cwd=ROOT, capture_output=True, text=True)
    out, verdict = run.stdout.rsplit("}", 1)
    got = json.loads(out + "}")
    assert ("**PASS**" in said) == verdict.strip().startswith("PASS"), verdict
    checked = 0
    for pat, key in FIELDS.items():
        m = re.search(pat, said)
        if m:
            assert float(m.group(1)) == float(got[key]), f"{cmd}: README says {key} {m.group(1)}, run says {got[key]}"
            checked += 1
    assert checked >= 4, f"{cmd}: the row quotes too few numbers to check"
