"""Debrief builder. Pure. Turns events + intervals + the protocol card into cited FeedbackItems.
Every item quotes a protocol line and the call moment (Law 1, enforced by FeedbackItem)."""

from __future__ import annotations

import re
from collections.abc import Callable

from under150.domain.citations import NO_MATCHING_LINE
from under150.domain.clock import RECOGNITION_SIGNALS, fmt_mmss, seconds
from under150.domain.detector import detect
from under150.domain.models import (
    COMPRESSION_TARGET_MS,
    RECOGNITION_TARGET_MS,
    CallType,
    Detector,
    EventType,
    FeedbackItem,
    Intervals,
    ProtocolEvent,
    ProtocolLine,
    Scenario,
)
from under150.domain.safety import NOT_A_PROTOCOL

# Events with no line of their own on the cardiac card are cited by the nearest line's event.
LINE_EVENT = {
    EventType.ASKED_APARTMENT.value: EventType.ASKED_ADDRESS.value,
    EventType.ASKED_BREATHING.value: EventType.ASKED_BREATHING_NORMALLY.value,
}
# Cardiac checklist on top of compressions_require. Callback is on the card but not scored.
CARDIAC_REQUIRED = (
    EventType.ASKED_ADDRESS,
    EventType.ASKED_APARTMENT,
    EventType.ASKED_CONSCIOUS,
    EventType.ASKED_BREATHING_NORMALLY,
    EventType.RECOGNIZED_ARREST,
)
E = EventType
# A trainer's voice after the call: short, plain, the why in a few words. "I didn't hear" because the
# rules can miss a step that was said; the trainee can contest it on the report.
MISSED_SAY = {
    E.ASKED_ADDRESS: "I didn't hear you get the address. Get it first, every call: nobody rolls without it.",
    E.ASKED_APARTMENT: "I didn't hear you ask for the apartment or unit number. Without it the crew loses minutes finding the door.",
    E.ASKED_CALLBACK: "I didn't hear you get a callback number. If the line drops, you can't get them back.",
    E.ASKED_CONSCIOUS: "I didn't hear you ask if they were awake. That's one of the two questions that find an arrest.",
    E.ASKED_BREATHING_NORMALLY: "I didn't hear you ask if the breathing was normal. Ask for normal: gasping gets a yes to 'breathing'.",
    E.RECOGNIZED_ARREST: "I didn't hear you call it cardiac arrest out loud. Saying it is what starts CPR.",
    E.INSTRUCTED_FLOOR: "I didn't hear you get the patient on the floor. A bed is too soft to push on.",
    E.INSTRUCTED_HANDS: "I didn't hear you place their hands: heel of the hand, center of the chest.",
    E.INSTRUCTED_PUSH: "I didn't hear you tell them to push hard and fast.",
    E.ASKED_CAN_SPEAK: "I didn't hear you ask if they could talk or cough. That's how you tell a blocked airway from a working cough.",
    E.INSTRUCTED_BACK_BLOWS: "I didn't hear back blows. Five firm ones between the shoulder blades come first.",
    E.INSTRUCTED_ABDOMINAL_THRUSTS: "I didn't hear abdominal thrusts. Five of them go right after the back blows.",
    E.INSTRUCTED_ALTERNATE: "I didn't hear you tell them to keep alternating until it comes out. One round is rarely enough.",
    E.ASKED_FACE: "I didn't hear the smile check. One side drooping is a stroke sign you can hear described.",
    E.ASKED_ARM: "I didn't hear the arm check: both arms up, does one drift down?",
    E.ASKED_SPEECH: "I didn't hear the speech check: a simple sentence, repeated back.",
    E.ASKED_LAST_KNOWN_WELL: "I didn't hear you ask when they were last normal. When the caller noticed is a different time.",
    E.ASKED_SUBSTANCE: "I didn't hear you ask what they took, or whether there's a naloxone kit.",
    E.INSTRUCTED_NALOXONE: "I didn't hear you tell them to use the naloxone kit as the instructions in the package say.",
    E.ASKED_ANYONE_INSIDE: "I didn't hear you ask if anyone was still inside. The crew needs that before they pull up.",
    E.INSTRUCTED_GET_OUT: "I didn't hear you tell them to get out, staying low under the smoke.",
    E.INSTRUCTED_CLOSE_DOORS: "I didn't hear you tell them to close doors. A shut door holds back smoke and fire.",
    E.INSTRUCTED_STAY_OUT: "I didn't hear you tell them to stay out. Callers go back in for people; say it plainly.",
    E.INSTRUCTED_STAY_ON_LINE: "I didn't hear you keep them on the line.",
    E.ASKED_SAFE_TO_TALK: "I didn't hear you check if they could talk freely. Yes-or-no questions keep a quiet caller safe.",
    E.ASKED_CALLER_SAFE: "I didn't hear you ask if the caller was safe where they are.",
    E.ASKED_SUSPECT_LOCATION: "I didn't hear you ask where the other person is now.",
    E.ASKED_WEAPONS: "I didn't hear you ask about weapons. Officers need that before they walk in.",
    E.ASKED_INJURIES: "I didn't hear you ask if anyone was hurt.",
    E.ASKED_OTHERS_PRESENT: "I didn't hear you ask who else is there, kids included.",
}
# The apartment miss when the caller never gave the street either (s1 dodges the first address ask).
APARTMENT_NO_STREET = (
    "You never got the street address, and I didn't hear you ask for the apartment or unit number. "
    "Ask again until you have both."
)


