"""US3: the caller knows only what the state machine has released (Law 2)."""

import pytest

from under150.domain.models import CallType, EventType as E
from under150.domain.scenario import SCENARIOS, initial_state, load_scenario, step


def test_apartment_only_when_asked(s1):
    st = initial_state(s1)
    st, facts = step(s1, st, [E.ASKED_ADDRESS])
    assert "apartment" not in {f.id for f in facts}
    st, facts = step(s1, st, [E.ASKED_APARTMENT])
    assert "apartment" in {f.id for f in facts}


def test_street_needs_second_ask(s1):
    st = initial_state(s1)
    st, facts = step(s1, st, [E.ASKED_ADDRESS])
    assert "street" not in {f.id for f in facts}
    st, facts = step(s1, st, [E.ASKED_ADDRESS])
    assert "street" in {f.id for f in facts}


def test_gasping_only_when_breathing_asked(s1):
    st = initial_state(s1)
    st, facts = step(s1, st, [E.ASKED_CONSCIOUS])
    assert "breathing" not in {f.id for f in facts}
    st, facts = step(s1, st, [E.ASKED_BREATHING])
    assert "breathing" in {f.id for f in facts}


def test_no_compressions_on_the_bed(s1):
    st = initial_state(s1)
    st, _ = step(s1, st, [E.INSTRUCTED_HANDS, E.INSTRUCTED_PUSH])
    assert not st.compressing
    st, _ = step(s1, st, [E.INSTRUCTED_FLOOR])
    assert st.patient_position == "floor" and st.compressing


def test_clear_commands_lower_panic(s1):
    st = initial_state(s1)
    start = st.panic
    st, _ = step(s1, st, [E.RECOGNIZED_ARREST])
    assert st.panic == start - 1


def test_panic_rises_after_two_quiet_turns_and_stays_bounded(s1):
    st = initial_state(s1).model_copy(update={"panic": 1})
    st, _ = step(s1, st, [])
    assert st.panic == 1
    st, _ = step(s1, st, [])
    assert st.panic == 2
    for _ in range(10):
        st, _ = step(s1, st, [])
    assert st.panic == 3
    for _ in range(10):
        st, _ = step(s1, st, [E.INSTRUCTED_PUSH])
    assert st.panic == 0


def test_a_question_resets_the_quiet_count(s1):
    st = initial_state(s1).model_copy(update={"panic": 1})
    st, _ = step(s1, st, [])
    st, _ = step(s1, st, [E.ASKED_ADDRESS])
    st, _ = step(s1, st, [])
    assert st.panic == 1


def test_step_does_not_mutate_the_old_state(s1):
    st0 = initial_state(s1)
    step(s1, st0, [E.ASKED_APARTMENT, E.INSTRUCTED_FLOOR])
    assert not st0.revealed and not st0.instructions_heard and st0.patient_position == "bed"


@pytest.mark.parametrize("sid", sorted(p.stem for p in SCENARIOS.glob("*.json")))
def test_every_scenario_steps_to_full_release(sid):
    s = load_scenario(sid)
    st = initial_state(s)
    for f in s.facts:
        for _ in range(2):  # repeat_needed facts need the second ask
            st, _ = step(s, st, list(f.revealed_by))
            assert 0 <= st.panic <= 3
            assert not st.compressing or s.call_type is CallType.CARDIAC_ARREST
    assert st.revealed == {f.id for f in s.facts}
    for _ in range(3):
        st, released = step(s, st, [])
        assert released == []
    if not s.compressions_require:  # od1 starts on the floor but no compressions are scripted
        st, _ = step(s, st, [E.INSTRUCTED_FLOOR, E.INSTRUCTED_HANDS, E.INSTRUCTED_PUSH])
        assert not st.compressing
    else:
        st, _ = step(s, st, [E.INSTRUCTED_FLOOR, *s.compressions_require])
        assert st.compressing and st.patient_position == "floor"


def test_only_confident_commands_lower_panic(s1):
    st = initial_state(s1)
    st, _ = step(s1, st, [E.RECOGNIZED_ARREST], confident=False)
    assert st.panic == 3 and st.quiet_turns == 0


def test_compress_turns_count_while_compressing(s1):
    st = initial_state(s1)
    st, _ = step(s1, st, [E.INSTRUCTED_FLOOR, E.INSTRUCTED_HANDS, E.INSTRUCTED_PUSH])
    st, _ = step(s1, st, [])
    assert st.compressing and st.compress_turns == 2


def test_no_bed_line_once_the_patient_is_on_the_floor(s1):
    # Found playing s1: floor first, then hands, and Teresa said "He's on the bed".
    st = initial_state(s1)
    st, _ = step(s1, st, [E.INSTRUCTED_FLOOR])
    st, facts = step(s1, st, [E.INSTRUCTED_HANDS])
    assert "position" not in {f.id for f in facts}


def _choking(turns):
    s = load_scenario("ch1_cant_speak_diner")
    st, said = initial_state(s), []
    for evs in turns:
        st, rel = step(s, st, [E(e) for e in evs])
        said.append([f.id for f in rel])
    return said


def test_the_object_comes_out_only_after_blows_and_thrusts_were_tried():
    # "Keep alternating" as the first instruction must not clear the airway.
    assert "cleared" not in _choking([["instructed_alternate"]])[0]
    # All three in one breath: she tries them; it comes out on a later turn, not in the same line.
    said = _choking(
        [["instructed_back_blows", "instructed_abdominal_thrusts", "instructed_alternate"], ["instructed_alternate"]]
    )
    assert "cleared" not in said[0] and said[1] == ["cleared"]
