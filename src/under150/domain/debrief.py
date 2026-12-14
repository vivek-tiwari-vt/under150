"""Debrief builder. Pure. Turns events + intervals + the protocol card into cited FeedbackItems.
Every item quotes a protocol line and the call moment (Law 1, enforced by FeedbackItem)."""
from __future__ import annotations

from collections.abc import Callable

from under150.domain.citations import NO_MATCHING_LINE
from under150.domain.clock import RECOGNITION_SIGNALS, fmt_mmss
from under150.domain.models import (
    COMPRESSION_TARGET_MS, PACK_EVENTS, RECOGNITION_TARGET_MS, CallType, Detector, EventType, FeedbackItem, Intervals,
    ProtocolEvent, ProtocolLine, Scenario,
)
from under150.domain.safety import NOT_A_PROTOCOL

NOT_HEARD = "Not scored yet: the rules can't hear this step. Check the transcript."
# Events with no line of their own on the cardiac card are cited by the nearest line's event.
LINE_EVENT = {EventType.ASKED_APARTMENT.value: EventType.ASKED_ADDRESS.value,
              EventType.ASKED_BREATHING.value: EventType.ASKED_BREATHING_NORMALLY.value}
# Cardiac checklist on top of compressions_require. Callback is on the card but not scored.
CARDIAC_REQUIRED = (EventType.ASKED_ADDRESS, EventType.ASKED_APARTMENT, EventType.ASKED_CONSCIOUS,
                    EventType.ASKED_BREATHING_NORMALLY, EventType.RECOGNIZED_ARREST)
MISSED_SAY = {
    EventType.ASKED_ADDRESS: "You never asked for the address.",
    EventType.ASKED_APARTMENT: "You never asked for the apartment or unit.",
    EventType.ASKED_CONSCIOUS: "You never asked if the patient was awake.",
    EventType.ASKED_BREATHING_NORMALLY: "You never asked if the patient was breathing normally.",
    EventType.RECOGNIZED_ARREST: "You never said this was cardiac arrest.",
    EventType.INSTRUCTED_FLOOR: "You never moved the patient to the floor.",
    EventType.INSTRUCTED_HANDS: "You never placed the caller's hands.",
    EventType.INSTRUCTED_PUSH: "You never told the caller to push.",
}


def _line(card: dict[str, ProtocolLine], event: str) -> ProtocolLine | None:
    """The first card line mapped to this event (by line order), or None when the card has none."""
    event = LINE_EVENT.get(event, event)
    hits = [ln for ln in card.values() if ln.event == event]
    return hits[0] if hits else None


def _first(events: list[ProtocolEvent], kinds: set[EventType] | frozenset[EventType]) -> ProtocolEvent | None:
    hits = sorted((e for e in events if e.type in kinds), key=lambda e: e.t_ms)
    return hits[0] if hits else None


def _item(card: dict[str, ProtocolLine], event: str, kind: str, message: str | None,
          evidence: ProtocolEvent | None = None) -> FeedbackItem | str:
    ln = _line(card, event)
    if ln is None:   # Law 1: no line, no cited feedback. The gap is said plainly instead (D5).
        return f"{message or event.replace('_', ' ')} ({NO_MATCHING_LINE})"
    return FeedbackItem(kind=kind, message=message or f"You missed the {ln.step.lower()} step, line {ln.line_id}.", protocol_line_id=ln.line_id, quoted_line=ln.text,
                        evidence_t_ms=evidence.t_ms if evidence else None,
                        evidence_text=evidence.utterance if evidence else None)


def _time_items(events: list[ProtocolEvent], iv: Intervals, s: Scenario,
                card: dict[str, ProtocolLine]) -> list[FeedbackItem | str | None]:
    out: list[FeedbackItem | str | None] = []
    rec = _first(events, RECOGNITION_SIGNALS) if iv.recognition_ms is not None else None
    last = next((e for e in sorted(events, key=lambda e: e.t_ms)
                 if e.type in set(s.compressions_require) and e.t_ms == iv.first_compression_ms), None)
    if rec is None:
        out.append(_item(card, "recognized_arrest", "missed", "The arrest was never recognized."))
    else:
        kind = "met" if rec.t_ms < RECOGNITION_TARGET_MS else "late"
        out.append(_item(card, "clock", kind, f"Recognized the arrest at {fmt_mmss(rec.t_ms)}. "
                         f"Target is under {fmt_mmss(RECOGNITION_TARGET_MS)}.", rec))
    if last is None:   # never started, or only an LLM-detected event claimed it
        out.append(_item(card, "clock", "missed", "Compressions never started."))
    else:
        kind = "met" if last.t_ms < COMPRESSION_TARGET_MS else "late"
        out.append(_item(card, "clock", kind, f"First compression at {fmt_mmss(last.t_ms)}. "
                         f"Target is under {fmt_mmss(COMPRESSION_TARGET_MS)}.", last))
    return out