def _street_given(s: Scenario, events: list[ProtocolEvent]) -> bool:
    """The caller said the address: enough address asks for a fact it reveals (two for a dodged first ask)."""
    facts = [f for f in s.facts if EventType.ASKED_ADDRESS in f.revealed_by]
    asks = sum(e.type is EventType.ASKED_ADDRESS for e in events)
    return not facts or any(asks >= (2 if f.repeat_needed else 1) for f in facts)


def _quote(ev: ProtocolEvent, words: int = 8) -> str:
    """The words that earned the event: the first comma part, else sentence, the detector hears it in.
    "Help is coming. I need you to start CPR." quotes “I need you to start CPR”, not the first sentence."""
    for sent in re.split(r"(?<=[.?!])\s+", ev.utterance.strip()):
        for part in [*re.split(r",\s*", sent), sent]:
            if ev.type in {x.type for x in detect(part, ev.t_ms)}:
                return _q(part, words)
    return _q(ev.utterance, words)


def _q(text: str, words: int = 8) -> str:
    """The trainee's own words, short: the first sentence, at most `words` words."""
    first = re.split(r"(?<=[.?!])\s", text.strip(), maxsplit=1)[0].rstrip(".?!,")
    w = first.split()
    return f"“{' '.join(w[:words])}{'...' if len(w) > words else ''}”"


def _over(t_ms: int, target_ms: int) -> str:
    return f"{(t_ms - target_ms) // 1000} seconds past {fmt_mmss(target_ms)}"


def _line(card: dict[str, ProtocolLine], event: str) -> ProtocolLine | None:
    """The first card line mapped to this event (by line order), or None when the card has none."""
    event = LINE_EVENT.get(event, event)
    hits = [ln for ln in card.values() if ln.event == event]
    return hits[0] if hits else None


def _first(events: list[ProtocolEvent], kinds: set[EventType] | frozenset[EventType]) -> ProtocolEvent | None:
    hits = sorted((e for e in events if e.type in kinds), key=lambda e: e.t_ms)
    return hits[0] if hits else None


