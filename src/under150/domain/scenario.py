"""Hidden-truth state machine. Pure. Decides what the caller knows, reveals and does (Law 2).

The LLM writes the caller's WORDS. This module decides the CONTENT: which facts are released this turn,
the panic level, and whether compressions have started. A caller line that mentions an unreleased
fact is rejected by safety.leaks_hidden_fact before it is spoken.
"""
from __future__ import annotations

import json
from pathlib import Path

from under150.domain.models import CallerState, EventType, Fact, Scenario

SCENARIOS = Path(__file__).resolve().parents[3] / "data" / "scenarios"


def load_scenario(scenario_id: str) -> Scenario:
    return Scenario(**json.loads((SCENARIOS / f"{scenario_id}.json").read_text()))


def initial_state(s: Scenario) -> CallerState:
    return CallerState(panic=s.caller.start_panic, patient_position=s.patient.position if s.patient else None)


def step(s: Scenario, state: CallerState, events: list[EventType]) -> tuple[CallerState, list[Fact]]:
    """Apply one trainee turn. Returns the new state and the facts released THIS turn.
    Rules: a fact is released only by one of its revealed_by events; `repeat_needed` facts need the
    second ask; panic drops by 1 on a clear command, rises by 1 after 2 turns with no protocol event;
    compressing becomes True only when every event in compressions_require has been heard and the
    patient is on the floor (instructed_floor moves a patient off a bed)."""
    raise NotImplementedError("Phase 1: implement and make tests/test_us3_hidden_truth.py green")


def unrevealed_texts(s: Scenario, state: CallerState) -> list[str]:
    return [f.text for f in s.facts if f.id not in state.revealed]
