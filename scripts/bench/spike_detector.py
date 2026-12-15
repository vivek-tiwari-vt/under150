"""Spike: how should Under150 turn a trainee's sentence into protocol events?

Four strategies are scored on evals/seed_cases.jsonl (15 labelled calls, 133 trainee turns):

  keyword  substring keywords per event (the obvious first try)
  fuzzy    rapidfuzz partial_ratio >= 85 against canonical phrases per event
  regex    clause-aware regex: questions cannot recognize, negators within 3 words cancel an instruction
  hybrid   regex after a speech-to-text spelling fix (rapidfuzz ratio >= 85 against a 14-word vocabulary)

Metrics (per turn, per event type):
  recall, precision, false credits (an event the trainee did NOT do that changes a score),
  timer error (|detected - true| for the two AHA intervals, seconds), median microseconds per turn.

Produced docs/DECISIONS.md D2.   uv run python scripts/bench/spike_detector.py
"""

from __future__ import annotations

import json
import re
import statistics
import sys
import time
from pathlib import Path

from rapidfuzz import fuzz, process

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from under150.domain.clock import compute_intervals  # noqa: E402
from under150.domain.models import PACK_EVENTS, SCORED_EVENTS, Detector, EventType, ProtocolEvent  # noqa: E402
from under150.domain.protocol import card_path, load_card  # noqa: E402
from under150.domain.scenario import load_scenario  # noqa: E402

CASES = ROOT / "evals" / "seed_cases.jsonl"
E = EventType

# ---------------------------------------------------------------- keyword
KEYWORDS: dict[EventType, list[str]] = {
    E.ASKED_ADDRESS: ["address"],
    E.ASKED_APARTMENT: ["apartment", "unit"],
    E.ASKED_CALLBACK: ["calling from", "callback"],
    E.ASKED_CONSCIOUS: ["awake", "conscious"],
    E.ASKED_BREATHING_NORMALLY: ["breathing normally", "normal breathing", "breathing normal"],
    E.ASKED_BREATHING: ["breathing"],
    E.RECOGNIZED_ARREST: ["cardiac arrest", "cpr", "not breathing normally"],
    E.INSTRUCTED_FLOOR: ["floor"],
    E.INSTRUCTED_HANDS: ["center of", "middle of", "heel of"],
    E.INSTRUCTED_PUSH: ["push", "press"],
    E.INSTRUCTED_COUNT: ["count"],
    E.INSTRUCTED_CONTINUE: ["don't stop", "keep going"],
}


def detect_keyword(text: str) -> set[EventType]:
    low = text.lower()
    found = {ev for ev, kws in KEYWORDS.items() if any(k in low for k in kws)}
    if E.ASKED_BREATHING_NORMALLY in found:
        found.discard(E.ASKED_BREATHING)
    return found


# ---------------------------------------------------------------- fuzzy
CANON: dict[EventType, list[str]] = {
    E.ASKED_ADDRESS: ["what is the address of your emergency", "i need the address", "where is your emergency"],
    E.ASKED_APARTMENT: ["what apartment number", "house or apartment", "what unit"],
    E.ASKED_CALLBACK: ["number you are calling from", "callback number"],
    E.ASKED_CONSCIOUS: ["is he awake", "is he conscious", "is she awake"],
    E.ASKED_BREATHING_NORMALLY: ["is he breathing normally", "is it normal breathing"],
    E.ASKED_BREATHING: ["is he breathing", "is she breathing"],
    E.RECOGNIZED_ARREST: ["that is not normal breathing", "this is cardiac arrest", "start cpr"],
    E.INSTRUCTED_FLOOR: ["get him on the floor", "pull him to the floor"],
    E.INSTRUCTED_HANDS: ["heel of your hand in the center of the chest", "center of the chest"],
    E.INSTRUCTED_PUSH: ["push hard and fast", "press down hard and fast"],
    E.INSTRUCTED_COUNT: ["count out loud"],
    E.INSTRUCTED_CONTINUE: ["don't stop", "keep going"],
}


def detect_fuzzy(text: str, cutoff: int = 85) -> set[EventType]:
    low = text.lower()
    found = {ev for ev, phrases in CANON.items() if max(fuzz.partial_ratio(p, low) for p in phrases) >= cutoff}
    if E.ASKED_BREATHING_NORMALLY in found:
        found.discard(E.ASKED_BREATHING)
    return found


# ---------------------------------------------------------------- regex (clause-aware)
NEGATORS = re.compile(r"\b(don'?t|do not|never|not yet|no need to|wait)\b")
QUESTION_START = re.compile(r"^(is|was|does|did|has|have|are|were)\b")


def clauses(text: str) -> list[tuple[str, bool]]:
    """Split into clauses; mark each as a question. Commas split clauses (negation scope)."""
    out: list[tuple[str, bool]] = []
    for sent in re.findall(r"[^.?!]+[.?!]?", text):
        q = sent.strip().endswith("?")
        for part in re.split(r"[,;]", sent):
            p = re.sub(r"[^a-z0-9' ]", " ", part.lower()).strip()
            p = re.sub(r"\s+", " ", p)
            if p:
                out.append((p, q))
    return out