def _item(
    card: dict[str, ProtocolLine], event: str, kind: str, message: str | None, evidence: ProtocolEvent | None = None
) -> FeedbackItem | str:
    ln = _line(card, event)
    if ln is None:  # Law 1: no line, no cited feedback. The gap is said plainly instead (D5).
        return f"{message or event.replace('_', ' ')} ({NO_MATCHING_LINE})"
    return FeedbackItem(
        kind=kind,
        message=message or f"You missed the {ln.step.lower()} step, line {ln.line_id}.",
        protocol_line_id=ln.line_id,
        quoted_line=ln.text,
        evidence_t_ms=evidence.t_ms if evidence else None,
        evidence_text=evidence.utterance if evidence else None,
    )


def _time_items(
    events: list[ProtocolEvent], iv: Intervals, s: Scenario, card: dict[str, ProtocolLine]
) -> list[FeedbackItem | str | None]:
    out: list[FeedbackItem | str | None] = []
    rec = _first(events, RECOGNITION_SIGNALS) if iv.recognition_ms is not None else None
    if rec is not None:  # said and inferred in one turn: "You called it" (same moment, so the same time)
        rec = _first([e for e in events if e.t_ms == rec.t_ms], {EventType.RECOGNIZED_ARREST}) or rec
    last = next(
        (
            e
            for e in sorted(events, key=lambda e: e.t_ms)
            if e.type in set(s.compressions_require) and e.t_ms == iv.first_compression_ms
        ),
        None,
    )
    if rec is None:
        out.append(
            _item(
                card,
                "recognized_arrest",
                "missed",
                "The arrest was never called. Not awake and not breathing normally: say it out loud, then CPR.",
            )
        )
    else:
        kind = "met" if rec.t_ms < RECOGNITION_TARGET_MS else "late"
        source = (
            "You called it" if rec.type is EventType.RECOGNIZED_ARREST else "Recognition inferred from an instruction"
        )
        out.append(
            _item(
                card,
                "clock",
                kind,
                f"{source} at {fmt_mmss(rec.t_ms)}: {_quote(rec)}. "
                + (
                    f"Inside {fmt_mmss(RECOGNITION_TARGET_MS)}, that's the job."
                    if kind == "met"
                    else f"That's {_over(rec.t_ms, RECOGNITION_TARGET_MS)}. Call it the moment the breathing sounds wrong."
                ),
                rec,
            )
        )
    if last is None:  # at least one scenario-required instruction not detected
        out.append(
            _item(
                card,
                "clock",
                "missed",
                f"I didn't hear every required instruction, so the {fmt_mmss(COMPRESSION_TARGET_MS)} clock never stopped.",
            )
        )
    else:
        kind = "met" if last.t_ms < COMPRESSION_TARGET_MS else "late"
        out.append(
            _item(
                card,
                "clock",
                kind,
                f"Required instructions complete at {fmt_mmss(last.t_ms)}: {_quote(last)}. "
                + (
                    f"Under {fmt_mmss(COMPRESSION_TARGET_MS)}, good."
                    if kind == "met"
                    else f"That's {_over(last.t_ms, COMPRESSION_TARGET_MS)}. Once you call it, go straight to hands and push."
                ),
                last,
            )
        )
    return out


