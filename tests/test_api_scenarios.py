"""GET /api/scenarios lists the practice library without spoiling any hidden fact."""

import json

from fastapi.testclient import TestClient

from under150.api.app import app
from under150.domain.scenario import SCENARIOS, load_scenario


def test_lists_every_scenario_without_fact_text():
    r = TestClient(app).get("/api/scenarios")
    assert r.status_code == 200
    body = r.json()
    ids = sorted(f.stem for f in SCENARIOS.glob("*.json"))
    assert sorted(c["id"] for c in body) == ids and len(ids) == 16
    assert {c["call_type"] for c in body} == {
        "cardiac_arrest",
        "choking",
        "stroke",
        "overdose",
        "structure_fire",
        "domestic_violence",
    }
    raw = json.dumps(body).lower()
    for sid in ids:
        for fact in load_scenario(sid).facts:
            assert fact.text.lower() not in raw, (sid, fact.id)
    assert all(set(c) == {"id", "title", "call_type", "caller", "teaser", "hidden_facts", "phone"} for c in body)
    assert all(set(c["caller"]) == {"name", "relation"} for c in body)


def test_practice_page_shows_the_fixed_disclaimer():
    from pathlib import Path

    from under150.domain.safety import DISCLAIMER

    assert DISCLAIMER in (Path(__file__).resolve().parents[1] / "web" / "practice.html").read_text()


def test_rows_read_as_calls_not_author_notes():
    body = TestClient(app).get("/api/scenarios").json()
    assert not [c["id"] for c in body if "trainee" in c["title"].lower()]  # a title names the call, not the test
    sentences = [{s.strip() for s in c["teaser"].split(".") if s.strip()} for c in body]
    assert not set.intersection(*sentences), "every row repeats the same line"
