"""Release gate for the event detector and the AHA clock. Exits 1 below the bar.

    uv run python scripts/run_evals.py --engine spike   # bench detector (hybrid): cardiac calls without caller lines only
    uv run python scripts/run_evals.py --engine src     # the real src/under150/domain/detector.py
    uv run python scripts/run_evals.py --engine src --cases evals/harness_calls.jsonl   # Phase 4 real calls

Bar (docs/EVALS.md):
  false_credits == 0          the scorecard never credits a step the trainee did not take
  pack_false_credits == 0     a line on the call's own card outside the scored core (pack steps, callback, count,
                              continue) is never ticked for a step not taken
                              (pack events off that card print as pack_extra_off_card, not gated)
  recall >= 0.95              events the trainee did take are found
  interval_mismatches == 0    a recognition / first-compression time is never invented or lost
  max_timer_error_s <= 2.0    the two AHA times land within 2 s of the labelled truth
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "bench")]

BAR = {"false_credits": 0, "pack_false_credits": 0, "recall": 0.95, "interval_mismatches": 0, "max_timer_error_s": 2.0}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=["spike", "src"], default="src")
    ap.add_argument("--cases", default=str(ROOT / "evals" / "seed_cases.jsonl"))
    a = ap.parse_args()

    import spike_detector

    if a.engine == "src":
        from under150.domain.detector import detect

        spike_detector.STRATEGIES["src"] = lambda text, caller="", ct=None: {
            e.type for e in detect(text, 0, caller, ct)
        }
        name = "src"
    else:
        name = "hybrid"
    cases = spike_detector.load_cases(Path(a.cases))
    skipped = echo_skipped = complaint_labels = 0
    if a.engine == "spike":  # the bench strategies predate the packs and the echo rule: cardiac card, no caller line
        from under150.domain.models import CallType
        from under150.domain.scenario import load_scenario

        kept = [c for c in cases if load_scenario(c["scenario"]).call_type is CallType.CARDIAC_ARREST]
        skipped, cases = len(cases) - len(kept), kept
        kept = [c for c in cases if not any("caller" in t for t in c["turns"])]
        echo_skipped, cases = len(cases) - len(kept), kept
        # nor the D33-D37 phrasing sets (STT spellings, terse and run-on turns): written for the src rules, the frozen
        # bench strategies were never meant to read it
        kept = [c for c in cases if not c["id"].startswith(("trainB-", "trainC-", "trainD-", "trainE-", "trainF-"))]
        train_skipped, cases = len(cases) - len(kept), kept
        # nor the opening complaint (asked_what_happened, Dec 15): off every card and never scored
        cases = [{**c, "turns": [dict(t) for t in c["turns"]]} for c in cases]
        for t in (t for c in cases for t in c["turns"]):
            complaint_labels += "asked_what_happened" in t["events"]
            t["events"] = [e for e in t["events"] if e != "asked_what_happened"]
    res = spike_detector.evaluate(name, cases)
    res.pop("false_credit_examples", None)
    res["engine"] = a.engine
    res["calls"], res["pack_calls_skipped"], res["caller_line_calls_skipped"] = len(cases), skipped, echo_skipped
    if a.engine == "spike":
        res["complaint_labels_skipped"] = complaint_labels
        res["d33_training_calls_skipped"] = train_skipped
    print(json.dumps(res, indent=2))
    ok = (
        res["false_credits"] == BAR["false_credits"]
        and res["pack_false_credits"] == BAR["pack_false_credits"]
        and res["recall"] >= BAR["recall"]
        and res["interval_mismatches"] == BAR["interval_mismatches"]
        and res["max_timer_error_s"] <= BAR["max_timer_error_s"]
    )
    print(
        "PASS"
        if ok
        else "FAIL: release blocked (false_credits 0, pack_false_credits 0, recall >= 0.95, interval_mismatches 0, timer error <= 2 s)"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
