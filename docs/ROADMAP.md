# Roadmap

Times are Chicago. About 15 to 20 hours a week (weeknights 7 to 10 PM, weekend blocks). Every phase ends with a tagged version, a `CHANGELOG.md` line and green acceptance commands. Week plan follows research file section 11.

| Phase | Version | When | Scope | Executable acceptance |
|---|---|---|---|---|
| 0. Accounts + plan sign-off | none | Sun Dec 13 to Sat Dec 19 | Vivek: promo code request **today**, Twilio account, number, AI/ML addendum, host. Claude Code: `/delusional` audit of `docs/`, run the Gemini Python starter once, capture live frames | `ls tests/fixtures/live_samples/setup.json tests/fixtures/live_samples/prompt.json tests/fixtures/live_samples/interrupt.json`; `uv run pytest -q` shows 130 passed, 29 failed (stubs) |
| 1. Teresa answers | **v0.1** | Sun Dec 20 to Sat Dec 26 | F1 to F4: signed TwiML, relay socket, state machine, caller prompt with guards, interrupts, star to end | `uv run pytest tests/test_us1_dial_in.py tests/test_us3_hidden_truth.py tests/test_us4_interrupts.py tests/test_us8_safety_break.py -q` green; Vivek plays s1 by phone 10 times, `grep -c leak tmp/guard.log` prints 0 |
| 2. The clock | **v0.2** | Sun Dec 27 to Sat Jan 2 | F5, F6: port the detector, event clock, spoken debrief | `uv run pytest tests/test_us5_detect_clock.py -q`; `uv run python scripts/run_evals.py --engine src` prints PASS; a real call ends with both times spoken |
| 3. The report | **v0.3** | Sun Jan 3 to Sat Jan 9 | F7 to F10, F14: web report with recording and citations, Ring me, two more scenarios, card upload, trainee memory (US10); checklist debrief for scenario packs (US13, practice review) | `uv run pytest tests/test_us2_ring_me.py tests/test_us6_debrief.py tests/test_us7_protocol_card.py tests/test_us10_memory.py tests/test_qa_review.py tests/test_call_types.py -q`; a second call from the same phone picks the most-missed trap; Ring me calls Vivek's phone; report shows each item with "Protocol line Ln" |
| 4. Proof | **v0.4** | Sun Jan 10 to Sat Jan 16 | F11, F12, F15: second number + trainee bot, 30 real calls (10 good, 10 slow, 10 missed gasp), metrics table, browser call (US12), simulator kept as fallback. If ahead: labelled eval turns for one pack so it can be scored | `uv run python scripts/run_evals.py --engine src --cases evals/harness_calls.jsonl` prints PASS (timer error at most 2 s on real calls); `uv run pytest tests/test_us9_simulator.py -q` |
| 5. People | **v0.5** | Sun Jan 17 to Sat Jan 23 | Polish, README with diagram and license, 2 to 3 testers with EMS or dispatch background, office hours **Thu Jan 21, 2 PM**, nice-to-haves only if ahead. **Feature freeze Sat Jan 23, 6 PM** | `uv run pytest -q` all green except nice-to-have tests; `gh repo view --json licenseInfo` shows a license; tester quote saved with permission |
| 6. Submit | **v1.0** | Sun Jan 24 to Mon Jan 25 | Video (several takes), Devpost text, **submit by Mon Jan 25, 12:00 PM** (deadline 7:00 PM). Top up the balance | `curl -s $PUBLIC_BASE_URL/healthz` returns ok; Vivek dials from another phone after submitting; Devpost shows "Submitted" |
| 7. Keep it alive | v1.0 | Mon Jan 25 to Fri Feb 19 | Judging Feb 4 to 16. No feature work. Watch balance and errors | `curl -s $PUBLIC_BASE_URL/healthz` daily; Twilio balance above $15 |

## Daily non-negotiables
1. `uv run pytest -q` and `uv run python scripts/run_evals.py --engine src` (once Phase 2 lands).
2. One `CHANGELOG.md` line per working day.
3. Every wrong event found on a real call becomes an eval turn before it is fixed.

## Cut order if late (cut from the top)
N4 dashboard, N3 Spanish caller, N2 SMS, F13 pack scoring (keep pack scenarios playable with the practice-review checklist), F10 card upload (keep the default card), F9 third scenario (keep two), F12 simulator (keep Ring me and the browser call). **Never cut** the harness table (F11), the disclaimer and break-character, or the zero-false-credit bar.
