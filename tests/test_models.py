"""Green now: the models enforce Law 1 (traceability) and synthetic-only scenarios."""

import pytest

from under150.domain.models import Detector, EventType, FeedbackItem, ProtocolEvent, Scenario, Scorecard, Intervals


def test_feedback_needs_protocol_line():
    with pytest.raises(ValueError):
        FeedbackItem(
            kind="late",
            message="Recognition was late",
            protocol_line_id="",
            quoted_line="x",
            evidence_t_ms=1000,
            evidence_text="he is gasping",
        )


def test_late_feedback_needs_call_evidence():
    with pytest.raises(ValueError):
        FeedbackItem(kind="late", message="Recognition 1:52", protocol_line_id="L5", quoted_line="Treat gasping...")


def test_missed_feedback_may_have_no_moment():
    f = FeedbackItem(
        kind="missed", message="Apartment never asked", protocol_line_id="L1", quoted_line="Get the address..."
    )
    assert f.evidence_t_ms is None


def test_rule_event_names_its_rule():
    with pytest.raises(ValueError):
        ProtocolEvent(type=EventType.INSTRUCTED_PUSH, t_ms=1, utterance="push hard", detector=Detector.RULE)


def test_scenarios_must_be_synthetic(s1):
    data = s1.model_dump()
    data["synthetic"] = False
    with pytest.raises(ValueError):
        Scenario(**data)


def test_scorecard_is_always_training(s1):
    fb = [FeedbackItem(kind="missed", message="m", protocol_line_id="L1", quoted_line="q")]
    with pytest.raises(ValueError):
        Scorecard(call_id="c", scenario_id=s1.id, intervals=Intervals(), events=[], feedback=fb, training_only=False)


def test_all_scenarios_load():
    from under150.domain.scenario import SCENARIOS, load_scenario

    ids = [p.stem for p in SCENARIOS.glob("*.json")]
    assert len(ids) >= 3
    for i in ids:
        assert load_scenario(i).synthetic


def test_harness_bot_twiml_speaks_every_turn_and_ends_with_star():
    import json
    import sys
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "scripts" / "harness"))
    from bot_twiml import bot_twiml

    case = json.loads((root / "evals" / "seed_cases.jsonl").read_text().splitlines()[0])
    x = bot_twiml(case)
    assert x.count("<Say") == len(case["turns"]) and x.rstrip().endswith("</Response>") and 'digits="*"' in x
