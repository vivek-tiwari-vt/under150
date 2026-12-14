# Evals

## What we measure
For every trainee turn and every event type: did the detector find the events the trainee really did, and nothing else? Then, per call: do the two AHA times come out right?

| Metric | Meaning | Bar |
|---|---|---|
| **Pack false credits** | A line on the call's own pack checklist ticked for a step the trainee did not take (for example a fire "anyone inside" from "anyone else in the car"). Pack events off that card tick nothing and print as `pack_extra_off_card` (D17) | **0** |
| **False credits** | A scored event found that the trainee did not do (for example "Don't push yet" counted as a push instruction). It teaches the trainee a missed step was fine | **0** |
| Recall | Events found / events the trainee did | at least 0.95 |
| Interval mismatches | A recognition or first-compression time that exists in truth but not in the output, or the other way round | **0** |
| Max timer error | Largest gap between detected and labelled AHA times | at most 2.0 s |
| Precision | Found events that were right / all found | watched, not a bar |

Why false credits and not misses are the hard bar: a missed event shows up on the report and the trainer can contest it; an invented one quietly rewards the wrong habit.

## Files
- `evals/seed_cases.jsonl`: 64 labelled calls, 357 trainee turns (Dec 14): 15 cardiac arrest calls (s1 to s3), one good and one collision call per scenario pack (`ch-`, `st-`, `od-`, `fi-`, `dv-`), a cardiac cross-talk call (`pack-cross`) the turns a blind held-out set got wrong (`holdout-r1`, D2), and the turns blind sets A, B and C got wrong (`blindA-`, `blindB-`, `blindC-`, D17; these carry the caller's line in a `caller` field). Pack events are checked by `pack_false_credits` (bar 0) but stay unscored (D11). Fields: `id, scenario, script (good|slow|missed_gasp|negation), why, turns[{t_s, text, events[], caller?}]`. Includes speech-to-text misspellings (`s1-stt-noise`), negation (`s1-negation`, `s1-dont-move`), a question that is not recognition (`s1-question`), recognition shown only by a CPR instruction (`s1-implicit`), and two calls with no recognition at all.
- `evals/citation_queries.jsonl` + `evals/alt_card_example.csv`: the citation spike (D5).
- `evals/harness_scripts.jsonl`: 30 typed scripts (set D, D18) run offline through the simulator engine by `scripts/harness/run_harness.py`, table in `docs/HARNESS.md`. Not phone calls.
- `evals/harness_calls.jsonl`: **to build in Phase 4.** 30 real calls placed by the trainee bot (`scripts/harness/bot_twiml.py`) from a second number: 10 good, 10 slow, 10 missed gasp. Same format, with `t_s` taken from real `prompt` arrival times. This is the held-out set.

## How to run
```bash
uv run python scripts/run_evals.py --engine spike   # bench detector (D2): cardiac calls without caller lines; pack and echo calls skipped
uv run python scripts/run_evals.py --engine src     # src/under150/domain/detector.py (Phase 2)
uv run python scripts/run_evals.py --engine src --cases evals/harness_calls.jsonl
uv run python scripts/bench/spike_detector.py       # all four strategies side by side
```
Exit code 1 below the bar. CI and `/verify-proof` use the exit code.

## Baseline (ran Sun Dec 13, 2026, spike engine "hybrid")
`turns 133, recall 1.000, precision 1.000, false_credits 0, interval_mismatches 0, max_timer_error_s 0.0` -> **PASS**. The `--engine src` path raises `NotImplementedError` until Phase 2 ports the detector. See `DECISIONS.md` D2 for the four-way comparison and the honest limit (rules and cases share an author; the harness is the real test).

## Harness table for the README and video (Phase 4, fill with real numbers only)
| Metric | Target | Result |
|---|---|---|
| Event recall on 30 real calls | 0.95+ | TBD |
| False credits | 0 | TBD |
| Timer error, recognition and first compression | within 2 s | TBD |
| Hidden-fact leaks spoken | 0 of 30 | TBD |
| Caller first audio after trainee stops, p50 / p95 | under 1.2 s p50 | TBD |
| Interrupts where the caller stopped and heard_text was stored | 100% | TBD |
| Mean recognition time: good / slow / missed gasp scripts | separated | TBD |

## The red-first loop
1. A harness or human call produces a wrong event, a wrong time or an unsafe caller line.
2. Add that turn to `evals/seed_cases.jsonl` (with `why`) or a case to `tests/test_safety.py`.
3. Run evals or the test: it must fail first.
4. Fix the rule or the guard. Re-run until the bar passes and `uv run pytest -q` is green.
5. If matching changed, re-run `scripts/bench/spike_detector.py` and update `DECISIONS.md` D2.
