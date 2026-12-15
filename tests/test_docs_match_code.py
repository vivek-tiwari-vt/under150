"""ARCHITECTURE's failure table names the code that handles each failure: those names must exist, and its LLM
timeout must be the one the caller uses, so the doc never promises a path the line does not have."""

import re
from pathlib import Path

from under150.adapters.llm import caller

ROOT = Path(__file__).resolve().parents[1]
DOC = (ROOT / "docs/ARCHITECTURE.md").read_text()
TABLE = DOC.split("## 4. Failure modes")[1].split("\n## ")[0]
SRC = "\n".join(p.read_text() for p in (ROOT / "src").rglob("*.py"))


def test_every_name_in_the_failure_table_is_defined_in_src():
    code_paths = " ".join(r.rsplit("|", 2)[-2] for r in TABLE.splitlines() if r.startswith("| "))
    names = re.findall(r"`(_?[a-z]+(?:_[a-z]+)+|[A-Z]+(?:_[A-Z]+)+)`", code_paths)  # snake or UPPER_SNAKE: ours
    assert names
    missing = [n for n in names if not re.search(rf"^\s*(async def|def|class)?\s*{n}\b\s*[(:=]", SRC, re.M)]
    assert not missing, missing


def test_the_table_states_the_real_llm_timeout():
    row = next(r for r in TABLE.splitlines() if r.startswith("| LLM down"))
    assert f"{caller.TURN_TIMEOUT_S:g} s" in row, row
