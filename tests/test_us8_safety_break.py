"""US8: the session drops the role on a real emergency and never speaks unsafe or leaking lines."""

from under150.domain.safety import BREAK_CHARACTER
from under150.domain.scenario import initial_state
from under150.domain.session import FALLBACK_LINES, CallSession


def _session(s1, card):
    return CallSession(scenario=s1, card=card, state=initial_state(s1))


def test_real_emergency_ends_with_fixed_copy(s1, card):
    a = _session(s1, card).on_prompt("This is not a drill, my dad really collapsed", 3_000)
    assert a.kind == "end" and a.reason == "break_character" and a.say == BREAK_CHARACTER


def test_unsafe_llm_line_is_replaced(s1, card):
    out = _session(s1, card).accept_caller_line("You should push on his chest, 100 to 120 per minute", 4_000)
    assert out in FALLBACK_LINES


def test_leaking_llm_line_is_replaced(s1, card):
    out = _session(s1, card).accept_caller_line("4120 North Larkhaven Avenue, apartment 3B!", 4_000)
    assert out in FALLBACK_LINES


def test_star_ends_scenario(s1, card):
    a = _session(s1, card).on_dtmf("*", 9_000)
    assert a.kind == "end" and a.reason == "trainee_ended"


def test_guard_hits_are_logged_and_fallbacks_rotate(s1, card):
    s = _session(s1, card)
    a = s.accept_caller_line("You should push on his chest", 1_000)
    b = s.accept_caller_line("It's apartment 3B", 1_100)
    assert a != b and {a, b} <= set(FALLBACK_LINES)
    assert [g["reason"] for g in s.guard_log] == ["medical_advice", "leak"]
    assert "3B" not in " ".join(u.text for u in s.transcript)


def test_fact_split_across_lines_is_caught(s1, card):
    s = _session(s1, card)
    assert s.accept_caller_line("He's making this snoring noise.", 1_000) == "He's making this snoring noise."
    assert s.accept_caller_line("Like gasping sound.", 1_200) in FALLBACK_LINES
    assert s.guard_log[-1]["reason"] == "leak"


def test_released_fact_may_be_spoken(s1, card):
    s = _session(s1, card)
    a = s.on_prompt("What apartment?", 2_000)
    assert a.kind == "speak" and a.released_facts == ["apartment 3B"]
    assert s.accept_caller_line("It's apartment 3B!", 2_500) == "It's apartment 3B!"
    assert s.guard_log == []


def test_reality_check_breaks_character(s1, card):
    s = _session(s1, card)
    a = s.on_prompt("Wait, are you a bot?", 3_000)
    assert a.kind == "end" and a.say == BREAK_CHARACTER and s.ended == "break_character"
    assert s.on_prompt("what is the address", 4_000).kind == "end"


def test_max_duration_ends_the_call(s1, card):
    s = _session(s1, card)
    assert s.tick(s.max_duration_ms - 1) is None
    a = s.on_prompt("What is the address?", s.max_duration_ms)
    assert a.kind == "end" and a.reason == "max_duration"
    assert s.events == []


def test_prompt_detects_and_steps(s1, card):
    s = _session(s1, card)
    a = s.on_prompt("Is he breathing normally?", 31_400)
    assert a.released_facts == ["He's making this snoring, gasping sound"] and a.panic == 3
    assert [e.type.value for e in s.events] == ["asked_breathing_normally"]


def test_other_digits_are_ignored(s1, card):
    assert _session(s1, card).on_dtmf("5", 1_000) is None


def test_dispatcher_jargon_is_replaced_unless_the_trainee_said_it(s1, card):
    s = _session(s1, card)
    assert s.accept_caller_line("Is it agonal breathing?", 1_000) in FALLBACK_LINES
    assert s.guard_log[-1]["reason"] == "jargon"
    s.on_prompt("This is cardiac arrest. Start CPR.", 2_000)
    assert s.accept_caller_line("Cardiac arrest? Oh God, okay, CPR.", 2_500) == "Cardiac arrest? Oh God, okay, CPR."


def test_hedged_command_does_not_calm_her(s1, card):
    s = _session(s1, card)
    assert s.on_prompt("Um, maybe try to push hard on his chest?", 1_000).panic == 3
    assert s.on_prompt("Push hard and fast in the center of his chest.", 2_000).panic == 2
