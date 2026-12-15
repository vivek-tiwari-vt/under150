"""The deterministic simulation clock, with AHA-inspired reference lines.

t0 is the ConversationRelay `setup` message: the training disclaimer plays in <Say> BEFORE <Connect>,
so the scenario clock starts when the caller line opens (docs/DECISIONS.md D4).

- Recognition = the first moment the trainee shows they recognized the arrest: an explicit
  recognition, or a CPR instruction (hands or push), whichever comes first.
- The legacy first_compression_ms field is set when the last required instruction is
  detected. It does not measure physical compressions or when simulated counting is heard.
"""

from __future__ import annotations

from collections.abc import Iterable

from under150.domain.models import EventType, Intervals, ProtocolEvent

RECOGNITION_SIGNALS = frozenset({EventType.RECOGNIZED_ARREST, EventType.INSTRUCTED_HANDS, EventType.INSTRUCTED_PUSH})


def first_time(events: Iterable[ProtocolEvent], kinds: frozenset[EventType] | set[EventType]) -> int | None:
    times = [e.t_ms for e in events if e.type in kinds]
    return min(times) if times else None


def compute_intervals(events: list[ProtocolEvent], compressions_require: list[EventType]) -> Intervals:
    recognition = first_time(events, RECOGNITION_SIGNALS)
    firsts: list[int] = []
    for needed in compressions_require:
        t = first_time(events, {needed})
        if t is None:
            return Intervals(recognition_ms=recognition, first_compression_ms=None)
        firsts.append(t)
    return Intervals(recognition_ms=recognition, first_compression_ms=max(firsts) if firsts else None)


def seconds(n: int) -> str:
    """3 -> '3 seconds', 1 -> '1 second'."""
    return f"{n} second{'' if n == 1 else 's'}"


def fmt_mmss(ms: int | None) -> str:
    """90_000 -> '1:30'. None -> 'not reached'."""
    if ms is None:
        return "not reached"
    s = ms // 1000
    return f"{s // 60}:{s % 60:02d}"
