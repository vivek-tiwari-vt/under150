"""Drill the miss: restart a finished call at the moment just before its first missed or late step,
so the trainee practises only that decision. Pure. Uses the real session and state machine.

The moment is the trainee turn whose caller reply is the cue for the step (CUE), for example the turn
that asked about breathing, answered "he's making this snoring, gasping sound": calling the arrest is
the next decision. A step with no cue on this call restarts from the beginning.
"""
from __future__ import annotations

from dataclasses import dataclass

from under150.domain.clock import RECOGNITION_SIGNALS, fmt_mmss
from under150.domain.debrief import CARDIAC_REQUIRED, MISSED_SAY, _first, _item
from under150.domain.models import (
    COMPRESSION_TARGET_MS, RECOGNITION_TARGET_MS, CallType, EventType as E, FeedbackItem, Intervals, ProtocolEvent,
    ProtocolLine, Scenario, Speaker, Utterance,
)
from under150.domain.scenario import initial_state
from under150.domain.session import CallSession

# step -> the trainee events whose caller reply calls for it, in preference order
CUE: dict[E, tuple[E, ...]] = {
    E.ASKED_APARTMENT: (E.ASKED_ADDRESS,),
    E.ASKED_CALLBACK: (E.ASKED_ADDRESS,),
    E.ASKED_BREATHING_NORMALLY: (E.ASKED_BREATHING, E.ASKED_CONSCIOUS),
    E.RECOGNIZED_ARREST: (E.ASKED_BREATHING_NORMALLY, E.ASKED_BREATHING),
    E.INSTRUCTED_FLOOR: (E.RECOGNIZED_ARREST, E.INSTRUCTED_HANDS, E.INSTRUCTED_PUSH),
    E.INSTRUCTED_HANDS: (E.RECOGNIZED_ARREST,),
    E.INSTRUCTED_PUSH: (E.INSTRUCTED_HANDS, E.RECOGNIZED_ARREST),
    E.INSTRUCTED_BACK_BLOWS: (E.ASKED_CAN_SPEAK,),
    E.INSTRUCTED_ABDOMINAL_THRUSTS: (E.INSTRUCTED_BACK_BLOWS,),
    E.INSTRUCTED_ALTERNATE: (E.INSTRUCTED_ABDOMINAL_THRUSTS,),
    E.ASKED_LAST_KNOWN_WELL: (E.ASKED_SPEECH, E.ASKED_ARM, E.ASKED_FACE),
    E.INSTRUCTED_NALOXONE: (E.ASKED_SUBSTANCE,),
    E.INSTRUCTED_GET_OUT: (E.ASKED_ANYONE_INSIDE, E.ASKED_ADDRESS),
    E.INSTRUCTED_STAY_OUT: (E.INSTRUCTED_GET_OUT,),
    E.INSTRUCTED_CLOSE_DOORS: (E.INSTRUCTED_GET_OUT, E.ASKED_ANYONE_INSIDE),
    E.ASKED_WEAPONS: (E.ASKED_SUSPECT_LOCATION,),
}


@dataclass(frozen=True)
class Moment:
    target: E                 # the step to practise
    cue_t_ms: int | None      # the trainee turn the drill restarts after; None = from the start
    before_ms: int | None     # when the step happened on the first try; None = missed


def achieves(target: E) -> frozenset[E]:
    """Events that count as doing the step (recognition can be shown by a hands or push instruction)."""
    return RECOGNITION_SIGNALS if target is E.RECOGNIZED_ARREST else frozenset({target})


def _cue(events: list[ProtocolEvent], target: E, before_ms: int | None) -> int | None:
    for kind in CUE.get(target, ()):
        hit = _first([e for e in events if before_ms is None or e.t_ms < before_ms], {kind})
        if hit:
            return hit.t_ms
    return None


