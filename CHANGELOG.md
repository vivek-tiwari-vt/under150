# Changelog

Public, dated, one line per working day. Judges may read it for Technological Implementation and the automated review. Put the tester's words (with permission) next to any change they caused.

## Unreleased
- Sun Dec 13, 2026: pack created. Docs, protocol card (12 lines, each with a named source), 3 synthetic scenarios, 15 labelled eval calls (133 trainee turns), 3 benchmark spikes plus a signature cross-check, scaffold with 68 passing tests and 29 red stubs.

<!-- Template
## v0.1 (Sat Dec 26): Teresa answers
- Dial the number, hear the disclaimer, take the s1 call, interrupt her, press star. 0 leaks in 10 calls.

## v0.4 (Sat Jan 16): Proof
- 30 harness calls: recall [x], false credits [x], timer error [x] s. Command: uv run python scripts/run_evals.py --engine src --cases evals/harness_calls.jsonl

## v0.5 (Sat Jan 23): Changed because a tester said "<quote>"
- What changed and why.
-->
- Sun Dec 13, 2026: scenario packs (choking, stroke, overdose, structure fire, domestic violence): 5 sourced cards, 10 scenarios, `CallType` in the models, pack tests; memory promoted to must-have; browser call story added; debrief disclaimer made call-type neutral (red first); QA review on APCO/NENA ANS 1.107.1 sample forms (`domain/qa.py`); leftover search-tool references removed from skills. 129 pass, 29 red stubs.
- Sun Dec 13, 2026: s1 to s3 streets renamed to invented ones (Safety Law rule 6); test added. 130 pass, 29 red stubs.
- Mon Dec 14, 2026: signed /twiml/voice with rotation and trainee memory (#6, #14), cited debrief and /twiml/after (#9), SQLite store (#10), web report with recording proxy and contest (#11), Ring me behind code, allowlist and rate limit (#12), card upload with BM25 suggestions and one-time confirm (#13). 165 pass, 19 red stubs left, all in the engine (#2 to #5) and the simulator (#17).
- Sun Dec 13, 2026 (engine): detector rules ported into `domain/detector.py` with named rule ids, the hidden-truth scenario `step()`, `CallSession` (guards, interrupts, star, 6-minute cap), scripted and LLM caller with a sentence guard and jargon filter, the browser practice call on the real engine ending in a report (#17), the dispatch-console website.
- Mon Dec 14, 2026 (detector): pack detector rules and the call-review checklist (#15); echo-backs, conditionals ("if he stops breathing..."), deferrals ("in a sec") and acknowledgements earn no credit; blind sets B and C folded in; pack checklists stay unscored because set C missed the bar (D17).
- Mon Dec 14, 2026 (proof): offline harness, 30 blind scripted calls through the simulator engine, table in `docs/HARNESS.md`; the first run FAILED (recall 0.980, one lost first-compression time, one wrong callback tick), now fitted (D18). `uv run python scripts/harness/run_harness.py`.
- Mon Dec 14, 2026 (phone path): `/ws/relay` ConversationRelay socket (#7), built and tested offline: signed handshake, filler then guarded lines, star ends, break character, a silent line ends at 6:00, trainee speech reported during caller speech. A failed or silent call says it was not scored and stays out of trainee memory. `RELAY_CAPTURE_DIR` saves one redacted frame per type from the first real call. Practice calls can be scored against an uploaded card.
- Mon Dec 14, 2026 (safety): a break-character end says the break line again from `/twiml/after`, then hangs up, so it is heard even if the socket's `end` cut it off (D19).
- Mon Dec 14, 2026 (browser call): "Call from browser" on `/practice.html` with the Voice JavaScript SDK (#18): `/api/voice-token` signs a 10-minute token behind the Ring me code and limit; the TwiML App reuses `/twiml/voice?kind=browser` (D20). Not tried on a live call yet.
- Mon Dec 14, 2026 (audit): the browser call can always hang up; card uploads refused over 64 KB before reading and capped at 10 per 10 minutes; one access-code check. `uv run pytest -q`: 337 passed.

- Dec 14, 2026: discard transcript and scoring data on safety exit, turn off default Ring me recording, and retain only synthetic frame shapes in optional test capture.
- Mon Dec 14, 2026 (drill): Drill the miss. A report offers its first missed or late step. The drill replays the stored call through a fresh engine up to the caller line that cues the step, runs on the first call's clock, and scores that one step with a cited before and after (D21). Simulator only.
- Mon Dec 14, 2026 (trainer): `/trainer` behind the access code: on-time shares per call kind, most missed card lines, weakest trap per trainee, each block with the SQL that produced it; a test runs the shown SQL against the shown rows.
- Mon Dec 14, 2026 (curveballs): three cardiac variants, simulator only (D22): a caller who needs two confident commands in a row to calm, a call that drops and comes back on a callback or a redial 20 s later, a neighbor who takes the phone and can't give the caller's number. Spanish caller not built: the safety checks are English-only (D23).
- Mon Dec 14, 2026 (round 4): "Get him off the bed and flat on his back on the floor" counts as the floor instruction (red first); the uploaded card id is stored per call, so drills cite it; the trainer gate backs off per client with a global cap instead of a 10-minute lockout (D24); re-score audit, `uv run python -m under150.store.rescore` (D25).
- Tue Dec 15, 2026 (docs): README, changelog and demo script brought up to date; `scripts/rescore_evals.py`: 101 of 101 scripted calls re-score identically; a drill of a dropped call is tested through the API. `uv run pytest -q`: 421 passed.