def _trap_items(
    s: Scenario, events: list[ProtocolEvent], card: dict[str, ProtocolLine], missed: set[EventType]
) -> list[FeedbackItem | str | None]:
    """Traps hit. A trap whose cause is already listed as missed is not repeated."""

    def of(t: EventType) -> list[ProtocolEvent]:
        return sorted((e for e in events if e.type is t), key=lambda e: e.t_ms)

    out: list[FeedbackItem | str | None] = []
    breath = _first(events, {EventType.ASKED_BREATHING, EventType.ASKED_BREATHING_NORMALLY})
    rec = _first(events, {EventType.RECOGNIZED_ARREST})
    checks: dict[str, Callable[[], FeedbackItem | str | None]] = {}

    def agonal() -> FeedbackItem | str | None:
        if breath and rec and rec.t_ms - breath.t_ms > 15_000:
            return _item(
                card,
                "recognized_arrest",
                "late",
                f"You heard about the breathing at {fmt_mmss(breath.t_ms)} but didn't call it until "
                f"{fmt_mmss(rec.t_ms)}. Gasping isn't breathing: call it right there.",
                breath,
            )
        return None

    def on_bed() -> FeedbackItem | str | None:
        floor, cpr = (
            _first(events, {EventType.INSTRUCTED_FLOOR}),
            _first(events, {EventType.INSTRUCTED_HANDS, EventType.INSTRUCTED_PUSH}),
        )
        if floor and cpr and floor.t_ms > cpr.t_ms:
            return _item(
                card,
                "instructed_floor",
                "late",
                "CPR started on the bed and the move came after. Floor first, then hands.",
                floor,
            )
        return None

    def address_first_ask() -> FeedbackItem | str | None:
        asks = of(EventType.ASKED_ADDRESS)
        if len(asks) == 1:
            return _item(
                card,
                "asked_address",
                "note",
                "They dodged the address the first time and you let it go. Ask again until you have it.",
                asks[0],
            )
        return None

    def breathing_normally() -> FeedbackItem | str | None:
        plain = _first(events, {EventType.ASKED_BREATHING})
        if plain and EventType.ASKED_BREATHING_NORMALLY in missed:
            return _item(
                card,
                "asked_breathing_normally",
                "note",
                f"You asked {_q(plain.utterance)} and stopped there. Ask if it's normal: "
                "a gasping patient gets a yes to 'breathing'.",
                plain,
            )
        return None

    checks = {
        "agonal_breathing": agonal,
        "breathing_yes_but_agonal": breathing_normally,
        "unsure_breathing": breathing_normally,
        "patient_on_bed": on_bed,
        "address_withheld_first_ask": address_first_ask,
    }
    done: set[Callable[[], FeedbackItem | str | None]] = set()
    for trap in s.traps:
        fn = checks.get(trap)
        if fn and fn not in done:
            done.add(fn)
            out.append(fn())
    return out


def _second_ask(s: Scenario, events: list[ProtocolEvent], card: dict[str, ProtocolLine]) -> list[FeedbackItem | str]:
    """Pack traps: this caller only gives the whole answer on a second ask (the time they noticed before the
    last-known-normal time; the naloxone kit after the pills). One ask means the trainee took the first answer."""
    out: list[FeedbackItem | str] = []
    for ev in dict.fromkeys(e for f in s.facts if f.repeat_needed for e in f.revealed_by if e in s.required_events):
        asks = sorted((x for x in events if x.type is ev), key=lambda x: x.t_ms)
        if len(asks) == 1:
            out.append(
                _item(
                    card,
                    ev.value,
                    "note",
                    f"You asked once, {_q(asks[0].utterance)}, and took the first "
                    "answer. This caller only gives the rest when you ask again.",
                    asks[0],
                )
            )
    return out


# A missed step is also a trap hit when the scenario sets that trap (memory, issue #14).
MISSED_TRAP = {
    EventType.ASKED_APARTMENT: ("missing_apartment",),
    EventType.INSTRUCTED_FLOOR: ("patient_on_bed",),
    EventType.RECOGNIZED_ARREST: ("agonal_breathing", "breathing_yes_but_agonal"),
    EventType.ASKED_BREATHING_NORMALLY: ("unsure_breathing", "breathing_yes_but_agonal"),
}
TRAP_LINE_TRAPS = {
    "late:L5": "agonal_breathing",
    "late:L7": "patient_on_bed",
    "note:L1": "address_withheld_first_ask",
    "note:L4": ("unsure_breathing", "breathing_yes_but_agonal"),
}