def _trap_items(s: Scenario, events: list[ProtocolEvent], card: dict[str, ProtocolLine],
                missed: set[EventType]) -> list[FeedbackItem | str | None]:
    """Traps hit. A trap whose cause is already listed as missed is not repeated."""
    def of(t: EventType) -> list[ProtocolEvent]:
        return sorted((e for e in events if e.type is t), key=lambda e: e.t_ms)

    out: list[FeedbackItem | str | None] = []
    breath = _first(events, {EventType.ASKED_BREATHING, EventType.ASKED_BREATHING_NORMALLY})
    rec = _first(events, {EventType.RECOGNIZED_ARREST})
    checks: dict[str, Callable[[], FeedbackItem | str | None]] = {}

    def agonal() -> FeedbackItem | str | None:
        if breath and rec and rec.t_ms - breath.t_ms > 15_000:
            return _item(card, "recognized_arrest", "late",
                         f"The caller described the breathing at {fmt_mmss(breath.t_ms)}, but you called it "
                         f"cardiac arrest at {fmt_mmss(rec.t_ms)}.", breath)
        return None

    def on_bed() -> FeedbackItem | str | None:
        floor, cpr = _first(events, {EventType.INSTRUCTED_FLOOR}), _first(
            events, {EventType.INSTRUCTED_HANDS, EventType.INSTRUCTED_PUSH})
        if floor and cpr and floor.t_ms > cpr.t_ms:
            return _item(card, "instructed_floor", "late", "You started CPR on the bed and moved the patient later.",
                         floor)
        return None

    def address_first_ask() -> FeedbackItem | str | None:
        asks = of(EventType.ASKED_ADDRESS)
        if len(asks) == 1:
            return _item(card, "asked_address", "note",
                         "The caller did not give the street on the first ask, and you did not ask again.", asks[0])
        return None

    def breathing_normally() -> FeedbackItem | str | None:
        plain = _first(events, {EventType.ASKED_BREATHING})
        if plain and EventType.ASKED_BREATHING_NORMALLY in missed:
            return _item(card, "asked_breathing_normally", "note",
                         "You asked if the patient was breathing, not if they were breathing normally.", plain)
        return None

    checks = {"agonal_breathing": agonal, "breathing_yes_but_agonal": breathing_normally,
              "unsure_breathing": breathing_normally, "patient_on_bed": on_bed,
              "address_withheld_first_ask": address_first_ask}
    done: set[Callable[[], FeedbackItem | str | None]] = set()
    for trap in s.traps:
        fn = checks.get(trap)
        if fn and fn not in done:
            done.add(fn)
            out.append(fn())
    return out


# A missed step is also a trap hit when the scenario sets that trap (memory, issue #14).
MISSED_TRAP = {EventType.ASKED_APARTMENT: ("missing_apartment",), EventType.INSTRUCTED_FLOOR: ("patient_on_bed",),
               EventType.RECOGNIZED_ARREST: ("agonal_breathing", "breathing_yes_but_agonal"),
               EventType.ASKED_BREATHING_NORMALLY: ("unsure_breathing", "breathing_yes_but_agonal")}
TRAP_LINE_TRAPS = {"late:L5": "agonal_breathing", "late:L7": "patient_on_bed", "note:L1": "address_withheld_first_ask",
                   "note:L4": ("unsure_breathing", "breathing_yes_but_agonal")}


def trap_of(scenario: Scenario, item: FeedbackItem, missed_event: EventType | None = None) -> str | None:
    """Which of the scenario's traps a feedback item shows the trainee fell for, if any."""
    names = MISSED_TRAP.get(missed_event, ()) if missed_event else TRAP_LINE_TRAPS.get(
        f"{item.kind}:{item.protocol_line_id}", ())
    names = (names,) if isinstance(names, str) else names
    if missed_event is None and item.kind == "missed" and item.protocol_line_id in {"L5", "L6"}:
        names = MISSED_TRAP[EventType.RECOGNIZED_ARREST]
    return next((t for t in names if t in scenario.traps), None)


