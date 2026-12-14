"""US3: the caller knows only what the state machine has released (Law 2)."""
from under150.domain.models import EventType as E
from under150.domain.scenario import initial_state, step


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
