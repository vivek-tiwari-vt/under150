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


# The swept docs must not name a file, route, setting or event that is gone (round 32 docs sweep).
DOCS = [
    ROOT / "docs" / f
    for f in (
        "ARCHITECTURE.md",
        "GLOSSARY.md",
        "PRD.md",
        "API_CONTRACT.md",
        "EVALS.md",
        "SPONSOR_TECH.md",
        "FIRST_CALL.md",
        "JUDGING_RUNBOOK.md",
    )
] + [ROOT / "CHANGELOG.md"]


PLANNED = {"evals/harness_calls.jsonl"}  # the Phase 4 real-call set, named in EVALS as not built yet


def test_every_repo_path_named_in_the_docs_exists():
    named = {
        m for d in DOCS for m in re.findall(r"`((?:src|scripts|tests|evals|data|docs|web)/[\w./-]+)`", d.read_text())
    }
    missing = sorted(
        p
        for p in named
        if "*" not in p and "N" not in p.split("/")[-1][:9] and p not in PLANNED and not (ROOT / p).exists()
    )
    assert not missing, missing


def test_env_example_and_config_name_the_same_settings():
    example = set(re.findall(r"^([A-Z][A-Z0-9_]*)=", (ROOT / ".env.example").read_text(), re.M))
    config = set(re.findall(r'g\("([A-Z][A-Z0-9_]*)"', (ROOT / "src/under150/config.py").read_text()))
    scripts = "\n".join(p.read_text() for p in (ROOT / "scripts").rglob("*.py"))
    assert config <= example, sorted(config - example)
    assert not [k for k in example - config if k not in scripts], sorted(example - config)


def test_glossary_event_names_are_exactly_the_event_types():
    from under150.domain.models import EventType

    text = (ROOT / "docs/GLOSSARY.md").read_text().split("## Event names (exact)")[1].split("\n## ")[0]
    assert set(re.findall(r"`([a-z_]+)`", text)) == {e.value for e in EventType}


def test_every_route_in_the_api_contract_exists():
    from under150.api.app import app

    ours = (ROOT / "docs/API_CONTRACT.md").read_text().split("## Outbound to Twilio REST")[0]
    named = {re.sub(r"\?.*", "", p) for p in re.findall(r"`(?:GET|POST|WS) (/[^`\s]+)", ours)}
    routes = {r.path for r in app.routes}
    assert named and not sorted(named - routes), sorted(named - routes)


def test_every_file_in_the_component_table_exists():
    table = DOC.split("| Component | File |")[1].split("\n## ")[0]
    files = re.findall(r"^\| [^|]+ \| `([^`]+)` \|", table, re.M)
    assert len(files) > 20 and not [f for f in files if not (ROOT / f).exists()]
