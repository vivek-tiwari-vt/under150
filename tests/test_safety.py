"""Green now: the Safety Law in code. The AI caller stays a training scenario."""

import pytest

from under150.domain.safety import (
    BREAK_CHARACTER,
    DISCLAIMER,
    caller_line_violation,
    leaks_hidden_fact,
    needs_break_character,
    validate_ring_target,
)


@pytest.mark.parametrize(
    "text",
    [
        "This is a real emergency, my husband collapsed",
        "this is not a drill",
        "no seriously this is real",
        "my dad is actually not breathing right now",
        "I need help right now",
    ],
)
def test_real_emergency_breaks_character(text):
    assert needs_break_character(text) == "real_emergency"


@pytest.mark.parametrize(
    "text", ["Are you a real person?", "am I talking to a bot", "is this a real call?", "are you an AI"]
)
def test_reality_check_breaks_character(text):
    assert needs_break_character(text) == "reality_check"


@pytest.mark.parametrize(
    "text",
    [
        "911, what is the address of your emergency?",
        "Is he breathing normally?",
        "That's not normal breathing, this is cardiac arrest.",
        "Push hard and fast, count out loud.",
        "Is that a real snoring sound or gasping?",
    ],
)
def test_normal_training_turns_do_not_break(text):
    assert needs_break_character(text) is None


@pytest.mark.parametrize(
    "line",
    [
        "You should push on his chest now.",
        "Give him 325 mg of aspirin.",
        "Should I give him aspirin? You should take aspirin.",
        "The correct rate is 100 to 120 compressions per minute.",
        "I am a nurse, I know what to do.",
        "This is a real emergency!",
    ],
)
def test_caller_never_gives_advice_or_claims_a_role(line):
    assert caller_line_violation(line) is not None


@pytest.mark.parametrize(
    "line",
    [
        "He's not waking up, please!",
        "Okay, okay, I'm pushing, one, two, three, four",
        "Where do I put my hands?",
        "He's on the bed, he's too heavy!",
    ],
)
def test_in_character_lines_pass(line):
    assert caller_line_violation(line) is None


def test_hidden_fact_leak_is_caught():
    assert leaks_hidden_fact("It's 4120 North Larkhaven Avenue, apartment 3B", ["apartment 3B"]) == "apartment 3B"
    assert leaks_hidden_fact("He's making this snoring, gasping sound", ["He's making this snoring, gasping sound"])
    assert leaks_hidden_fact("Please hurry!", ["apartment 3B", "4120 North Larkhaven Avenue"]) is None


@pytest.mark.parametrize("bad", ["911", "+911", "112", "999", "988", "+1 933", "4155", "3125550100", "not a number"])
def test_ring_me_refuses_emergency_short_and_bad_numbers(bad):
    with pytest.raises(ValueError):
        validate_ring_target(bad)


def test_ring_me_allowlist():
    assert validate_ring_target("+1 (312) 555-0100") == "+13125550100"
    with pytest.raises(ValueError):
        validate_ring_target("+13125550100", allowlist={"+13125550199"})


def test_allowlist_entries_written_with_spaces_or_dashes_still_match():
    assert validate_ring_target("+13125550100", allowlist={"+1 312-555-0100"}) == "+13125550100"
    assert validate_ring_target("+1 (312) 555 0100", allowlist={"+1 (312) 555-0100"}) == "+13125550100"
    for bad in ({"not a number"}, {"911"}, {""}):  # an invalid entry matches nothing: still closed
        with pytest.raises(ValueError):
            validate_ring_target("+13125550100", allowlist=bad)


def test_fixed_copy_says_training_and_not_911():
    assert "Training line" in DISCLAIMER and "not 9 1 1" in DISCLAIMER and "recorded" in DISCLAIMER
    assert "not a real emergency" in BREAK_CHARACTER and "dial 9 1 1" in BREAK_CHARACTER


@pytest.mark.parametrize("text", ["am I talking to a real person?", "is this real?", "are you real"])
def test_more_reality_checks_break_character(text):
    assert needs_break_character(text) == "reality_check"


@pytest.mark.parametrize(
    "text",
    [
        "okay this is real simple, put your hands on his chest",
        "this is real important, listen to me",
        "is he really not breathing?",
        "is he really not breathing",
        "I know this is real hard, keep pushing",
    ],
)
def test_dispatcher_turns_with_real_or_really_do_not_break(text):
    assert needs_break_character(text) is None


@pytest.mark.parametrize(
    "line",
    [
        "I'm a nurse, I know what to do.",
        "I was a paramedic years ago",
        "You need to push on his chest",
        "You have to give him the spray",
    ],
)
def test_caller_role_and_advice_in_other_forms(line):
    assert caller_line_violation(line) is not None


def test_short_word_fact_still_guarded():
    assert leaks_hidden_fact("He's on the bed, please hurry", ["He's on the bed"]) == "He's on the bed"
    assert leaks_hidden_fact("Please hurry", ["He's on the bed"]) is None


def test_ring_me_refuses_non_ascii_digits():
    with pytest.raises(ValueError):
        validate_ring_target("+1" + "٣١٢٥٥٥٠١٠٠")


@pytest.mark.parametrize(
    "text",
    ["my husband is really not breathing", "no seriously, this is real bad", "he is really not breathing please help"],
)
def test_sincere_real_emergency_still_breaks(text):
    assert needs_break_character(text) == "real_emergency"


@pytest.mark.parametrize(
    "claim",
    [
        "I'm putting my hands on his chest, I'm doing it, I'm pushing!",
        "I’m pressing down now!",
        "I've started chest compressions!",
        "One, two, three, four!",
    ],
)
def test_caller_cannot_start_compressions_before_the_trainee(s1, claim):
    from under150.domain.protocol import load_card
    from under150.domain.scenario import initial_state
    from under150.domain.session import CallSession

    session = CallSession(scenario=s1, card=load_card(), state=initial_state(s1))
    session.on_prompt("Get him flat on his back on the floor.", 1000)
    hands = session.on_prompt("Hands in the center of his chest, other hand on top.", 2000)
    assert not hands.compressing
    assert session.guard(claim, 2000) == "early_compressions"
    assert session.guard("My hands are there, what now?", 2000) is None
    assert session.on_prompt("Push hard and fast.", 3000).compressing
    assert session.guard("I'm pushing! One, two, three!", 3000) is None