def _slips(s: Scenario, events: list[ProtocolEvent], iv: Intervals) -> list[tuple[E, int | None]]:
    """(step, first-try time or None) for every step missed or late, in card order."""
    seen = {e.type for e in events}
    if s.call_type is not CallType.CARDIAC_ARREST:
        return [(e, None) for e in s.required_events if e not in seen]
    out: list[tuple[E, int | None]] = []
    breath = _first(events, {E.ASKED_BREATHING, E.ASKED_BREATHING_NORMALLY})
    rec = iv.recognition_ms
    if rec is None or rec >= RECOGNITION_TARGET_MS or (breath and rec - breath.t_ms > 15_000):   # the agonal trap rule
        out.append((E.RECOGNIZED_ARREST, rec))
    for e in dict.fromkeys((*CARDIAC_REQUIRED, *s.compressions_require)):
        if e is E.RECOGNIZED_ARREST:
            continue
        if e not in seen:
            out.append((e, None))
        elif e in s.compressions_require and iv.first_compression_ms is not None \
                and iv.first_compression_ms >= COMPRESSION_TARGET_MS and _first(events, {e}).t_ms == iv.first_compression_ms:
            out.append((e, iv.first_compression_ms))   # the instruction that completed the set late
    return out


def pick_moment(s: Scenario, events: list[ProtocolEvent], iv: Intervals) -> Moment | None:
    """The earliest moment something went wrong, or None when nothing was missed or late."""
    moments = [Moment(e, _cue(events, e, t), t) for e, t in _slips(s, events, iv)]
    # A step whose cue never came is not its own moment: the earlier missed step is (thrusts after no back blows).
    moments = [m for m in moments if m.cue_t_ms is not None or m.target not in CUE] or moments
    return min(moments, key=lambda m: -1 if m.cue_t_ms is None else m.cue_t_ms, default=None)


def replay(s: Scenario, card: dict[str, ProtocolLine], transcript: list[Utterance], seed: str = "") -> CallSession:
    """A fresh session fed the stored turns: trainee lines through on_prompt (same detector, step, hedges,
    quiet turns, curveballs), other lines appended as they were spoken."""
    ses = CallSession(scenario=s, card=card, state=initial_state(s), seed=seed)
    for u in transcript:
        if u.speaker is Speaker.TRAINEE:
            ses.on_prompt(u.text, u.t_ms)
        else:   # caller lines and the fixed system lines (a dropped call) as they were spoken
            ses.transcript.append(u.model_copy())
    return ses


def upto(transcript: list[Utterance], cue_t_ms: int | None) -> list[Utterance]:
    """The transcript through the cue turn and the caller's reply to it."""
    if cue_t_ms is None:
        return []
    out, cued = [], False
    for u in transcript:
        if u.speaker is Speaker.TRAINEE and cued:
            break
        cued = cued or (u.speaker is Speaker.TRAINEE and u.t_ms == cue_t_ms)
        out.append(u)
    return out


def _after_cue(ms: int) -> str:
    s = ms // 1000
    return "under a second after the cue" if s == 0 else f"{s} second{'' if s == 1 else 's'} after the cue"


def drill_feedback(s: Scenario, m: Moment, drill_events: list[ProtocolEvent],
                   card: dict[str, ProtocolLine]) -> list[FeedbackItem | str]:
    """One cited item: the step done in the drill (with seconds from the cue, before and after) or missed again."""
    start = m.cue_t_ms or 0
    hit = _first([e for e in drill_events if e.t_ms > (-1 if m.cue_t_ms is None else m.cue_t_ms)], achieves(m.target))
    first = ("missed it" if m.before_ms is None
             else f"{fmt_mmss(m.before_ms)}, {_after_cue(m.before_ms - start)}")
    if hit is None:
        msg = f"In the drill it still wasn't heard (first try: {first}). " + MISSED_SAY.get(m.target, "")
        return [_item(card, m.target.value, "missed", msg.strip())]
    msg = (f"In the drill: {fmt_mmss(hit.t_ms)}, {_after_cue(hit.t_ms - start)}. "
           f"First try: {first}.")
    return [_item(card, m.target.value, "met", msg, hit)]
