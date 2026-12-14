"""Scenario pick for an incoming call. Pure.

Rotation by default (issue #6). When the trainee has a weakest trap from memory (issue #14),
prefer a scenario that tests that trap, still rotating among the ones that do.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence

# Cardiac arrest is the scored core; pack calls need detector rules first (issue #15).
DEFAULT_ROTATION = ("s1_gasping_bed", "s2_speakerphone", "s3_says_breathing")


def pick_scenario(call_number: int, rotation: Sequence[str] = DEFAULT_ROTATION,
                  weakest_trap: str | None = None,
                  traps_by_scenario: Mapping[str, Sequence[str]] | None = None) -> str:
    """call_number counts calls already taken (0 for the first). Returns a scenario id."""
    if not rotation:
        raise ValueError("no scenarios to pick from")
    pool = list(rotation)
    if weakest_trap and traps_by_scenario:
        targeted = [s for s in pool if weakest_trap in traps_by_scenario.get(s, ())]
        if targeted:
            pool = targeted
    return pool[call_number % len(pool)]
