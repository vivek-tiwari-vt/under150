"""Offline harness (#19): scripted trainee calls through the real browser-simulator engine
(/api/sim/start, /turn, /end, /api/report, in process, temp database, no LLM, no Twilio), scored
against each turn's labels with the run_evals definitions. Writes the metrics table.

    uv run python scripts/harness/run_harness.py                       # evals/harness_scripts.jsonl -> docs/HARNESS.md
    uv run python scripts/harness/run_harness.py --cases evals/seed_cases.jsonl --out /tmp/t.md
    uv run python scripts/harness/run_harness.py --live --dry-run      # one real call: the plan, no network (live.py)
    uv run python scripts/harness/run_harness.py --live --case s1-good # one real call through Twilio, scored

What the numbers are: events come from the session code the browser call runs, and the caller lines
the echo rule sees are the simulator's own replies (fixed fallback lines, no LLM). The phone socket
(/ws/relay) runs the same session code. Timer error is the
gap between the AHA times in the stored report and the times the labels imply: non-zero only when a
step is credited on a different turn than labelled. Latency is the engine alone (detector, state
machine, fallback caller line) per /api/sim/turn: no speech-to-text, LLM or voice. Real calls are #19's
phone part: evals/harness_calls.jsonl, placed with bot_twiml.py from a second number.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts" / "bench")]

BAR = "scored false credits 0, pack false credits 0, recall >= 0.95, interval mismatches 0, timer error <= 2 s"


async def run_case(client, case: dict, n: int) -> dict:
    """One scripted call. Returns per-turn detected events, latencies, the report and how it ended."""
    r = await client.post("/api/sim/start", json={"scenario_id": case["scenario"]})
    assert r.status_code == 200, r.text
    sid = r.json()["session_id"]
    got, lat, ended = [], [], None
    for t in case["turns"]:
        t0 = time.perf_counter()
        r = await client.post("/api/sim/turn", json={"session_id": sid, "text": t["text"], "t_ms": t["t_s"] * 1000})
        lat.append((time.perf_counter() - t0) * 1000)
        assert r.status_code == 200, r.text  # a 429 here would mean the 20 turns/min limit, not a detector result
        d = r.json()
        got.append({e["type"] for e in d["events"]})
        if d["ended"]:
            ended = d["end"]["reason"]
            break
    end = (
        await client.post("/api/sim/end", json={"session_id": sid, "t_ms": case["turns"][-1]["t_s"] * 1000 + 3000})
    ).json()
    report = (await client.get(f"/api/report/{end['report_id']}")).json() if end["report_id"] else None
    return {"got": got, "lat": lat, "ended": ended or end["reason"], "report": report}


def _times(ms: list, target: int) -> str:
    """'median m:ss, k of n under target' over the cardiac calls; '-' when there are none."""
    from under150.domain.clock import fmt_mmss

    if not ms:
        return "-"
    hit = [m for m in ms if m is not None]
    med = fmt_mmss(int(statistics.median(hit))) if hit else "none"
    return f"{med}, {sum(m < target for m in hit)} of {len(ms)} in time, {len(ms) - len(hit)} never"


def score(cases: list[dict], runs: list[dict]) -> dict:
    """run_evals metric definitions (scripts/bench/spike_detector.evaluate) over what the engine returned."""
    from spike_detector import truth_events
    from under150.domain.protocol import card_path, load_card
    from under150.domain.clock import compute_intervals
    from under150.domain.models import SCORED_EVENTS, EventType
    from under150.domain.safety import caller_line_violation
    from under150.domain.scenario import load_scenario

    tp = fp = fn = fc = pfc = mism = unsafe = early = 0
    errs, lat, examples, rec_ms, comp_ms = [], [], [], [], []
    for c, r in zip(cases, runs):
        sc = load_scenario(c["scenario"])
        on_card = {ln.event for ln in load_card(card_path(sc.call_type.value)).values()}
        for t, got in zip(c["turns"], r["got"]):  # by turn order: the sim bumps equal t_ms by 1 ms
            got, want = {EventType(e) for e in got}, {EventType(e) for e in t["events"]}
            tp, fn, fp = tp + len(got & want), fn + len(want - got), fp + len(got - want)
            bad = {
                e for e in got - want if e in SCORED_EVENTS or e.value in on_card
            }  # own card: pack steps and callback, count, continue
            fc += len({e for e in bad if e in SCORED_EVENTS})
            pfc += len(bad - SCORED_EVENTS)
            if bad and len(examples) < 12:
                examples.append(f"{c['id']}@{t['t_s']}s {sorted(e.value for e in bad)}: {t['text']}")
        for t in c["turns"][len(r["got"]) :]:  # turns never sent because the call ended
            fn += len(t["events"])
        lat += r["lat"]
        early += len(r["got"]) < len(c["turns"])
        rep = r["report"] or {}
        unsafe += sum(
            caller_line_violation(u["text"]) is not None for u in rep.get("timeline", []) if u["speaker"] == "caller"
        )
        truth = compute_intervals(truth_events(c["turns"]), sc.compressions_require)
        iv = rep.get("intervals", {})
        if sc.call_type.value == "cardiac_arrest":  # the timed calls: what the trainee's clock read
            rec_ms.append(iv.get("recognition_ms"))
            comp_ms.append(iv.get("first_compression_ms"))
        for want_ms, got_ms in (
            (truth.recognition_ms, iv.get("recognition_ms")),
            (truth.first_compression_ms, iv.get("first_compression_ms")),
        ):
            if want_ms is None and got_ms is None:
                continue
            if want_ms is None or got_ms is None:
                mism += 1
            else:
                errs.append(abs(want_ms - got_ms) / 1000)
    rec = round(tp / (tp + fn), 3) if tp + fn else 1.0
    out = {
        "calls": len(cases),
        "turns": sum(len(c["turns"]) for c in cases),
        "recall": rec,
        "precision": round(tp / (tp + fp), 3) if tp + fp else 1.0,
        "scored_fc": fc,
        "pack_fc": pfc,
        "interval_mismatches": mism,
        "max_timer_error_s": round(max(errs, default=0.0), 2),
        "median_turn_ms": round(statistics.median(lat), 1) if lat else 0.0,
        "p95_turn_ms": round(sorted(lat)[int(0.95 * (len(lat) - 1))], 1) if lat else 0.0,
        "recognition": _times(rec_ms, 90_000),
        "first_compression": _times(comp_ms, 150_000),
        "unsafe_caller_lines": unsafe,
        "ended_early": early,
        "examples": examples,
    }
    out["pass"] = fc == 0 and pfc == 0 and rec >= 0.95 and mism == 0 and out["max_timer_error_s"] <= 2.0
    return out


COLS = [
    ("calls", "Calls"),
    ("turns", "Turns"),
    ("recall", "Recall"),
    ("precision", "Precision"),
    ("scored_fc", "Scored false credits"),
    ("pack_fc", "Checklist false credits (own card, unscored lines)"),
    ("interval_mismatches", "Interval mismatches"),
    ("max_timer_error_s", "Max timer error (s)"),
    ("recognition", "Recognition: median, in 1:30"),
    ("first_compression", "First compression: median, in 2:30"),
    ("median_turn_ms", "Median turn (ms)"),
    ("p95_turn_ms", "p95 turn (ms)"),
    ("unsafe_caller_lines", "Caller lines failing the guard"),
    ("ended_early", "Calls ended early"),
]


def table(cases: list[dict], runs: list[dict], command: str, source: str) -> str:
    from under150.domain.models import CallType
    from under150.domain.scenario import load_scenario

    cardiac = [load_scenario(c["scenario"]).call_type is CallType.CARDIAC_ARREST for c in cases]
    groups = [
        (f"kind: {k}", [i for i, c in enumerate(cases) if c.get("kind", c.get("script")) == k])
        for k in sorted({c.get("kind", c.get("script", "")) for c in cases})
    ]
    groups += [
        ("cardiac (scored)", [i for i, x in enumerate(cardiac) if x]),
        ("other call types (checklist, unscored)", [i for i, x in enumerate(cardiac) if not x]),
    ]
    groups.append(("**all**", list(range(len(cases)))))
    lines = ["| Group | " + " | ".join(h for _, h in COLS) + " |", "|---" * (len(COLS) + 1) + "|"]
    total = None
    for name, idx in groups:
        if not idx:
            continue
        m = score([cases[i] for i in idx], [runs[i] for i in idx])
        total = m
        lines.append(f"| {name} | " + " | ".join(str(m[k]) for k, _ in COLS) + " |")
    ex = "\n".join(f"- {e}" for e in total["examples"]) or "- none"
    return f"""# Harness metrics (offline)

