"""US5: rules-first event detection feeds the AHA clock (DECISIONS D2)."""
import pytest

from under150.domain.detector import detect
from under150.domain.models import Detector, EventType as E


@pytest.mark.parametrize("text,want", [
    ("911, what is the address of your emergency?", {E.ASKED_ADDRESS}),
    ("Is he breathing normally?", {E.ASKED_BREATHING_NORMALLY}),
    ("is he breathing normaly", {E.ASKED_BREATHING_NORMALLY}),
    ("That's not normal breathing. This is cardiac arrest.", {E.RECOGNIZED_ARREST}),
    ("Is it cardiac arrest? I can't tell yet.", set()),
    ("Don't push on his chest yet.", set()),
    ("Okay, he's breathing, that's good.", set()),
    ("Push hard and fast, count out loud.", {E.INSTRUCTED_PUSH, E.INSTRUCTED_COUNT}),
])
def test_detect(text, want):
    got = detect(text, 1000)
    assert {e.type for e in got} == want
    assert all(e.detector is Detector.RULE and e.rule_id for e in got)