def tagged_feedback(scenario: Scenario, events: list[ProtocolEvent], intervals: Intervals,
                    card: dict[str, ProtocolLine]) -> list[tuple[FeedbackItem, str | None]]:
    """build_feedback plus the trap each item shows, for the store and trainee memory."""
    by_message = {MISSED_SAY.get(e): e for e in MISSED_SAY}
    out = []
    for f in build_feedback(scenario, events, intervals, card):
        ev = by_message.get(f.message) if f.kind == "missed" else None
        out.append((f, trap_of(scenario, f, ev)))
    return out


def _build(scenario: Scenario, events: list[ProtocolEvent], intervals: Intervals,
           card: dict[str, ProtocolLine]) -> list[FeedbackItem | str]:
    """Order: the two AHA times first, then each missed scored event, then traps hit (gasping heard
    at t but recognition came later; patient left on the bed; apartment never asked).
    A pack call is a checklist instead: its required_events in order, each met (with the moment) or missed.
    LLM-detected events never count (Safety Law rule 4)."""
    events = [e for e in events if e.detector is not Detector.LLM]
    seen = {e.type for e in events}
    cardiac = scenario.call_type is CallType.CARDIAC_ARREST
    required = list(dict.fromkeys(
        (*CARDIAC_REQUIRED, *scenario.compressions_require) if cardiac else scenario.required_events))
    missed = [e for e in required if e not in seen]

    items: list[FeedbackItem | str | None] = _time_items(events, intervals, scenario, card) if cardiac else []
    for e in required:
        if not cardiac and e in seen:   # a pack review is a checklist: covered steps show with the call moment
            hit = _first(events, {e})
            items.append(_item(card, e.value, "met", f"You covered this at {fmt_mmss(hit.t_ms)}.", hit))
            continue
        if e in seen:
            continue
        if cardiac and e is EventType.RECOGNIZED_ARREST and intervals.recognition_ms is None:
            continue   # already said by the recognition time item
        # Pack events have no detector rules yet (PRD US13): saying "you missed it" could be false.
        say = NOT_HEARD if e in PACK_EVENTS else None
        items.append(_item(card, e.value, "missed", MISSED_SAY.get(e, say)))
    items += _trap_items(scenario, events, card, set(missed))
    return [i for i in items if i is not None]


def build_feedback(scenario: Scenario, events: list[ProtocolEvent], intervals: Intervals,
                   card: dict[str, ProtocolLine]) -> list[FeedbackItem]:
    """Cited items only, in order (see _build)."""
    return [i for i in _build(scenario, events, intervals, card) if isinstance(i, FeedbackItem)]


def uncited(scenario: Scenario, events: list[ProtocolEvent], intervals: Intervals,
            card: dict[str, ProtocolLine]) -> list[str]:
    """Feedback the card has no confirmed line for, each ending 'no matching line on your card'."""
    return [i for i in _build(scenario, events, intervals, card) if isinstance(i, str)]


def voice_debrief(intervals: Intervals, feedback: list[FeedbackItem], timed: bool = True) -> str:
    """Short spoken scorecard read in the neutral system voice after the scenario ends.
    Two times, at most two misses, then NOT_A_PROTOCOL. Under 25 seconds spoken (under 70 words)."""
    parts = ["Scenario over."]
    if timed:
        parts.append(f"Recognition at {fmt_mmss(intervals.recognition_ms)}, target 1:30.")
        parts.append(f"First compression at {fmt_mmss(intervals.first_compression_ms)}, target 2:30.")
    misses = [f.message for f in feedback if f.kind == "missed" and f.message != NOT_HEARD][:2]
    tail = [NOT_A_PROTOCOL]
    while misses and len(" ".join(parts + misses + tail).split()) >= 70:
        misses.pop()
    return " ".join(parts + misses + tail)


def sms_scorecard(intervals: Intervals, feedback: list[FeedbackItem], report_url: str) -> str:
    """Only if A2P 10DLC (or toll-free verification) is approved (DECISIONS D7). Under 320 chars."""
    head = (f"Under150 Training call. Recognition {fmt_mmss(intervals.recognition_ms)} (target 1:30), "
            f"first compression {fmt_mmss(intervals.first_compression_ms)} (target 2:30).")
    tail = f" Report: {report_url} Not a certified protocol."
    miss = next((f.message for f in feedback if f.kind == "missed"), "")
    body = f"{head} {miss}".rstrip() + tail
    return body if len(body) <= 320 else head + tail
