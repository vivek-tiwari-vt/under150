"""QA review: call-taking items and example weights from the APCO/NENA ANS 1.107.1-2015 sample forms (D15)."""

from under150.domain.models import CallType, Detector, EventType, ProtocolEvent
from under150.domain.qa import FORM_FOR, load_forms, qa_review
from under150.domain.scenario import load_scenario


def _ev(kind, t_s, detector=Detector.MANUAL):
    return ProtocolEvent(type=EventType(kind), t_ms=int(t_s * 1000), utterance=f"said {kind}", detector=detector)


def test_every_call_type_has_a_form_and_rows_are_valid():
    forms = load_forms()
    assert set(FORM_FOR) == set(CallType)
    for ct in CallType:
        assert forms[FORM_FOR[ct]], ct
    for rows in forms.values():
        assert all(r.points > 0 and r.events for r in rows)


def test_address_carries_the_form_weight():
    s = load_scenario("s1_gasping_bed")
    r = qa_review(s, [_ev("asked_callback", 5)])
    addr = next(i for i in r.items if i.item == "E1")
    assert addr.points == 200 and not addr.met and r.earned < r.possible


def test_full_cardiac_call_scores_100():
    s = load_scenario("s1_gasping_bed")
    evs = [
        _ev(k, n)
        for n, k in enumerate(
            ["asked_address", "asked_callback", "asked_conscious", "asked_breathing_normally", "instructed_push"], 1
        )
    ]
    r = qa_review(s, evs)
    assert r.percent == 100.0 and r.form == "EMS"


def test_item_counts_only_when_the_scenario_tests_it():
    with_injuries = qa_review(load_scenario("dv1_whispering_bathroom"), [])
    without = qa_review(load_scenario("dv2_neighbor_through_wall"), [])
    assert next(i for i in with_injuries.items if i.item == "P4").applicable
    assert not next(i for i in without.items if i.item == "P4").applicable


def test_llm_detected_event_earns_nothing():
    s = load_scenario("dv1_whispering_bathroom")
    r = qa_review(s, [_ev("asked_weapons", 9, Detector.LLM)])
    assert not next(i for i in r.items if i.item == "P3").met


def test_evidence_is_the_first_matching_moment():
    s = load_scenario("fi2_trapped_bedroom")
    r = qa_review(s, [_ev("asked_address", 3), _ev("asked_address", 9)])
    addr = next(i for i in r.items if i.item == "F1")
    assert addr.met and addr.evidence_t_ms == 3000 and addr.evidence_text == "said asked_address"