def negated_before(clause: str, start: int) -> bool:
    words_before = clause[:start].split()[-3:]
    return bool(NEGATORS.search(" ".join(words_before)))


R = {
    "addr": re.compile(
        r"\baddress\b|\bwhere is (your|the) emergency\b|\blocation of (your|the) emergency\b|\bwhere are you\b"
    ),
    "apt": re.compile(r"\bapartment\b|\bunit\b|\bhouse or\b"),
    "cb": re.compile(r"\bcalling from\b|\bcall ?back\b"),
    "consc": re.compile(r"\b(awake|conscious|responsive|answering you)\b"),
    "breath_norm_q": re.compile(
        r"\bbreath\w*\b.*\bnormal\w*\b|\bnormal\w*\b.*\bbreath\w*\b|\bhow is (he|she|they) breathing\b|\b(snoring|gasping)\b|\bdescribe the breathing\b|^is it normal\b"
    ),
    "breath_q": re.compile(r"\bbreath(ing|e)\b"),
    "recog": re.compile(
        r"\bnot (breathing normally|normal breathing)\b|\b(isn't|aren't|is not|are not|that's not|thats not|not) normal breathing\b"
        r"|\bcardiac arrest\b|\bheart (has )?stopped\b|\btreat it as not breathing\b"
        r"|\b(start|starting|begin|do|doing) (cpr|chest compressions|compressions)\b|\b(how to do|through|start) cpr\b"
    ),
    "floor": re.compile(
        r"\b(get|pull|put|move|lay|lower|drag|slide)\b.{0,30}\bfloor\b|\b(be|onto|to) (on )?the floor\b"
    ),
    "hands": re.compile(r"\b(center|centre|middle) of (the|his|her|their) chest\b"),
    "push": re.compile(r"\b(push|press|pump)\b(\s+\w+){0,2}?\s+(hard|fast|down)\b|\bpush hard\b"),
    "count": re.compile(r"\bcount\b|\bone two three\b"),
    "cont": re.compile(
        r"\bdon'?t stop\b|\bkeep going\b|\buntil (the )?(paramedics|help|ems|they) (take over|arrive|get there)\b"
    ),
}


def detect_regex(text: str) -> set[EventType]:
    found: set[EventType] = set()
    for c, ends_q in clauses(text):
        starts_q = bool(QUESTION_START.match(c))
        # v2 (Dec 13, after the first run): speech-to-text often drops "?", so a clause that starts
        # with an auxiliary verb is a question too. First-run numbers are kept in DECISIONS D2.
        is_q = ends_q or starts_q
        if R["addr"].search(c):
            found.add(E.ASKED_ADDRESS)
        if R["apt"].search(c):
            found.add(E.ASKED_APARTMENT)
        if R["cb"].search(c):
            found.add(E.ASKED_CALLBACK)
        if is_q and R["consc"].search(c):
            found.add(E.ASKED_CONSCIOUS)
        if (is_q or c.startswith("describe")) and R["breath_norm_q"].search(c):
            found.add(E.ASKED_BREATHING_NORMALLY)
        elif is_q and R["breath_q"].search(c):
            found.add(E.ASKED_BREATHING)
        m = R["recog"].search(c)
        if m and not is_q:
            found.add(E.RECOGNIZED_ARREST)
        m = R["floor"].search(c)
        if m and not starts_q and "until" not in c[: m.start()] and not negated_before(c, m.start()):
            found.add(E.INSTRUCTED_FLOOR)
        m = R["hands"].search(c)
        if m and not starts_q and not negated_before(c, m.start()):
            found.add(E.INSTRUCTED_HANDS)
        m = R["push"].search(c)
        if m and not starts_q and not negated_before(c, m.start()):
            found.add(E.INSTRUCTED_PUSH)
        if R["count"].search(c) and not starts_q:
            found.add(E.INSTRUCTED_COUNT)
        if R["cont"].search(c):
            found.add(E.INSTRUCTED_CONTINUE)
    if re.search(r"\bone\W+two\W+three\b", text.lower()):
        found.add(E.INSTRUCTED_COUNT)
    if E.ASKED_BREATHING_NORMALLY in found:
        found.discard(E.ASKED_BREATHING)
    return found


# ---------------------------------------------------------------- hybrid
VOCAB = [
    "address",
    "conscious",
    "normally",
    "normal",
    "floor",
    "breathing",
    "apartment",
    "emergency",
    "center",
    "chest",
    "awake",
    "compressions",
    "cardiac",
    "arrest",
]


def stt_fix(text: str, cutoff: int = 85) -> str:
    def fix(m: re.Match) -> str:
        w = m.group(0)
        lw = w.lower()
        if len(lw) < 4 or lw in VOCAB:
            return w
        best = process.extractOne(lw, VOCAB, scorer=fuzz.ratio, score_cutoff=cutoff)
        return best[0] if best else w

    return re.sub(r"[A-Za-z']+", fix, text)


