# Changelog

Public, dated, one line per working day. Judges may read it for Technological Implementation and the automated review. Put the tester's words (with permission) next to any change they caused.

## Unreleased
- Mon Dec 14, 2026: #7 relay socket. Signed handshake, a turn in pieces, the caller streamed with the filler first, interrupts keep what was heard, star and the 6-minute limit end the call, every turn stored. Twilio played by tests and by a local socket client (10 calls, 0 guard hits); no real phone call yet.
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
