"""Citation retrieval for UPLOADED protocol cards, whose lines have no `event` column we trust.
DECISIONS D5: BM25 won the spike (scripts/bench/spike_citation.py), but no method can tell a weak true
match from a missing line, so BM25 only SUGGESTS a line per event. The trainer confirms the mapping
once; the debrief cites confirmed lines only, or says NO_MATCHING_LINE. Pure."""
from __future__ import annotations

import math
import re
import statistics
from collections import Counter

from under150.domain.models import EventType, ProtocolLine

NO_MATCHING_LINE = "no matching line on your card"
STOP = set("a an the of to and or is are be in on at for with any your their them they it this that as do does not no if"
           .split())
# One plain-words query per debrief topic (evals/citation_queries.jsonl). Keys are card `event` values.
TOPIC_QUERIES: dict[str, str] = {
    "asked_address": "get the address of the emergency including the apartment or unit",
    "asked_callback": "confirm a callback phone number in case the call drops",
    "asked_conscious": "ask whether the patient is conscious awake and answering",
    "asked_breathing_normally": "ask whether the patient is breathing normally",
    "recognized_arrest": "gasping or snoring is not normal breathing, say it is cardiac arrest and start CPR now",
    "instructed_floor": "patient left on the bed, move them flat on their back on the floor",
    "instructed_hands": "hand position heel of the hand on the center of the chest",
    "instructed_push": "push hard and fast and let the chest come back up",
    "instructed_count": "count compressions out loud to keep the rhythm",
    "instructed_continue": "do not stop compressions until help takes over",
    "clock": "targets recognize within 90 seconds first compression within 150 seconds",
}
CONFIRMABLE = frozenset({e.value for e in EventType} | {"clock"})


def tok(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP]


def bm25(query: str, card: list[ProtocolLine], k1: float = 1.5, b: float = 0.75) -> list[tuple[ProtocolLine, float]]:
    """BM25 over each line's step + text, as in the spike (k1=1.5, b=0.75)."""
    docs = [tok(f"{ln.step} {ln.text}") for ln in card]
    n = len(docs)
    df = Counter(w for d in docs for w in set(d))
    idf = {w: math.log((n + 1) / (c + 0.5)) for w, c in df.items()}
    avg = statistics.mean(len(d) for d in docs) or 1.0
    out = []
    for ln, d in zip(card, docs):
        c = Counter(d)
        s = sum(idf[w] * c[w] * (k1 + 1) / (c[w] + k1 * (1 - b + b * len(d) / avg)) for w in tok(query) if w in c)
        out.append((ln, s))
    return out


def best_line(query: str, card: list[ProtocolLine]) -> tuple[ProtocolLine, float]:
    """Top protocol line for a feedback topic, with its score. A suggestion only: the debrief never
    cites it until the trainer confirms it (D5)."""
    if not card:
        raise ValueError("empty card")
    return max(bm25(query, card), key=lambda x: x[1])


def suggest_mapping(card: list[ProtocolLine]) -> list[dict]:
    """One suggestion per topic: {event, line_id, score}. Score 0 means no word overlap: no suggestion."""
    out = []
    for event, q in TOPIC_QUERIES.items():
        ln, score = best_line(q, card)
        out.append({"event": event, "line_id": ln.line_id if score > 0 else None, "score": round(score, 3)})
    return out


def apply_mapping(card: list[ProtocolLine], mapping: dict[str, str]) -> dict[str, ProtocolLine]:
    """The trainer's confirmed mapping {line_id: event}. Only confirmed lines are returned, so only they
    can ever be cited. Unknown line ids or events are refused."""
    by_id = {ln.line_id: ln for ln in card}
    out: dict[str, ProtocolLine] = {}
    for line_id, event in mapping.items():
        if line_id not in by_id:
            raise ValueError(f"no line {line_id} on this card")
        if event not in CONFIRMABLE:
            raise ValueError(f"unknown event {event}")
        out[line_id] = by_id[line_id].model_copy(update={"event": event})
    return out
