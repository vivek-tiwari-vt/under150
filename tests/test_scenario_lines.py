"""The scripted caller as a 911 trainer hears it (docs/SCENARIOS_REVIEW.md). Each test pins one line that was
wrong when all 16 scenarios were run through the simulator with no LLM key."""

import re
from random import Random

import pytest

from under150.domain.caller_script import scripted_line
from under150.domain.models import EventType
from under150.domain.protocol import load_card
from under150.domain.scenario import SCENARIOS, initial_state, load_scenario
from under150.domain.session import CallSession

ALL = sorted(p.stem for p in SCENARIOS.glob("*.json"))
SEEDS = range(12)
TYPES = ("cardiac_arrest", "choking", "overdose", "stroke", "structure_fire", "domestic_violence")
ASKS_FOR_ORDERS = re.compile(r"what do i do|tell me what to do|what next|what else", re.I)


@pytest.mark.parametrize("sid", ALL)
def test_no_fact_opens_with_an_acknowledgement(sid):
    """The filler already says "Okay": ch2 said "Got it. Okay, I've got my arms around her"."""
    for f in load_scenario(sid).facts:
        assert not re.match(r"(okay|ok|alright|got it|um)\b", f.text, re.I), (sid, f.id, f.text)


def test_after_an_instruction_she_does_it_instead_of_asking_what_to_do():
    """od1: "Get the naloxone and spray it in one nostril." got "Oh God. What do I do?"."""
    s = load_scenario("od1_roommate_gurgling")
    act = CallSession(scenario=s, card=load_card(), state=initial_state(s)).on_prompt(
        "Get the naloxone and spray it in one nostril.", 30_000
    )
    assert act.instructed
    for seed in SEEDS:
        for panic in range(4):
            for ct in TYPES:
                line = scripted_line([], panic, False, Random(seed), commanded=True, instructed=True, call_type=ct)
                assert not ASKS_FOR_ORDERS.search(line), (panic, ct, line)


def test_recognition_alone_is_not_an_instruction():
    s = load_scenario("s1_gasping_bed")
    act = CallSession(scenario=s, card=load_card(), state=initial_state(s)).on_prompt("This is cardiac arrest.", 30_000)
    assert act.commanded and not act.instructed


def test_she_never_claims_an_action_nobody_ordered():
    """ch1: "It came out! He's coughing" then, with no instruction, "I'm doing it. What else?"."""
    for seed in SEEDS:
        for panic in range(4):
            for ct in TYPES:
                for commanded in (False, True):
                    line = scripted_line([], panic, False, Random(seed), commanded=commanded, call_type=ct)
                    assert "doing it" not in line.lower(), (panic, ct, line)


def test_a_caller_hiding_from_someone_never_shouts_a_fact():
    """dv1 whispers from a locked bathroom; at panic 3 the repeat came out as "He's right out there!"."""
    s = load_scenario("dv1_whispering_bathroom")
    for f in s.facts:
        for seed in SEEDS:
            line = scripted_line([f.text], 3, False, Random(seed), call_type=s.call_type.value)
            assert "!" not in line, line


@pytest.mark.parametrize("sid", ALL)
def test_every_caller_can_give_a_callback_number(sid):
    """s2, s3, s4, od2, dv1 and st2 answered "What's your callback number?" with "What do I do? What do I do?"."""
    s = load_scenario(sid)
    assert any(EventType.ASKED_CALLBACK in f.revealed_by for f in s.facts), sid


def _asked_what_happened(text: str) -> bool:
    from under150.domain.detector import detect

    return any(e.type.value == "asked_what_happened" for e in detect(text, 0))


@pytest.mark.parametrize(
    "text",
    [
        "911, what's going on?",
        "911, what's your emergency?",
        "Tell me exactly what happened.",
        "What happened to him?",
        "What's the matter, what happened?",
        "Okay, what's on fire?",
        "What's burning?",
        "What's wrong?",
    ],
)
def test_the_opening_complaint_question_is_heard(text):
    assert _asked_what_happened(text), text


@pytest.mark.parametrize(
    "text",
    [
        "911, what is the address of your emergency?",
        "Is he breathing normally?",
        "Don't tell me what happened yet, what's the address?",
        "What happens next is the ambulance comes.",
        "911, what's the emergency address?",
    ],
)
def test_other_lines_are_not_the_opening_complaint(text):
    assert not _asked_what_happened(text), text


@pytest.mark.parametrize("sid", ALL)
def test_every_caller_says_what_happened_when_asked_first(sid):
    """'What's going on?' got only a plea on every call: no scenario had an opening complaint."""
    s = load_scenario(sid)
    act = CallSession(scenario=s, card=load_card(), state=initial_state(s)).on_prompt("911, what's going on?", 2000)
    assert act.released_facts, sid


def test_the_downplaying_roommate_says_she_is_just_tired():
    s = load_scenario("st2_says_just_tired")
    act = CallSession(scenario=s, card=load_card(), state=initial_state(s)).on_prompt("What's going on?", 2000)
    assert "just tired" in " ".join(act.released_facts)


def test_the_kitchen_fire_detail_answers_what_is_burning_not_a_second_address_ask():
    s = load_scenario("fi1_kitchen_fire_grandfather")
    sess = CallSession(scenario=s, card=load_card(), state=initial_state(s))
    sess.on_prompt("What's the address?", 2000)
    assert not any("stove" in f for f in sess.on_prompt("Say the address again?", 9000).released_facts)
    assert any("stove" in f for f in sess.on_prompt("What's burning?", 16000).released_facts)


def test_the_llm_caller_is_told_where_to_carry_the_count_on_from():
    from under150.adapters.llm.caller import system_prompt

    s = load_scenario("s3_says_breathing")
    sess = CallSession(scenario=s, card=load_card(), state=initial_state(s))
    for i, text in enumerate(["Put your hands in the center of his chest.", "Push hard and fast.", "Keep going."]):
        sess.on_prompt(text, 2000 + 5000 * i)
    assert sess.state.compressing and sess.state.compress_turns == 2
    assert "carry on from seven" in system_prompt(sess)