# Why this call (US10): said only when the weakest-trap pick chose the scenario. Keys are every trap the
# memory can return (MISSED_TRAP, TRAP_LINE_TRAPS); a test holds them together.
TRAP_PICKED = {
    "agonal_breathing": "This call tested gasping that sounds like breathing, your most missed trap lately.",
    "breathing_yes_but_agonal": "This call tested a caller who says he's breathing when it's gasping, "
    "your most missed trap lately.",
    "unsure_breathing": "This call tested a caller who isn't sure he's breathing, your most missed trap lately.",
    "missing_apartment": "This call tested the missing apartment number, your most missed trap lately.",
    "patient_on_bed": "This call tested a patient left on the bed, your most missed trap lately.",
    "address_withheld_first_ask": "This call tested the address dodged on the first ask, your most missed trap lately.",
}


def picked_line(trap: str) -> str:
    return TRAP_PICKED.get(trap, f"This call tested the trap {trap.replace('_', ' ')}, your most missed lately.")


def trap_of(scenario: Scenario, item: FeedbackItem, missed_event: EventType | None = None) -> str | None:
    """Which of the scenario's traps a feedback item shows the trainee fell for, if any."""
    names = (
        MISSED_TRAP.get(missed_event, ())
        if missed_event
        else TRAP_LINE_TRAPS.get(f"{item.kind}:{item.protocol_line_id}", ())
    )
    names = (names,) if isinstance(names, str) else names
    if missed_event is None and item.kind == "missed" and item.protocol_line_id in {"L5", "L6"}:
        names = MISSED_TRAP[EventType.RECOGNIZED_ARREST]
    return next((t for t in names if t in scenario.traps), None)


def tagged_feedback(
    scenario: Scenario, events: list[ProtocolEvent], intervals: Intervals, card: dict[str, ProtocolLine]
) -> list[tuple[FeedbackItem, str | None]]:
    """build_feedback plus the trap each item shows, for the store and trainee memory."""
    by_message = {MISSED_SAY.get(e): e for e in MISSED_SAY} | {APARTMENT_NO_STREET: EventType.ASKED_APARTMENT}
    out = []
    for f in build_feedback(scenario, events, intervals, card):
        ev = by_message.get(f.message) if f.kind == "missed" else None
        out.append((f, trap_of(scenario, f, ev)))
    return out


def _build(
    scenario: Scenario, events: list[ProtocolEvent], intervals: Intervals, card: dict[str, ProtocolLine]
) -> list[FeedbackItem | str]:
    """Order: the two AHA times first, then each missed scored event, then traps hit (gasping heard
    at t but recognition came later; patient left on the bed; apartment never asked).
    A pack call is a checklist instead: its required_events in order, each met (with the moment) or missed.
    LLM-detected events never count (Safety Law rule 4)."""
    events = [e for e in events if e.detector is not Detector.LLM]
    seen = {e.type for e in events}
    cardiac = scenario.call_type is CallType.CARDIAC_ARREST
    required = list(
        dict.fromkeys((*CARDIAC_REQUIRED, *scenario.compressions_require) if cardiac else scenario.required_events)
    )
    missed = [e for e in required if e not in seen]

    items: list[FeedbackItem | str | None] = _time_items(events, intervals, scenario, card) if cardiac else []
    for e in required:
        if not cardiac and e in seen:  # a pack review is a checklist: covered steps show with the call moment
            hit = _first(events, {e})
            # The report prints the trainee's words right under this, so the message does not quote them again.
            items.append(
                _item(
                    card,
                    e.value,
                    "met",
                    ("Right question" if e.value.startswith("asked_") else "Clear instruction")
                    + f", at {fmt_mmss(hit.t_ms)}.",
                    hit,
                )
            )
            continue
        if e in seen:
            continue
        if cardiac and e is EventType.RECOGNIZED_ARREST and intervals.recognition_ms is None:
            continue  # already said by the recognition time item
        say = MISSED_SAY.get(e)
        if e is EventType.ASKED_APARTMENT and not _street_given(scenario, events):
            say = APARTMENT_NO_STREET
        items.append(_item(card, e.value, "missed", say))
    items += _trap_items(scenario, events, card, set(missed)) if cardiac else _second_ask(scenario, events, card)
    return [i for i in items if i is not None]


