"""US5: rules-first event detection feeds the AHA clock (DECISIONS D2)."""

import pytest

from under150.domain.detector import detect
from under150.domain.models import Detector, EventType as E


@pytest.mark.parametrize(
    "text,want",
    [
        ("911, what is the address of your emergency?", {E.ASKED_ADDRESS}),
        ("Is he breathing normally?", {E.ASKED_BREATHING_NORMALLY}),
        ("is he breathing normaly", {E.ASKED_BREATHING_NORMALLY}),
        ("That's not normal breathing. This is cardiac arrest.", {E.RECOGNIZED_ARREST}),
        ("Is it cardiac arrest? I can't tell yet.", set()),
        ("Don't push on his chest yet.", set()),
        ("Okay, he's breathing, that's good.", set()),
        ("Push hard and fast, count out loud.", {E.INSTRUCTED_PUSH, E.INSTRUCTED_COUNT}),
    ],
)
def test_detect(text, want):
    got = detect(text, 1000)
    assert {e.type for e in got} == want
    assert all(e.detector is Detector.RULE and e.rule_id for e in got)


def test_a_question_about_the_patients_phone_is_not_a_callback_ask():
    from under150.domain.detector import detect

    types = lambda s: {e.type.value for e in detect(s, 0)}  # noqa: E731
    assert "asked_callback" not in types("Does he have a phone number?")
    assert "asked_callback" not in types("What's her phone number?")
    assert "asked_callback" in types("What's your phone number?") and "asked_callback" in types("And your number?")


def test_keep_pushing_continues_and_never_credits_a_push_instruction():
    """D33: "keep pushing" presumes compressions already started, so it is instructed_continue. Credit for
    instructed_push needs the push itself in the line (hard, fast, down): a false push credit moves the clock."""
    from under150.domain.detector import detect
    from under150.domain.models import EventType as E

    def got(text):
        return {e.type for e in detect(text, 0, "", "cardiac_arrest")}

    assert got("Keep pushing.") == {E.INSTRUCTED_CONTINUE}
    assert got("keep pushing dont stop") == {E.INSTRUCTED_CONTINUE}
    assert got("Keep pushing hard and fast.") == {E.INSTRUCTED_PUSH, E.INSTRUCTED_CONTINUE}
    assert got("Don't push yet, I'll tell you when.") == set()
    assert got("If he stops breathing, keep pushing.") == set()


def test_hedged_recognition_plans_and_breathing_quality_d34():
    """D34: recognition must commit; a first-person plan is not a floor order; an open question about how the
    patient breathes asks for normal breathing (card L4), a bare yes/no does not."""
    from under150.domain.detector import detect
    from under150.domain.models import EventType as E

    def got(text):
        return {e.type for e in detect(text, 0, "", "cardiac_arrest")}

    assert E.RECOGNIZED_ARREST not in got("That might be cardiac arrest. I'm not sure.")
    assert E.RECOGNIZED_ARREST not in got("maybe he's in cardiac arrest")
    assert E.RECOGNIZED_ARREST in got("This is cardiac arrest, we start CPR now.")
    assert E.INSTRUCTED_FLOOR not in got("I'm not going to have you push yet, let me get him on the floor first.")
    assert E.INSTRUCTED_FLOOR in got("You need to get him on the floor.")
    assert got("How is he breathing?") == {E.ASKED_BREATHING_NORMALLY}
    assert got("What does his breathing sound like?") == {E.ASKED_BREATHING_NORMALLY}
    assert got("Is he breathing?") == {E.ASKED_BREATHING}
    assert got("If he stops breathing, tell me.") == set()


def test_polite_hedged_deferred_and_terse_instructions_d35():
    """D35: a polite request instructs; a hedge or a hold anywhere in the sentence does not; terse and
    misspelled orders do."""
    from under150.domain.detector import detect
    from under150.domain.models import EventType as E

    def got(text):
        return {e.type for e in detect(text, 0, "", "cardiac_arrest")}

    assert E.INSTRUCTED_FLOOR in got("Can you get him onto the floor?")
    assert E.INSTRUCTED_FLOOR not in got("We should probably get him on the floor.")
    assert E.INSTRUCTED_PUSH not in got("We probably need to start compressions, push down hard.")
    assert E.INSTRUCTED_FLOOR not in got("Put him on the floor, hold on, first what is the address?")
    assert E.INSTRUCTED_PUSH in got("Push. Hard. Fast.")
    assert E.INSTRUCTED_PUSH in got("pushhard and fast")
    assert E.INSTRUCTED_HANDS in got("put your hans in the mittle of his chest")


def test_split_words_needs_and_continue_d36():
    """D36: transcriber-split words read joined; a need statement about the patient instructs; bare continue."""
    from under150.domain.detector import detect
    from under150.domain.models import EventType as E

    def got(text):
        return {e.type for e in detect(text, 0, "", "cardiac_arrest")}

    assert E.RECOGNIZED_ARREST in got("this is car dee ac arrest were starting c p r")
    assert E.RECOGNIZED_ARREST not in got("this is a rest stop")
    assert E.INSTRUCTED_FLOOR in got("I need him on the floor.")
    assert E.INSTRUCTED_FLOOR not in got("We might need him on the floor.")
    assert E.INSTRUCTED_FLOOR in got("you bring him to the floor now")
    assert E.INSTRUCTED_CONTINUE in got("Keep going.")
    assert got("Tell me how he's breathing.") == {E.ASKED_BREATHING_NORMALLY}


def test_recognition_names_the_arrest_d37():
    """D37: "not normal breathing" alone is the L5 assessment; recognition names the arrest or CPR (L6)."""
    from under150.domain.detector import detect
    from under150.domain.models import EventType as E

    def got(text):
        return {e.type for e in detect(text, 0, "", "cardiac_arrest")}

    assert E.RECOGNIZED_ARREST not in got("Okay, gasping like that is not normal breathing.")
    assert E.RECOGNIZED_ARREST in got("Not normal. Arrest. CPR now.")
    assert E.RECOGNIZED_ARREST in got("thats not normal breathing this is car diac arrest")
    assert E.INSTRUCTED_PUSH in got("Mash down hard and fast.")
    assert E.INSTRUCTED_FLOOR in got("You put him in the floor, flat in the back.")
    assert E.INSTRUCTED_HANDS in got("You put hands on the middle of chest, one on other.")


def test_a_stated_breathing_condition_that_commits_now_is_recognition_d38():
    """D38, first real call: the "if" restates the breathing check; "start CPR right now" commits (card L6)."""
    from under150.domain.detector import detect
    from under150.domain.models import EventType as E

    def got(text):
        return {e.type for e in detect(text, 0, "", "cardiac_arrest")}

    assert E.RECOGNIZED_ARREST in got(
        "Listen to me. If she's not breathing this is a cardiac arrest, and we are going to start CPR right now."
    )
    assert E.RECOGNIZED_ARREST not in got("If she stops breathing, start CPR right now.")  # a standing order
    assert E.RECOGNIZED_ARREST not in got("If he's not breathing normally, that's cardiac arrest.")  # no commitment
    assert E.RECOGNIZED_ARREST not in got("do not push yet, if she is not breathing normally we start cpr now")
    # the "now" must commit after the condition, in the same sentence, with the arrest named
    assert E.RECOGNIZED_ARREST not in got("If she's not breathing we start CPR. Is she breathing right now?")
    assert E.RECOGNIZED_ARREST not in got("If he's not breathing he needs CPR. Tell me now, is he breathing?")
    assert E.RECOGNIZED_ARREST not in got("If he's not breathing now, that's cardiac arrest.")
