"""Every hidden-fact id in a scenario has a label on the report (web/report.js WHAT map)."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_scenario_fact_has_a_report_label():
    js = (ROOT / "web/report.js").read_text()
    block = re.search(r"const WHAT = \{(.*?)\};", js, re.S).group(1)
    labelled = set(re.findall(r"(\w+):\s*\"", block))
    ids = {f["id"] for p in (ROOT / "data/scenarios").glob("*.json") for f in json.loads(p.read_text())["facts"]}
    assert ids and not ids - labelled, sorted(ids - labelled)
