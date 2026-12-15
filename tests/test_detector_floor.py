"""Floor instruction phrasing (round 4): the verb and 'floor' can be far apart."""
import pytest

from under150.domain.detector import detect
from under150.domain.models import EventType as E


@pytest.mark.parametrize("text", ["Get him off the bed and flat on his back on the floor.",
                                  "Pull her off the couch and lay her down flat on the ground."])
def test_long_floor_instruction_counts(text):
    assert E.INSTRUCTED_FLOOR in {e.type for e in detect(text, 1000)}


@pytest.mark.parametrize("text", ["Did he fall off the bed onto the floor before this?",
                                  "Is he off the bed, on the floor already?"])
def test_a_question_about_the_floor_is_not_an_instruction(text):
    assert E.INSTRUCTED_FLOOR not in {e.type for e in detect(text, 1000)}


@pytest.mark.parametrize("text", ["Spray it in one nostril.", "Put the nozzle in his other nostril and press the plunger."])
def test_how_to_give_naloxone_is_the_naloxone_instruction_not_a_substance_question(text):
    found = {e.type for e in detect(text, 1000)}
    assert E.INSTRUCTED_NALOXONE in found and E.ASKED_SUBSTANCE not in found


def test_a_question_about_the_nose_is_neither():
    found = {e.type for e in detect("Did he spray anything up his nose before this?", 1000)}
    assert not found & {E.INSTRUCTED_NALOXONE, E.ASKED_SUBSTANCE}
