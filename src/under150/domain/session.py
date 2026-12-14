"""One training call, as a pure state holder. The WebSocket route in api/app.py feeds it frames
with the current time; it returns what to do next. No network, no LLM, no clock reads (time is passed in).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from under150.domain.models import CallerState, ProtocolEvent, ProtocolLine, Scenario, Utterance

FALLBACK_LINES = ["I don't know, I don't know, please!", "Please, just tell me what to do!", "What? Say that again!"]


@dataclass
class Action:
    kind: str                      # "speak" | "end"
    reason: str = ""               # for end: trainee_ended | break_character | max_duration
    say: str | None = None         # fixed text to speak (break character), never LLM text
    released_facts: list[str] = field(default_factory=list)
    panic: int | None = None


@dataclass
class CallSession:
    scenario: Scenario
    card: dict[str, ProtocolLine]
    state: CallerState
    transcript: list[Utterance] = field(default_factory=list)
    events: list[ProtocolEvent] = field(default_factory=list)
    max_duration_ms: int = 6 * 60_000

    def on_prompt(self, text: str, t_ms: int) -> Action:
        """1 safety.needs_break_character -> end with BREAK_CHARACTER, 2 detector.detect,
        3 scenario.step, 4 return speak with released facts and panic for the caller prompt."""
        raise NotImplementedError("Phase 1")

    def accept_caller_line(self, line: str, t_ms: int) -> str:
        """Run safety.caller_line_violation and safety.leaks_hidden_fact on an LLM line.
        Return it, or a FALLBACK_LINES entry if it fails. Store it in the transcript."""
        raise NotImplementedError("Phase 1")

    def on_interrupt(self, utterance_until_interrupt: str, t_ms: int) -> None:
        """Set heard_text on the last caller utterance: the trainee only heard this part."""
        raise NotImplementedError("Phase 1: US4")

    def on_dtmf(self, digit: str, t_ms: int) -> Action | None:
        """'*' ends the scenario (safety.END_KEY). Other digits are ignored."""
        raise NotImplementedError("Phase 1")
