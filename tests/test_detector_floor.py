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
