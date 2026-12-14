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