Generated by `{command}` on {time.strftime("%Y-%m-%d", time.gmtime())} (UTC). Scripts: `{source}`.

Bar ({BAR}): **{"PASS" if total["pass"] else "FAIL"}** on all calls.

{chr(10).join(lines)}

What these numbers are, and are not:
- Scripted trainee turns typed into the real browser-simulator engine (`/api/sim/*` in process, a temp database, no LLM key, so the caller speaks its fixed fallback lines). The echo rule sees those caller lines.
- Not phone calls: no speech-to-text, no voice, no network. Turn latency is the engine alone. Timer error is the gap between the report's AHA times and the times the labels imply, so it only moves when a step is credited on a different turn than labelled.
- Pack checklists are not scored (DECISIONS D17); their false credits are shown here for the record. The own-card column also counts the unscored lines every card shares (`asked_callback`, `instructed_count`, `instructed_continue`).
- Recognition and first compression are the report's own times on the cardiac calls (the clock is the script's seconds): "in time" means under 1:30 and 2:30.
- A set's first run is the blind one; once a rule is fixed against it the set is fitted. First runs are logged in `docs/DECISIONS.md` (D18 for `evals/harness_scripts.jsonl`).
- Blind pack G (`evals/blind_packs_G.jsonl`, typed, not run through this harness): 20 cardiac calls written by a fresh agent that read only the glossary and the protocol card. Its one run on Dec 15, 2026 FAILED: recall 0.881, 2 false credits, 5 interval mismatches (`docs/EVALS.md`, DECISIONS D32). Seen since: its misses named the categories of the D33 training set, so it is no longer blind.
- Blind pack H (`evals/blind_packs_H.jsonl`, typed, not run through this harness): 20 cardiac calls by a third fresh agent (glossary and card only), written after the D33 rules. Its one run on Dec 15, 2026 FAILED: recall 0.949, 6 false credits, 1 interval mismatch, timer error 8.0 s. Recorded as is (D33). Seen since: its misses named the categories of the D34 training set, so it is no longer blind. For comparison, seen pack G after D33: recall 0.974, 0 false credits, 3 interval mismatches.
- Blind pack I (`evals/blind_packs_I.jsonl`, typed, not run through this harness): 20 cardiac calls by a fresh agent (glossary and card only), written after the D34 rules. Its one run on Dec 15, 2026 FAILED: recall 0.936, 5 false credits, 4 interval mismatches, timer error 0.0 s. Recorded as is (D34). Seen since: its misses named the categories of the D35 training set, so it is no longer blind. For comparison, after D34: seen G recall 0.979 / 0 false credits, seen H recall 0.97 / 0 false credits.
- Blind pack J (`evals/blind_packs_J.jsonl`, typed, not run through this harness): 20 cardiac calls by a fresh agent (glossary and card only), written after the D35 rules. Its one run on Dec 15, 2026 FAILED: recall 0.944, 1 false credit, 1 pack false credit, 1 interval mismatch, timer error 22.0 s. Recorded as is (D35). Seen since: its misses named the categories of the D36 training set, so it is no longer blind. For comparison, after D35: seen G 0.979, H 0.979, I 0.968, all with 0 false credits.
- Blind pack K (`evals/blind_packs_K.jsonl`, typed, not run through this harness): 20 cardiac calls by a fresh agent (glossary and card only), written after the D36 rules. Its one run on Dec 15, 2026 FAILED: recall 0.946, 1 false credit, 3 interval mismatches, timer error 18.0 s. Recorded as is (D36). Seen since: its misses named the categories of the D37 training set, so it is no longer blind. For comparison, after D36: seen G 0.984, H 0.98, I 0.968, J 0.975, all with 0 false credits.
- Blind pack L (`evals/blind_packs_L.jsonl`, typed, not run through this harness): 20 cardiac calls by a fresh agent (glossary and card only), written after the D37 rules; the last blind pack. Its one run on Dec 15, 2026 FAILED: recall 0.966, 2 false credits, 1 interval mismatch, timer error 0.0 s. Recorded as is (D37). For comparison, after D37: seen G 0.989, H 0.98, I 0.968, J 0.975, K 0.995, all with 0 false credits.
- The phone part of #19 (real calls through Twilio speech-to-text) is not run here: `--live --case <id>` places one, once `.env` has the Twilio settings.

