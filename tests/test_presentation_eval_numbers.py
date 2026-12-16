"""The deck and the write-up quote the same seed and blind numbers as the README rows.

`test_readme_eval_rows.py` keeps the README rows equal to a fresh run; this keeps the presentation equal to
the README, so a new blind pack or a refitted seed run cannot leave an old number on a slide.
"""

import re
from pathlib import Path

import pytest

from tests.test_readme_eval_rows import FIELDS, ROWS

ROOT = Path(__file__).resolve().parents[1]
DOCS = ["docs/presentation/SLIDES.md", "docs/presentation/SUBMISSION_WRITEUP.md"]
CMD = re.compile(r"scripts/run_evals\.py --engine src(?: --cases evals/[\w.]+\.jsonl)?(?=[`\s|])")
README = {cmd: row for cmd, row in ROWS}
SEED = "scripts/run_evals.py --engine src"
BLIND = next(c for c in README if "--cases evals/blind_packs_" in c)


def _numbers(text):
    return {key: float(m.group(1)) for pat, key in FIELDS.items() if (m := re.search(pat, text))}


@pytest.mark.parametrize("doc", DOCS)
def test_quotes_the_readme_seed_and_blind_rows(doc):
    lines = [ln for ln in (ROOT / doc).read_text().splitlines() if CMD.search(ln)]
    quoted = {CMD.search(ln).group(0): ln for ln in lines}
    assert set(quoted) == {SEED, BLIND}, f"{doc} quotes {sorted(quoted)}; the README rows are {SEED!r} and {BLIND!r}"
    for cmd, line in quoted.items():
        want, got = _numbers(README[cmd]), _numbers(line)
        assert got, f"{doc}: no numbers next to {cmd}"
        assert {k: want.get(k) for k in got} == got, f"{doc}: {cmd} quotes {got}, the README has {want}"
        assert ("FAIL" in line) == ("FAIL" in README[cmd]), f"{doc}: {cmd} PASS/FAIL differs from the README"


RESCORE_DOCS = ["README.md", "docs/DEMO_SCRIPT.md", *DOCS, "docs/presentation/deck.json"]


def test_every_rescore_count_matches_a_fresh_run():
    import json
    import subprocess
    import sys

    out = subprocess.run(
        [sys.executable, "scripts/rescore_evals.py"], cwd=ROOT, capture_output=True, text=True, check=False
    ).stdout
    run = json.loads(out[out.index("{") : out.rindex("}") + 1])
    want = (run["identical"], run["calls"])
    quoted = {
        doc: [(int(a), int(b)) for a, b in re.findall(r"(\d+) of (\d+) scripted calls", (ROOT / doc).read_text())]
        for doc in RESCORE_DOCS
    }
    assert quoted["README.md"], "README has no re-score row"
    assert all(q == want for qs in quoted.values() for q in qs), f"re-score run gives {want}; docs quote {quoted}"
    split = re.search(r"\((\d+) seed, (\d+) harness, (\d+) curveball\)", (ROOT / "README.md").read_text())
    files = ("seed_cases", "harness_scripts", "curveball_cases")
    counts = tuple(sum(1 for ln in (ROOT / f"evals/{f}.jsonl").open() if ln.strip()) for f in files)
    assert split and tuple(map(int, split.groups())) == counts and sum(counts) == run["calls"]
