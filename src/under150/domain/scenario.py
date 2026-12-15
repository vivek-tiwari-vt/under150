"""Hidden-truth state machine. Pure. Decides what the caller knows, reveals and does (Law 2).

The LLM writes the caller's WORDS. This module decides the CONTENT: which facts are released this turn,
the panic level, and whether compressions have started. A caller line that mentions an unreleased
fact is rejected by safety.leaks_hidden_fact before it is spoken.
"""

from __future__ import annotations

import json
from pathlib import Path

from under150.domain.models import CallerState, EventType, Fact, ProtocolEvent, Scenario

SCENARIOS = Path(__file__).resolve().parents[3] / "data" / "scenarios"
# A clear command calms the caller (PRD): a recognition or any instruction.
CLEAR_COMMANDS = frozenset({EventType.RECOGNIZED_ARREST} | {e for e in EventType if e.value.startswith("instructed_")})


def load_scenario(scenario_id: str) -> Scenario:
    return Scenario(**json.loads((SCENARIOS / f"{scenario_id}.json").read_text()))


def initial_state(s: Scenario) -> CallerState:
    return CallerState(panic=s.caller.start_panic, patient_position=s.patient.position if s.patient else None)


def step(
    s: Scenario,
    state: CallerState,
    events: list[EventType],
    confident: bool = True,
    reassured: bool = False,
    t_ms: int | None = None,
) -> tuple[CallerState, list[Fact]]:
    """Apply one trainee turn. Returns the new state and the facts released THIS turn.
    Rules: a fact is released only by one of its revealed_by events; `repeat_needed` facts need the
    second ask; panic drops by 1 once calming points in a row reach 2 * calm_needs (`Scenario.calm_needs`, or the
    hard-to-calm curveball's): a clear confident command is 2 points, a confident protocol question or reassurance
    ("help is on the way") is 1, except on a hard-to-calm caller, where only commands count; a hedged turn calms
    nobody and resets the run. Panic rises by 1 after 2 turns with no protocol event or reassurance; compressing becomes True only when every event in
    compressions_require has been heard and the patient is on the floor (instructed_floor moves a patient off a bed;
    a moved patient's "position" fact is then never said: "he's on the bed" would be wrong)."""
    st = state.model_copy(deep=True)
    heard = set(events)
    st.instructions_heard |= heard
    released: list[Fact] = []
    if EventType.INSTRUCTED_FLOOR in heard and st.patient_position is not None:
        st.patient_position = "floor"
    cb = s.curveball
    if cb and cb.kind == "bystander" and st.speaker == "caller" and cb.after_fact in state.revealed:
        st.speaker, st.panic, st.quiet_turns, st.calm_streak = "bystander", cb.bystander.start_panic, 0, 0
    for f in s.facts:
        if st.speaker == "bystander" and f.id not in cb.bystander_knows:  # the neighbor can't know her number
            continue
        if (
            f.id in st.revealed
            or not heard.intersection(f.revealed_by)
            or (f.id == "position" and moved(s, st))
            or not set(f.after) <= state.revealed
        ):  # "it came out" only after blows and thrusts were tried
            continue
        st.asks[f.id] = st.asks.get(f.id, 0) + 1
        if st.asks[f.id] >= (2 if f.repeat_needed else 1):
            st.revealed.add(f.id)
            released.append(f)
    for f in s.facts:  # time-driven facts (`volunteer_at_ms`): she says them unasked
        if (
            f.volunteer_at_ms is not None
            and t_ms is not None
            and t_ms >= f.volunteer_at_ms
            and f.id not in st.revealed
            and not set(f.volunteer_unless) & st.revealed
            and set(f.after) <= state.revealed
            and (st.speaker == "caller" or f.id in cb.bystander_knows)
        ):
            st.revealed.add(f.id)
            released.append(f)
    hard = cb is not None and cb.kind == "hard_to_calm"
    points = 0 if not confident else 2 if heard & CLEAR_COMMANDS else 1 if (heard or reassured) and not hard else 0
    st.calm_streak = st.calm_streak + points if points else 0
    if points and st.calm_streak >= 2 * (cb.calm_needs if hard else s.calm_needs):
        st.panic, st.quiet_turns, st.calm_streak = max(0, st.panic - 1), 0, 0
    elif heard or reassured:
        st.quiet_turns = 0
    else:
        st.quiet_turns += 1
        if st.quiet_turns >= 2:
            st.panic, st.quiet_turns = min(3, st.panic + 1), 0
    st.compressing = st.compressing or (
        bool(s.compressions_require)
        and st.patient_position == "floor"
        and set(s.compressions_require) <= st.instructions_heard
    )
    st.compress_turns += st.compressing
    return st, released


def moved(s: Scenario, state: CallerState) -> bool:
    """The trainee had the patient moved from where the scenario put them."""
    return s.patient is not None and state.patient_position != s.patient.position


def unrevealed_texts(s: Scenario, state: CallerState) -> list[str]:
    return [f.text for f in s.facts if f.id not in state.revealed]


def reveal_times(s: Scenario, events: list[ProtocolEvent]) -> dict[str, int | None]:
    """When each fact was released (fact id -> t_ms, None if never), by replaying `step` over the
    stored events. One trainee turn's events share its t_ms, so grouping by t_ms rebuilds the turns."""
    state, out = initial_state(s), dict.fromkeys((f.id for f in s.facts), None)
    for t in sorted({e.t_ms for e in events}):
        before = set(state.revealed)
        state, _ = step(s, state, [e.type for e in events if e.t_ms == t])
        out.update((fid, t) for fid in state.revealed - before)  # settled facts count too
    return out
