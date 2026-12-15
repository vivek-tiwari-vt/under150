"""scripts/check_scenario.py: a center's own scenario file is held to the Safety Law before it is used, and
the 16 shipped scenarios are held to the same bar."""

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

from under150.domain.authoring import EXAMPLES, check_scenario
from under150.domain.detector import detect
from under150.domain.models import EventType

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = sorted((ROOT / "data" / "scenarios").glob("*.json"))


def _load(name):
    return json.loads((ROOT / "data" / "scenarios" / f"{name}.json").read_text())


def _fails(data):
    return {name for name, problem in check_scenario(data) if problem}


def test_sixteen_shipped_scenarios():
    assert len(SHIPPED) >= 16  # a center adds its own files next to these


@pytest.mark.parametrize("path", SHIPPED, ids=lambda p: p.stem)
def test_every_shipped_scenario_passes(path):
    results = check_scenario(json.loads(path.read_text()))
    assert [r for r in results if r[1]] == []
    assert len(results) >= 9


def test_every_event_has_an_example_the_detector_hears():
    for ev in EventType:
        call_type, phrase = EXAMPLES[ev]
        assert ev in {e.type for e in detect(phrase, 0, "", call_type)}, (ev, phrase)


def _bad(name, mutate):
    data = copy.deepcopy(_load(name))
    mutate(data)
    return _fails(data)


def _fact(data, fid):
    return next(f for f in data["facts"] if f["id"] == fid)


def test_not_synthetic_fails():
    assert "synthetic" in _bad("s1_gasping_bed", lambda d: d.update(synthetic=False))


def test_a_child_patient_fails():
    assert "adult_patient" in _bad("s1_gasping_bed", lambda d: d["patient"].update(age=12))


@pytest.mark.parametrize(
    "text",
    [
        "418 Maple Street, Springfield",
        "418 Maple Street, TX",
        "418 Maple Street 78701",
        "418 Maple Street, Ohio",
        "my number is 512-555-0147",
        "call me back on 5125550147",
    ],
)
def test_a_real_looking_address_or_number_fails(text):
    assert "no_real_places_or_numbers" in _bad("s1_gasping_bed", lambda d: _fact(d, "street").update(text=text))


def test_a_banned_word_fails():
    assert "no_banned_words" in _bad("s1_gasping_bed", lambda d: d.update(title="A certified arrest call"))


def test_a_caller_line_giving_advice_fails():
    assert "caller_lines_safe" in _bad(
        "s1_gasping_bed", lambda d: _fact(d, "street").update(text="You should give him an aspirin")
    )


def test_a_fact_no_question_can_reach_fails():
    # asked_position is heard only on a cardiac call ("where is he right now?")
    assert "facts_reachable" in _bad(
        "dv1_whispering_bathroom", lambda d: d["facts"][1].update(revealed_by=["asked_position"])
    )


def test_a_checklist_event_with_no_card_line_fails():
    assert "card_lines_exist" in _bad("ch2_coughing_then_worse", lambda d: d["required_events"].append("asked_face"))


def test_a_reference_to_a_missing_fact_fails():
    assert "fact_references" in _bad("ch2_coughing_then_worse", lambda d: d["facts"][-1].update(after=["nope"]))


def test_a_file_the_model_rejects_fails_without_crashing():
    assert _fails({"id": "x"}) == {"schema", "synthetic"}


def test_the_script_prints_pass_fail_and_exits_1_on_a_fail(tmp_path):
    ok = subprocess.run(
        [sys.executable, ROOT / "scripts" / "check_scenario.py", SHIPPED[0]], capture_output=True, text=True
    )
    assert ok.returncode == 0 and "PASS synthetic" in ok.stdout and "FAIL" not in ok.stdout
    bad = tmp_path / "bad.json"
    data = _load("s1_gasping_bed")
    data["patient"]["age"] = 9
    bad.write_text(json.dumps(data))
    out = subprocess.run([sys.executable, ROOT / "scripts" / "check_scenario.py", bad], capture_output=True, text=True)
    assert out.returncode == 1 and "FAIL adult_patient" in out.stdout


def test_voice_env_names_only_a_configured_caller_voice():
    """A scenario file could otherwise name any variable, a secret included, and send it to Twilio."""
    assert "schema" in _bad("s1_gasping_bed", lambda d: d["caller"].update(voice_env="TWILIO_AUTH_TOKEN"))
