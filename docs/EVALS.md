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
- `evals/seed_cases.jsonl`: 196 labelled calls, 1252 trainee turns (Dec 17; 3 `live-DMSe` rows from a real call; 24 `trainB-` calls added for D33, 18 `trainC-` for D34, 18 `trainD-` for D35, 18 `trainE-` for D36, 18 `trainF-` for D37; four `live-` calls from the first real phone call for D38 (one credit, three conditionals), Dec 17): 15 cardiac arrest calls (s1 to s3), one good and one collision call per scenario pack (`ch-`, `st-`, `od-`, `fi-`, `dv-`), a cardiac cross-talk call (`pack-cross`) the turns a blind held-out set got wrong (`holdout-r1`, D2), and the turns blind sets A, B and C got wrong (`blindA-`, `blindB-`, `blindC-`, D17; these carry the caller's line in a `caller` field). Pack events are checked by `pack_false_credits` (bar 0) but stay unscored (D11). Fields: `id, scenario, script (good|slow|missed_gasp|negation), why, turns[{t_s, text, events[], caller?}]`. Includes speech-to-text misspellings (`s1-stt-noise`), negation (`s1-negation`, `s1-dont-move`), a question that is not recognition (`s1-question`), recognition shown only by a CPR instruction (`s1-implicit`), and two calls with no recognition at all.
- `evals/blind_packs_E.jsonl`, `evals/blind_packs_F.jsonl`: 30 pack calls each (255 and 242 turns), written apart from the rules (D17). Both were relabeled after the first runs, so they are no longer blind. Run with `--cases`: E passes the bar; F does not (Dec 15: recall 0.826, 1 false credit, 8 pack false credits), kept as the next fitting target.
- `evals/blind_packs_G.jsonl`: **seen, no longer blind (Dec 15).** It was blind for its one run below; its misses then named the phrasing categories a new training set covers (D33), so later runs on G are fitted numbers. 20 cardiac calls (221 trainee turns, s1 to s3, 7/7/6), written Dec 15 by a fresh agent that read only `docs/GLOSSARY.md` and `data/protocol_card.csv`, never the detector, `src/` or `evals/`: textbook, slow and missed-gasp calls, hedged and terse phrasing, speech-to-text spellings ("a dress", "chess", "fone"), non-native English, negations, conditionals, echoes. Run once. Not to be fitted: a rule change for one of its turns goes in through a seed case, and G stays as it is.
- `evals/blind_packs_H.jsonl`: **seen, no longer blind (Dec 15).** It was blind for its one run below; its misses then named the categories of the D34 training set, so later runs on H are fitted numbers. 20 cardiac calls (233 turns) written on Dec 15 after the D33 rule changes by a third fresh agent that read only the glossary and the protocol card, never the detector, G or the training set. Same brief as G. Run once; no rule is fitted to it.
- `evals/blind_packs_I.jsonl`: **seen, no longer blind (Dec 15).** It was blind for its one run below; its misses then named the categories of the D35 training set, so later runs on I are fitted numbers. 20 cardiac calls (221 turns) written on Dec 15 after the D34 rules by a fresh agent that read only the glossary (with the D34 paragraphs) and the protocol card, never the detector or earlier packs. Same brief as G and H. Run once; no rule is fitted to it.
- `evals/blind_packs_J.jsonl`: **seen, no longer blind (Dec 15).** It was blind for its one run below; its misses then named the categories of the D36 training set, so later runs on J are fitted numbers. 20 cardiac calls (230 turns) written on Dec 15 after the D35 rules by a fresh agent that read only the glossary (with the D34 and D35 paragraphs) and the protocol card. Same brief as G to I; it wrote 2 accent calls where 3 were asked. Run once; no rule is fitted to it.
- `evals/blind_packs_K.jsonl`: **seen, no longer blind (Dec 15).** It was blind for its one run below; its misses then named the categories of the D37 training set, so later runs on K are fitted numbers. 20 cardiac calls (216 turns, 4 accent calls) written on Dec 15 after the D36 rules by a fresh agent that read only the glossary (with the D34 to D36 paragraphs) and the protocol card. Same brief as G to J. Run once; no rule is fitted to it.
- `evals/blind_packs_L.jsonl`: **blind, the last one.** 20 cardiac calls (236 turns, 4 accent calls) written on Dec 15 after the D37 rules by a fresh agent that read only the glossary (with the D34 to D37 paragraphs) and the protocol card. Same brief as G to K. Run once; no rule is fitted to it, and the fit-and-test loop stops here: this is the blind number that ships.
- `evals/curveball_cases.jsonl`: 5 scripted curveball calls (28 turns) for s4 to s6, used by `tests/test_curveballs.py` and `scripts/rescore_evals.py`, not by `run_evals.py`.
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

## Current numbers (Dec 15, 2026)
- `--engine src`: 196 calls, 1252 turns, recall 0.996, precision 0.992, false credits 0, pack false credits 0, interval mismatches 0, timer error 0.0 s -> **PASS**.
- `--engine spike`: 19 cardiac calls without caller lines, 155 turns, recall 0.966, precision 1.0, false credits 0 -> **PASS**. The bench skips the D33 to D37 `trainB-` to `trainF-` calls (written for the src rules) and reports how many.

- **Pack G, its one blind run** (seen since: D33) (`--cases evals/blind_packs_G.jsonl`): 20 calls, 221 turns, recall **0.881**, precision 0.94, false credits **2**, pack false credits 0, interval mismatches **5**, timer error 0.0 s -> **FAIL**. This is the honest held-out number; the 0.998 above is on cases the rules were fitted to. The misses are listed in DECISIONS D32.
- **Pack H, its one blind run** (seen since: D34) (`--cases evals/blind_packs_H.jsonl`, Dec 15, after D33): 20 calls, 233 turns, recall **0.949**, precision 0.94, false credits **6**, pack false credits 0, interval mismatches **1**, timer error **8.0 s** -> **FAIL**. Misses by kind in D33.
- **Side by side after D33:** G (seen, fitted categories) recall 0.974, false credits 0, interval mismatches 3, FAIL; H (blind) recall 0.949, false credits 6, interval mismatches 1, timer 8.0 s, FAIL. H is the honest number.
- **Pack I, its one blind run** (seen since: D35) (`--cases evals/blind_packs_I.jsonl`, Dec 15, after D34): 20 calls, 221 turns, recall **0.936**, precision 0.946, false credits **5**, pack false credits 0, interval mismatches **4**, timer error 0.0 s -> **FAIL**. Misses by kind in D34.
- **Side by side after D34:** G (seen) recall 0.979, false credits 0, interval mismatches 1, FAIL; H (seen) recall 0.97, false credits 0, interval mismatches 0, PASS; I (blind) recall 0.936, false credits 5, interval mismatches 4, FAIL. I is the honest number.
- **Pack J, its one blind run** (seen since: D36) (`--cases evals/blind_packs_J.jsonl`, Dec 15, after D35): 20 calls, 230 turns, recall **0.944**, precision 0.959, false credits **1**, pack false credits **1**, interval mismatches **1**, timer error **22.0 s** -> **FAIL**. Misses by kind in D35.
- **Side by side after D35:** G (seen) recall 0.979, false credits 0, interval mismatches 1, FAIL; H (seen) 0.979, 0, 0, PASS; I (seen) 0.968, 0, 0, PASS; J (blind) recall 0.944, false credits 1, pack false credits 1, interval mismatches 1, timer 22.0 s, FAIL. J is the honest number.
- **Pack K, its one blind run** (seen since: D37) (`--cases evals/blind_packs_K.jsonl`, Dec 15, after D36): 20 calls, 216 turns, recall **0.946**, precision 0.972, false credits **1**, pack false credits 0, interval mismatches **3**, timer error **18.0 s** -> **FAIL**. Misses by kind in D36.
- **Side by side after D36:** G (seen) recall 0.984, false credits 0, interval mismatches 1, FAIL; H (seen) 0.98, 0, 0, PASS; I (seen) 0.968, 0, 0, PASS; J (seen) 0.975, 0, 0, PASS; K (blind) recall 0.946, false credits 1, interval mismatches 3, timer 18.0 s, FAIL. K is the honest number.
- **Pack L, its one blind run** (`--cases evals/blind_packs_L.jsonl`, Dec 15, after D37): 20 calls, 236 turns, recall **0.966**, precision 0.962, false credits **2**, pack false credits 0, interval mismatches **1**, timer error 0.0 s -> **FAIL** (recall and timer meet the bar; false credits and one interval do not). Misses by kind in D37.
- **Side by side after D37:** G (seen) recall 0.989, false credits 0, interval mismatches 1, FAIL; H (seen) 0.98, PASS; I (seen) 0.968, PASS; J (seen) 0.975, PASS; K (seen) 0.995, PASS; L (blind) recall 0.966, false credits 2, interval mismatches 1, timer 0.0 s, FAIL. L is the honest number.

The first baseline (Sun Dec 13, spike "hybrid", 15 calls): `turns 133, recall 1.000, precision 1.000, false_credits 0` -> PASS. See `DECISIONS.md` D2 for the four-way comparison and the honest limit (rules and cases share an author; the harness is the real test).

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
