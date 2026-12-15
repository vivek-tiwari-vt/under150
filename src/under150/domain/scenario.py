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
    s: Scenario, state: CallerState, events: list[EventType], confident: bool = True
) -> tuple[CallerState, list[Fact]]:
    """Apply one trainee turn. Returns the new state and the facts released THIS turn.
    Rules: a fact is released only by one of its revealed_by events; `repeat_needed` facts need the
    second ask; panic drops by 1 on a clear, confident command (`calm_needs` in a row for a hard-to-calm curveball) (a hedged one calms nobody), rises by 1
    after 2 turns with no protocol event; compressing becomes True only when every event in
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
    calm = bool(heard & CLEAR_COMMANDS) and confident
    st.calm_streak = st.calm_streak + 1 if calm else 0
    if calm and st.calm_streak >= (cb.calm_needs if cb else 1):  # a hard-to-calm caller needs commands in a row
        st.panic, st.quiet_turns, st.calm_streak = max(0, st.panic - 1), 0, 0
    elif heard:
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