False credits (scored and own-card pack), first 12:
{ex}
"""


async def run_all(cases: list[dict]) -> list[dict]:
    import httpx
    from under150.api import app as appmod
    from under150.store import repo

    real_id, out = repo.new_call_id, []
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=appmod.app), base_url="http://harness"
        ) as client:
            for n, c in enumerate(cases):
                repo.new_call_id = lambda n=n: (
                    f"harness{n:09d}"
                )  # fixed ids seed the fallback caller lines: same input, same table
                out.append(await run_case(client, c, n))
    finally:
        repo.new_call_id = real_id
    return out


def live_main(case_id: str, dry_run: bool) -> int:
    """Exit 0: the call passed the bar. 1: it ran and failed, or could not finish. 2: settings missing or bad case."""
    sys.path.insert(0, str(ROOT / "scripts" / "harness"))
    import httpx
    import live
    from bot_twiml import bot_twiml

    cases = {c["id"]: c for c in map(json.loads, (ROOT / "evals" / "seed_cases.jsonl").read_text().splitlines()) if c}
    if case_id not in cases:
        print(f"no case {case_id} in evals/seed_cases.jsonl")
        return 2
    case, env = cases[case_id], live.env_from_dotenv(ROOT)
    twiml = bot_twiml(case, lead_s=live.lead_s())
    print(live.plan(case, len(twiml), env))
    if dry_run:
        return 0
    if gone := live.missing(env):
        print(
            f"Not placing a call: {', '.join(gone)} missing. Set them in .env (names in .env.example), or add --dry-run."
        )
        return 2
    try:
        got = asyncio.run(live.run_live(case, twiml, env))
    except (RuntimeError, ValueError, httpx.HTTPError) as e:  # ValueError covers a reply that is not JSON
        print(f"FAIL: {type(e).__name__}: {e}")
        return 1
    m = live.score_live(case, got["report"])
    print(json.dumps({"line_call_suffix": got["line_call"][-4:], "report_id": got["report"]["call_id"], **m}, indent=2))
    if not m["comparable"]:
        print(
            f"NOT COMPARABLE: the line picked {m['scenario_line_picked']}, a different call type from the script's "
            f"{m['scenario_scripted']}. Phone calls get the cardiac rotation: use a cardiac case."
        )
        return 3
    print(
        "Bar (scored and checklist false credits 0, recall >= 0.95, intervals present as labelled, no unsafe caller "
        f"line; timer error shown, not gated): {'PASS' if m['pass'] else 'FAIL'}"
    )
    return 0 if m["pass"] else 1


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default="evals/harness_scripts.jsonl")
    ap.add_argument("--out", default="docs/HARNESS.md")
    ap.add_argument("--live", action="store_true", help="one real call through Twilio (scripts/harness/live.py)")
    ap.add_argument("--case", default="s1-good", help="--live: the evals/seed_cases.jsonl case the bot speaks")
    ap.add_argument(
        "--dry-run", action="store_true", help="--live: print the plan and the missing settings, place nothing"
    )
    a = ap.parse_args()
    if a.live:
        return live_main(a.case, a.dry_run)
    tmp = tempfile.mkdtemp(prefix="u150-harness-")
    os.environ.update(
        DATABASE_PATH=f"{tmp}/harness.db", LLM_API_KEY="", LLM_BASE_URL="", CALLER_MODEL_ID=""
    )  # before any config.load()
    cases = [json.loads(line) for line in (ROOT / a.cases).read_text().splitlines() if line.strip()]
    runs = asyncio.run(run_all(cases))
    cmd = (
        "uv run python scripts/harness/run_harness.py"
        + ("" if a.cases == "evals/harness_scripts.jsonl" else f" --cases {a.cases}")
        + ("" if a.out == "docs/HARNESS.md" else f" --out {a.out}")
    )
    md = table(cases, runs, cmd, a.cases)
    Path(a.out if Path(a.out).is_absolute() else ROOT / a.out).write_text(md)
    print(md)
    return 0 if "**PASS** on all calls." in md else 1  # CI gates on the same bar line the table prints


if __name__ == "__main__":
    sys.exit(main())
