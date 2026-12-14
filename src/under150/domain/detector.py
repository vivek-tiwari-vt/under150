"""Event detector: rules first (DECISIONS D2). Pure.

Port of `detect_hybrid` from scripts/bench/spike_detector.py: a speech-to-text spelling fix
(rapidfuzz ratio >= 85 against a short vocabulary), then clause-aware regex rules. A clause is a
question when it ends in "?" or starts with an auxiliary verb; questions cannot recognize or instruct,
and a negator within 3 words before an instruction cancels it.
An LLM fallback (adapters/llm) may later flag unmatched utterances; it never grants scored credit.
"""
from __future__ import annotations

import re

from rapidfuzz import fuzz, process

from under150.domain.models import Detector, EventType as E, ProtocolEvent

NEGATORS = re.compile(r"\b(don'?t|do not|never|not yet|no need to|wait)\b")
QUESTION_START = re.compile(r"^(is|was|does|did|has|have|are|were)\b")
VOCAB = ["address", "conscious", "normally", "normal", "floor", "breathing", "apartment", "emergency",
         "center", "chest", "awake", "compressions", "cardiac", "arrest"]

R = {
    "addr": re.compile(r"\baddress\b|\bwhere is (your|the) emergency\b|\blocation of (your|the) emergency\b|\bwhere are you\b"),
    "apt": re.compile(r"\bapartment\b|\bunit\b|\bhouse or\b"),
    "cb": re.compile(r"\bcalling from\b|\bcall ?back\b"),
    "consc": re.compile(r"\b(awake|conscious|responsive|answering you)\b"),
    "breath_norm_q": re.compile(r"\bbreath\w*\b.*\bnormal\w*\b|\bnormal\w*\b.*\bbreath\w*\b|\bhow is (he|she|they) breathing\b"
                                r"|\b(snoring|gasping)\b|\bdescribe the breathing\b|^is it normal\b"),
    "breath_q": re.compile(r"\bbreath(ing|e)\b"),
    "recog": re.compile(r"\bnot (breathing normally|normal breathing)\b|\b(isn't|aren't|is not|are not|that's not|thats not|not) normal breathing\b"
                        r"|\bcardiac arrest\b|\bheart (has )?stopped\b|\btreat it as not breathing\b"
                        r"|\b(start|starting|begin|do|doing) (cpr|chest compressions|compressions)\b|\b(how to do|through|start) cpr\b"),
    "floor": re.compile(r"\b(get|pull|put|move|lay|lower|drag|slide)\b.{0,30}\bfloor\b|\b(be|onto|to) (on )?the floor\b"),
    "hands": re.compile(r"\b(center|centre|middle) of (the|his|her|their) chest\b"),
    "push": re.compile(r"\b(push|press|pump)\b(\s+\w+){0,2}?\s+(hard|fast|down)\b|\bpush hard\b"),
    "count": re.compile(r"\bcount\b|\bone two three\b"),
    "cont": re.compile(r"\bdon'?t stop\b|\bkeep going\b|\buntil (the )?(paramedics|help|ems|they) (take over|arrive|get there)\b"),
}
COUNT_SEQ = re.compile(r"\bone\W+two\W+three\b")  # "one, two, three" across commas


def _stt_fix(text: str, cutoff: int = 85) -> str:
    def fix(m: re.Match) -> str:
        w = m.group(0)
        lw = w.lower()
        if len(lw) < 4 or lw in VOCAB:
            return w
        best = process.extractOne(lw, VOCAB, scorer=fuzz.ratio, score_cutoff=cutoff)
        return best[0] if best else w
    return re.sub(r"[A-Za-z']+", fix, text)


def _clauses(text: str) -> list[tuple[str, bool]]:
    """Split into clauses; mark each as a question. Commas split clauses (negation scope)."""
    out: list[tuple[str, bool]] = []
    for sent in re.findall(r"[^.?!]+[.?!]?", text):
        q = sent.strip().endswith("?")
        for part in re.split(r"[,;]", sent):
            p = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9' ]", " ", part.lower())).strip()
            if p:
                out.append((p, q))
    return out


def _negated_before(clause: str, start: int) -> bool:
    return bool(NEGATORS.search(" ".join(clause[:start].split()[-3:])))


def _match(text: str) -> dict[E, str]:
    """Event -> id of the first rule that matched it."""
    found: dict[E, str] = {}
    for c, ends_q in _clauses(text):
        starts_q = bool(QUESTION_START.match(c))
        is_q = ends_q or starts_q  # STT often drops "?", so an auxiliary-verb start is a question too
        hit = lambda k: R[k].search(c)  # noqa: E731
        if hit("addr"):
            found.setdefault(E.ASKED_ADDRESS, "addr")
        if hit("apt"):
            found.setdefault(E.ASKED_APARTMENT, "apt")
        if hit("cb"):
            found.setdefault(E.ASKED_CALLBACK, "cb")
        if is_q and hit("consc"):
            found.setdefault(E.ASKED_CONSCIOUS, "consc")
        if (is_q or c.startswith("describe")) and hit("breath_norm_q"):
            found.setdefault(E.ASKED_BREATHING_NORMALLY, "breath_norm_q")
        elif is_q and hit("breath_q"):
            found.setdefault(E.ASKED_BREATHING, "breath_q")
        if hit("recog") and not is_q:
            found.setdefault(E.RECOGNIZED_ARREST, "recog")
        m = hit("floor")
        if m and not starts_q and "until" not in c[: m.start()] and not _negated_before(c, m.start()):
            found.setdefault(E.INSTRUCTED_FLOOR, "floor")
        for key, ev in (("hands", E.INSTRUCTED_HANDS), ("push", E.INSTRUCTED_PUSH)):
            m = hit(key)
            if m and not starts_q and not _negated_before(c, m.start()):
                found.setdefault(ev, key)
        if hit("count") and not starts_q:
            found.setdefault(E.INSTRUCTED_COUNT, "count")
        if hit("cont"):
            found.setdefault(E.INSTRUCTED_CONTINUE, "cont")
    if COUNT_SEQ.search(text.lower()):
        found.setdefault(E.INSTRUCTED_COUNT, "count_seq")
    if E.ASKED_BREATHING_NORMALLY in found:
        found.pop(E.ASKED_BREATHING, None)
    return found


def detect(text: str, t_ms: int) -> list[ProtocolEvent]:
    """All protocol events in one trainee utterance, each with detector=RULE and the rule_id.
    The evidence is the trainee's original words, not the spelling-fixed text."""
    if not text.strip():
        return []
    return [ProtocolEvent(type=ev, t_ms=t_ms, utterance=text, detector=Detector.RULE, rule_id=rid)
            for ev, rid in sorted(_match(_stt_fix(text)).items())]