def detect_hybrid(text: str) -> set[EventType]:
    return detect_regex(stt_fix(text))


STRATEGIES = {"keyword": detect_keyword, "fuzzy": detect_fuzzy, "regex": detect_regex, "hybrid": detect_hybrid}


def load_cases(path: Path = CASES) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def events_from(turns: list[dict], run) -> list[ProtocolEvent]:
    out = []
    for t in turns:
        for ev in sorted(run(t)):
            out.append(
                ProtocolEvent(
                    type=ev, t_ms=t["t_s"] * 1000, utterance=t["text"], detector=Detector.RULE, rule_id="spike"
                )
            )
    return out


def truth_events(turns: list[dict]) -> list[ProtocolEvent]:
    return [
        ProtocolEvent(type=EventType(e), t_ms=t["t_s"] * 1000, utterance=t["text"], detector=Detector.MANUAL)
        for t in turns
        for e in t["events"]
    ]


def evaluate(name: str, cases: list[dict] | None = None) -> dict:
    detect = STRATEGIES[name]
    # only the src detector takes the caller's previous line (a turn's optional "caller" field)
    # and the call type ("where is he right now?" is a position question on a cardiac call)
    run = (
        (lambda t, ct: detect(t["text"], t.get("caller", ""), ct))
        if name == "src"
        else (lambda t, ct: detect(t["text"]))
    )
    cases = cases or load_cases()
    tp = fp = fn = false_credits = pack_false_credits = off_card = 0
    timer_errors: list[float] = []
    interval_misses = 0
    timings: list[float] = []
    fp_examples: list[str] = []
    for c in cases:
        sc = load_scenario(c["scenario"])
        req = sc.compressions_require
        on_card = {ln.event for ln in load_card(card_path(sc.call_type.value)).values()}
        for t in c["turns"]:
            t0 = time.perf_counter()
            got = run(t, sc.call_type.value)
            timings.append((time.perf_counter() - t0) * 1e6)
            want = {EventType(e) for e in t["events"]}
            tp += len(got & want)
            fn += len(want - got)
            fp += len(got - want)
            fc = {e for e in got - want if e in SCORED_EVENTS}
            false_credits += len(fc)
            # a line on THIS call's card ticked that was not said (pack steps and the shared unscored lines:
            # callback, count, continue); an off-card event ticks nothing
            pfc = {e for e in got - want if e not in SCORED_EVENTS and e.value in on_card}
            pack_false_credits += len(pfc)
            off_card += len({e for e in got - want if e in PACK_EVENTS} - pfc)
            fc |= pfc
            if fc and len(fp_examples) < 6:
                fp_examples.append(f"{c['id']}@{t['t_s']}s {sorted(fc)}: {t['text'][:60]}")
        truth = compute_intervals(truth_events(c["turns"]), req)
        got_iv = compute_intervals(events_from(c["turns"], lambda t: run(t, sc.call_type.value)), req)
        for a, b in (
            (truth.recognition_ms, got_iv.recognition_ms),
            (truth.first_compression_ms, got_iv.first_compression_ms),
        ):
            if a is None and b is None:
                continue
            if a is None or b is None:
                interval_misses += 1
                continue
            timer_errors.append(abs(a - b) / 1000)
    return {
        "strategy": name,
        "turns": sum(len(c["turns"]) for c in cases),
        "recall": round(tp / (tp + fn), 3) if tp + fn else 1.0,
        "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
        "false_credits": false_credits,
        "pack_false_credits": pack_false_credits,
        "pack_extra_off_card": off_card,
        "interval_mismatches": interval_misses,
        "max_timer_error_s": max(timer_errors) if timer_errors else 0.0,
        "median_us_per_turn": round(statistics.median(timings), 1),
        "p95_us_per_turn": round(sorted(timings)[int(len(timings) * 0.95) - 1], 1),
        "false_credit_examples": fp_examples,
    }


if __name__ == "__main__":
    for _ in range(3):  # warm up regex caches and rapidfuzz
        [STRATEGIES[n]("warm up the address") for n in STRATEGIES]
    rows = [evaluate(n) for n in STRATEGIES]
    print(
        f"{'strategy':8} {'recall':>6} {'prec':>6} {'false_cr':>8} {'iv_miss':>7} {'max_err_s':>9} {'med_us':>7} {'p95_us':>7}"
    )
    for r in rows:
        print(
            f"{r['strategy']:8} {r['recall']:>6} {r['precision']:>6} {r['false_credits']:>8} {r['interval_mismatches']:>7} "
            f"{r['max_timer_error_s']:>9} {r['median_us_per_turn']:>7} {r['p95_us_per_turn']:>7}"
        )
    for r in rows:
        for ex in r["false_credit_examples"]:
            print(f"  [{r['strategy']}] false credit {ex}")