def build_feedback(
    scenario: Scenario, events: list[ProtocolEvent], intervals: Intervals, card: dict[str, ProtocolLine]
) -> list[FeedbackItem]:
    """Cited items only, in order (see _build)."""
    return [i for i in _build(scenario, events, intervals, card) if isinstance(i, FeedbackItem)]


def uncited(
    scenario: Scenario, events: list[ProtocolEvent], intervals: Intervals, card: dict[str, ProtocolLine]
) -> list[str]:
    """Feedback the card has no confirmed line for, each ending 'no matching line on your card'."""
    return [i for i in _build(scenario, events, intervals, card) if isinstance(i, str)]


# A call that failed or where the line heard nothing: not scored, so no misses and nothing for trainee memory
END_CUE = "Scenario over. "  # the phone line's spoken end marker; the simulator page has its own (api/app.py)
NOT_SCORED = f"{END_CUE}This call did not complete, so nothing was scored. {NOT_A_PROTOCOL}"


def _against(ms: int, line_ms: int) -> str:
    """'20 seconds past the 1:30 practice line', '1 second inside...', 'right on...'. Whole seconds, like the clock."""
    gap, line = ms // 1000 - line_ms // 1000, f"the {fmt_mmss(line_ms)} practice line"
    return f"right on {line}" if gap == 0 else f"{seconds(abs(gap))} {'past' if gap > 0 else 'inside'} {line}"


def voice_debrief(
    intervals: Intervals, feedback: list[FeedbackItem], timed: bool = True, uncited: int = 0, picked: str | None = None
) -> str:
    """Short spoken scorecard read in the neutral system voice after the scenario ends.
    Two times, at most two misses or notes (misses first), then NOT_A_PROTOCOL. Under 25 seconds spoken (under
    70 words). A note counts: "they dodged the address and you let it go" is as serious as a miss."""
    parts = [END_CUE.strip(), *([picked_line(picked)] if picked else [])]
    if timed:
        rec, comp = intervals.recognition_ms, intervals.first_compression_ms
        parts.append(
            "You didn't recognize the arrest. The practice line is 1:30."
            if rec is None
            else f"You recognized the arrest at {fmt_mmss(rec)}, {_against(rec, 90_000)}."
        )
        parts.append(
            "The instructions weren't all given. The practice line is 2:30."
            if comp is None
            else f"All the instructions were in by {fmt_mmss(comp)}, {_against(comp, 150_000)}."
        )
    misses = [f.message for kind in ("missed", "note") for f in feedback if f.kind == kind][:2]
    tail = [NOT_A_PROTOCOL]
    if uncited:  # an uploaded card without a confirmed line for some notes (D5)
        tail.insert(0, f"{uncited} {'note has' if uncited == 1 else 'notes have'} {NO_MATCHING_LINE}.")
    while misses and len(" ".join(parts + misses + tail).split()) >= 70:
        misses.pop()
    return " ".join(parts + misses + tail)


def sms_scorecard(intervals: Intervals, feedback: list[FeedbackItem], report_url: str) -> str:
    """Only if A2P 10DLC (or toll-free verification) is approved (DECISIONS D7). At most 320 characters,
    always with the link and NOT_A_PROTOCOL: the first miss goes first, then the full line falls back to
    its short form. Raises ValueError when even that does not fit (a link that long is a bug upstream)."""
    head = (
        f"Under150 Training call. Recognition {fmt_mmss(intervals.recognition_ms)} (practice target 1:30), "
        f"required instructions: {fmt_mmss(intervals.first_compression_ms)} (practice target 2:30)."
    )
    miss = next((f.message for f in feedback if f.kind == "missed"), "")
    for extra, note in ((miss, NOT_A_PROTOCOL), ("", NOT_A_PROTOCOL), ("", "Not a certified protocol.")):
        body = f"{head} {extra}".rstrip() + f" Report: {report_url} {note}"
        if len(body) <= 320:
            return body
    raise ValueError("report link too long for a 320-character text")
