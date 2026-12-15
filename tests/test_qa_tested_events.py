"""QA review: an item is earned only by an event this scenario tests (audit, Dec 15)."""

from under150.domain.models import Detector, EventType as E, ProtocolEvent
from under150.domain.qa import qa_review
from under150.domain.scenario import load_scenario


def _ev(t, ms):
    return ProtocolEvent(type=t, t_ms=ms, utterance="x", detector=Detector.RULE, rule_id="r")


def test_naloxone_on_a_cardiac_call_does_not_earn_the_cpr_instruction_item():
    review = qa_review(load_scenario("s1_gasping_bed"), [_ev(E.INSTRUCTED_NALOXONE, 40_000)])
    e5 = next(i for i in review.items if i.item == "E5")
    assert e5.applicable and not e5.met and e5.evidence_t_ms is None


def test_push_on_a_cardiac_call_still_earns_it():
    review = qa_review(load_scenario("s1_gasping_bed"), [_ev(E.INSTRUCTED_PUSH, 60_000)])
    assert next(i for i in review.items if i.item == "E5").met
