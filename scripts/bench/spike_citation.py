"""Spike: which protocol line should a debrief item quote, when a center uploads its own card?

On the default card every line carries an `event` column, so citations are a direct lookup.
An uploaded card has only free text, worded the center's way. This spike scores three
retrieval methods on 12 debrief topics against two cards (24 lookups):

  default  data/protocol_card.csv (our wording)
  alt      evals/alt_card_example.csv (a fictional center card, different wording, NO callback line)

Methods: rapidfuzz token_set_ratio, TF-IDF cosine (stdlib), BM25 (stdlib, k1=1.5, b=0.75).
A correct answer is the gold line; for the topic the alt card lacks (callback), the correct answer
is to ABSTAIN (score under the method's cutoff), so the debrief never cites a wrong line.
Cutoffs are picked per method as the highest score among wrong top-1 answers on the default card.

Produced docs/DECISIONS.md D5.   uv run python scripts/bench/spike_citation.py
"""

from __future__ import annotations

import csv
import json
import math
import re
import statistics
import time
from collections import Counter
from pathlib import Path

from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parents[2]
STOP = set(
    "a an the of to and or is are be in on at for with any your their them they it this that as do does not no if".split()
)


def tok(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP]


def load(path: Path) -> list[tuple[str, str]]:
    with path.open() as f:
        return [(r["line_id"], f"{r['step']} {r['text']}") for r in csv.DictReader(f)]


def m_fuzz(q: str, lines: list[tuple[str, str]]) -> list[tuple[str, float]]:
    return [(i, fuzz.token_set_ratio(" ".join(tok(q)), " ".join(tok(t)))) for i, t in lines]


def _idf(docs: list[list[str]]) -> dict[str, float]:
    n = len(docs)
    df = Counter(w for d in docs for w in set(d))
    return {w: math.log((n + 1) / (c + 0.5)) for w, c in df.items()}


def m_tfidf(q: str, lines: list[tuple[str, str]]) -> list[tuple[str, float]]:
    docs = [tok(t) for _, t in lines]
    idf = _idf(docs)

    def vec(ws):
        c = Counter(ws)
        return {w: c[w] * idf.get(w, 0.0) for w in c}

    qv = vec(tok(q))
    out = []
    for (i, _), d in zip(lines, docs):
        dv = vec(d)
        dot = sum(qv[w] * dv.get(w, 0.0) for w in qv)
        nq = math.sqrt(sum(v * v for v in qv.values())) or 1.0
        nd = math.sqrt(sum(v * v for v in dv.values())) or 1.0
        out.append((i, 100 * dot / (nq * nd)))
    return out


def m_bm25(q: str, lines: list[tuple[str, str]], k1: float = 1.5, b: float = 0.75) -> list[tuple[str, float]]:
    docs = [tok(t) for _, t in lines]
    idf = _idf(docs)
    avg = statistics.mean(len(d) for d in docs)
    out = []
    for (i, _), d in zip(lines, docs):
        c = Counter(d)
        s = sum(idf.get(w, 0.0) * c[w] * (k1 + 1) / (c[w] + k1 * (1 - b + b * len(d) / avg)) for w in tok(q) if w in c)
        out.append((i, s))
    return out


METHODS = {"token_set_ratio": m_fuzz, "tfidf_cosine": m_tfidf, "bm25": m_bm25}


def top(scores):
    return max(scores, key=lambda x: x[1])


def main() -> None:
    cards = {"default": load(ROOT / "data" / "protocol_card.csv"), "alt": load(ROOT / "evals" / "alt_card_example.csv")}
    queries = [
        json.loads(line)
        for line in (ROOT / "evals" / "citation_queries.jsonl").read_text().splitlines()
        if line.strip()
    ]
    print(f"{'method':16} {'default top1':>12} {'alt top1':>9} {'alt abstain ok':>14} {'cutoff':>7} {'med_us':>7}")
    for name, fn in METHODS.items():
        # cutoff: highest top-1 score that was WRONG on the default card (0 if none was wrong)
        wrong = [
            top(fn(q["query"], cards["default"]))[1]
            for q in queries
            if top(fn(q["query"], cards["default"]))[0] != q["default"]
        ]
        cutoff = max(wrong) if wrong else 0.0
        res = {}
        times = []
        for cname, lines in cards.items():
            ok = 0
            abstain_ok = None
            for q in queries:
                t0 = time.perf_counter()
                best_id, score = top(fn(q["query"], lines))
                times.append((time.perf_counter() - t0) * 1e6)
                gold = q[cname]
                if gold is None:
                    abstain_ok = score <= cutoff
                    continue
                ok += best_id == gold and score > cutoff
            n = sum(1 for q in queries if q[cname] is not None)
            res[cname] = (ok, n, abstain_ok)
        d, a = res["default"], res["alt"]
        correct_alt = [
            top(fn(q["query"], cards["alt"]))[1]
            for q in queries
            if q["alt"] and top(fn(q["query"], cards["alt"]))[0] == q["alt"]
        ]
        absent = [top(fn(q["query"], cards["alt"]))[1] for q in queries if q["alt"] is None]
        res["sep"] = (min(correct_alt), max(absent))
        print(
            f"{name:16} {d[0]:>5}/{d[1]:<6} {a[0]:>4}/{a[1]:<4} {str(a[2]):>14} {cutoff:>7.1f} {statistics.median(times):>7.1f}"
            f"   alt: lowest correct score {res['sep'][0]:.1f} vs absent-topic score {res['sep'][1]:.1f}"
        )
        for cname, lines in cards.items():
            for q in queries:
                best_id, score = top(fn(q["query"], lines))
                if q[cname] is not None and best_id != q[cname]:
                    print(f"    miss {cname}:{q['topic']} -> {best_id} (gold {q[cname]}, score {score:.1f})")
                if q[cname] is None:
                    print(f"    absent {cname}:{q['topic']} -> best {best_id} score {score:.1f} (cutoff {cutoff:.1f})")


if __name__ == "__main__":
    main()
