"""Background clips between the caller's lines on the phone (D38). Pure: the scenario and state decide.

ConversationRelay plays a `play` frame between spoken lines, never mixed under the voice: the clip follows
the caller's line and her next line cuts it (preemptible). So this is a sound between lines, not a bed.
"""

from __future__ import annotations

from under150.domain.models import CallerState, Scenario


def _fires(n: int, at: int, every: int) -> bool:
    return n == at or (every > 0 and n > at and (n - at) % every == 0)


def cue_for(scenario: Scenario, state: CallerState, caller_turns: int) -> str | None:
    """The one clip for the turn just spoken, or None. `caller_turns` counts this turn."""
    for c in scenario.ambience:
        # compress_turns only moves while she compresses: a stopped count must not fire again each turn
        n = caller_turns if c.on == "turn" else state.compress_turns * state.compressing
        if n and _fires(n, c.at, c.every):
            return c.clip
    return None
