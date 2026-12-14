"""Debrief builder. Pure. Turns events + intervals + the protocol card into cited FeedbackItems.
Every item quotes a protocol line and the call moment (Law 1, enforced by FeedbackItem)."""
from __future__ import annotations

from under150.domain.models import FeedbackItem, Intervals, ProtocolEvent, ProtocolLine, Scenario


def build_feedback(scenario: Scenario, events: list[ProtocolEvent], intervals: Intervals,
                   card: dict[str, ProtocolLine]) -> list[FeedbackItem]:
    """Order: the two AHA times first, then each missed scored event, then traps hit (gasping heard
    at t but recognition came later; patient left on the bed; apartment never asked)."""
    raise NotImplementedError("Phase 3")


def voice_debrief(intervals: Intervals, feedback: list[FeedbackItem]) -> str:
    """Short spoken scorecard read in the neutral system voice after the scenario ends.
    Two times, at most two misses, then NOT_A_PROTOCOL. Under 25 seconds spoken."""
    raise NotImplementedError("Phase 3")


def sms_scorecard(intervals: Intervals, feedback: list[FeedbackItem], report_url: str) -> str:
    """Only if A2P 10DLC (or toll-free verification) is approved (DECISIONS D7). Under 320 chars."""
    raise NotImplementedError("Phase 5 (nice-to-have)")
