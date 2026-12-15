"""README and the demo script quote the harness figures docs/HARNESS.md holds (the run writes that file),
so a rerun that moves a number cannot leave an old one in the copy."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _harness_all_row() -> dict[str, str]:
    row = next(r for r in (ROOT / "docs/HARNESS.md").read_text().splitlines() if r.startswith("| **all** |"))
    cells = [c.strip() for c in row.strip("|").split("|")]
    return {"recall": cells[3], "precision": cells[4], "false credits": cells[5], "pack false credits": cells[6]}


@pytest.mark.parametrize("doc", ["README.md", "docs/DEMO_SCRIPT.md"])
def test_docs_quote_the_harness_figures(doc):
    lines = [
        ln
        for ln in (ROOT / doc).read_text().splitlines()
        if "run_harness.py" in ln and "--live" not in ln and "recall" in ln
    ]
    assert lines, f"{doc} quotes no harness figures"
    want = _harness_all_row()
    for ln in lines:
        got = {
            k: m.group(1)
            for k in want
            if (m := re.search(rf"(?<!pack ){k} ([\d.]+)" if k == "false credits" else rf"{k} ([\d.]+)", ln))
        }
        assert got == want, f"{doc}: {got} but docs/HARNESS.md says {want}"
