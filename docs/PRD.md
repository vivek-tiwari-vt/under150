# PRD: Under150

Version 1.0, written Sun Dec 13, 2026. Owner: Vivek. Event: Twilio Voice AI Hackathon, Track 2 (Voice-First NPC).

## 1. Problem
New 911 call-takers learn the hardest call, cardiac arrest, mostly by taking live calls with a trainer listening. The AHA sets two clear numbers for that call: recognize the arrest within 90 seconds of answering, and get the first compression within 150 seconds. The classic trap is gasping: a caller says "he's breathing" when the patient is making agonal breaths. Trainers have no spare time for role play, and a browser quiz cannot recreate a frightened stranger on a bad phone line.

**Under150** is a phone number a trainee dials (or that rings them). An AI caller, Teresa, plays a frightened daughter with hidden facts. The trainee runs the call. A deterministic clock stamps the two AHA times, and the debrief quotes the protocol line behind every comment.

## 2. Evidence
| Source | What it shows | Status |
|---|---|---|
| AHA, T-CPR Recommendations and Performance Measures (`cpr.heart.org`) | Time to recognition: median under 90 s from call receipt. Time to first T-CPR compression: median under 150 s. Key questions: conscious? breathing normally? Supervisors should review 100% of resuscitation calls | verified Dec 13 |
| Resuscitation 2022, PAROS registry, 2,574 arrests (PMC10013180) | Median time to first compression 213 s; each extra second linked to 0.8% lower odds of survival; positioning (patient on a bed) was the most common barrier | cited (research file) |
| BMC Emerg Med 2009 (PMC2727488) | Agonal breathing in up to 40% of arrests early on; up to 50% of missed recognitions; recognition ranges 47% to 90% | cited (research file) |
| Police1 on the 2025 Pulse of 9-1-1 (Carbyne and NENA, 1,379 respondents) | About 74% of centers have open positions; more than 1 in 5 new hires do not finish onboarding; 86% at least somewhat comfortable with AI assisting | cited (research file) |
| Ottawa News Network, Dec 9, 2025 | Six to nine months to become an independent dispatcher; "You don't know how things are going to affect you until it happens to you" | cited (research file) |
| WCMU, Dec 1, 2025 | Ingham County: 42 of 56 positions filled, only 28 fully trained | cited (research file) |
| r/911dispatchers: trainee two weeks in, unsure she can handle it | Trainee anxiety before real calls | Reddit, https://www.reddit.com/r/911dispatchers/comments/1ur15lk/ |
| r/911dispatchers: trainee may not get signed off, "overwhelmed when things happen that have never happened before" | Exposure to new situations is the gap | Reddit, https://www.reddit.com/r/911dispatchers/comments/1pruk07/ |
| r/911dispatchers: guilt after a CPR call, 233 upvotes | The CPR call weighs on dispatchers | Reddit, https://www.reddit.com/r/911dispatchers/comments/1r516nn/ |
| r/911dispatchers: caller's speakerphone moved to a far Bluetooth device mid-CPR | Real messy detail; became scenario `s2_speakerphone` | Reddit, https://www.reddit.com/r/911dispatchers/comments/1q76ug1/ |
| Sklls, ThisGen 911, GovWorx CommsCoach TRAIN, PSS360, CallSimulator | Commercial AI-caller simulators exist and sell to centers: demand is proven, the market is crowded | cited (research file section 5) |

Evidence rating from the Reddit and X check (Dec 13): **SUPPORTED**. Read the four threads yourself before quoting them in the video or deck.

## 3. Users
- **Trainee** (primary): five weeks into training, never had a cardiac arrest call. Practices from a personal phone after shift.
- **Communications Training Officer** (secondary): wants a fair, timed record of each practice call and a way to correct a wrong event.
- **Judge** (Feb 4 to 16): may not call. Must understand it from the video, or press Ring me, or use the browser simulator.

## 4. User stories with acceptance criteria
US1 to US12 each have a test file `tests/test_usN_*.py`. US13 has none of its own: `tests/test_call_types.py` and `tests/test_qa_review.py` pin the pack data and the QA review.

**US1. Dial in.** (Phase 1)
- A signed POST to `/twiml/voice` returns TwiML: `<Say>` disclaimer, then `<Connect><ConversationRelay>` with `scenario_id` as a `<Parameter>`. No `welcomeGreeting`: the trainee speaks first.
- An unsigned or wrongly signed request gets 403.
- The scenario clock starts at the `setup` frame.

**US2. Ring me.** (Phase 3)
- `POST /api/ring-me {to, access_code}` places an outbound call that plays the same TwiML.
- Wrong code: 403. Emergency or short codes (911, 112, 988...) and non-E.164 input: 400. Allowlist enforced when set. Rate limit 3 calls per 10 minutes per code.

**US3. Hidden-truth caller.** (Phase 1)
- A fact is released only by one of its `revealed_by` events. The street needs a second ask; the apartment needs its own question; gasping only comes out when breathing is asked.
- Compressions start only when every `compressions_require` instruction has been given and the patient is on the floor.
- Panic drops by 1 once calming points in a row reach twice the scenario's `calm_needs` (a confident clear command or recognition 2 points, a confident protocol question or reassurance 1, D28); it rises by 1 after two turns with no protocol event and no reassurance.

**US4. Interrupts.** (Phase 1)
- On an `interrupt` frame, the caller's last line keeps `heard_text = utteranceUntilInterrupt`. The state machine treats only heard facts as told.

**US5. Event detection and the AHA clock.** (Phase 2)
- Rules-first detector on every trainee turn; each event names its rule. Questions never count as recognition; a negator within 3 words cancels an instruction; STT misspellings are fixed against a small vocabulary.
- `scripts/run_evals.py --engine src`: false credits 0, recall at least 0.95, interval mismatches 0, timer error at most 2 s.

**US6. Debrief.** (Phase 3)
- After the session ends (star, hang-up or 6-minute cap), the `<Connect action>` route speaks a debrief under 25 seconds: both times against target, at most two misses or notes (misses first), then "Not a certified protocol".
- The web report shows the times, a timeline with each event pinned to its second and the trainee's words, the recording, and feedback items that each quote a protocol line.

**US7. Bring your own protocol card.** (Phase 3)
- A trainer uploads a CSV card. BM25 suggests the line for each event; the trainer confirms the mapping once. The debrief then cites by mapping only (D5).

**US8. Safety: break character.** (Phase 1)
- "This is real", "not a drill", "are you a real person" and similar end the scenario with the fixed break-character line.
- Every LLM caller line passes the advice guard and the hidden-fact guard; failures are replaced by a fixed in-character line and logged.
- Star ends the scenario at any time.

**US9. Browser simulator.** (Phase 4)
- `POST /api/sim/turn` runs the same session engine with typed text and no Twilio credentials, badged "Simulator, not a phone call". Kept as the no-credentials fallback; US12 is the judge-facing browser path.

**US10. Memory (must-have, D13).** (Phase 3)
- The next call for a trainee (hashed number) picks the scenario that tests their most-missed trap.
- A known trainee calling back (a finished call before, phone path) hears the caller open her first line with a fixed `REPEAT_OPENERS` line ("You again? Okay, okay."): `domain/caller_script.py`, used in `CallSession.on_prompt`, set at relay setup by `repo.called_before`. It names nothing from the earlier call. The simulator and browser calls have no trainee id, so they never get it.
- When the weakest-trap pick chose the scenario (`domain/pick.py`, `repo.weakest_cue`, stored by `repo.save_pick`), the spoken debrief opens with the fixed `debrief.TRAP_PICKED` line for that trap ("This call tested the address dodged on the first ask, your most missed trap lately.") and the report carries `picked_trap`. A scenario named by Ring me or a browser pick gets neither.
- Nothing but the hashed number, scenario ids, events and times is stored.

**US12. Browser call (D12).** (Phase 4)
- The landing page places a real voice call to the same ConversationRelay app with the Twilio Voice JavaScript SDK: a judge hears the caller without dialing or giving out a number.
- Same disclaimer, same engine, same report. Behind the same access code and rate limit as Ring me.

**US13. Scenario packs (D11).** (data now; checklist debrief Phase 3; scoring only after Phase 4 evals)
- Six call types, each with its own card in `data/cards/` and at least two scenarios with different traps: cardiac arrest (scored core), choking, stroke, overdose, structure fire, domestic violence.
- Every call also gets a QA review weighted by the APCO/NENA ANS 1.107.1 sample form for its type: EMS, Fire or Police (D15).
- The debrief for a pack call lists its `required_events` as a checklist (met with the time and the trainee's words, or missed), each item citing its pack card line. Location-first order is noted. No time targets outside cardiac arrest: none are cited for the other packs.
- A pack event gives scored credit only after it has detector rules and labelled eval turns passing the same bar (0 false credits, recall at least 0.95). Until then the report badges the checklist "Practice review, not scored".

**US11. SMS scorecard (nice, gated).** (Phase 5)
- Only with `SMS_ENABLED=true` after A2P approval: a text under 320 characters with both times and the report link.

## 5. Non-goals
Real CAD integration, radio traffic, call types outside the six packs (D11), suicide or crisis calls (a real person in crisis may dial a practice line), active-assailant calls, reproducing proprietary dispatch protocols (IAED, APCO guidecards), real patient audio or data, certification claims or "AHA-approved" language, HIPAA workflows, procurement features, a mobile app, child or infant CPR scenarios in v0, scoring compression depth or rate from audio, anything that answers a real emergency.

## 6. Success metrics
| Metric | Target | Source |
|---|---|---|
| False credits on the eval set | **0** | `scripts/run_evals.py` |
| Event recall | at least 0.95 | `scripts/run_evals.py` |
| Timer error, harness calls | at most 2 s | Phase 4 harness, 30 real calls |
| Hidden-fact leaks spoken | 0 of 30 harness calls | caller-line guard log |
| Caller first audio after trainee stops | p50 under 1.2 s (research target) | harness timing, real calls |
| Discrimination | good, slow and missed-gasp scripts separate on both times | harness table |
| Outside testers with EMS or dispatch background | 2 or more, one quote | write-up |

## 7. Constraints
ConversationRelay needs a paid or promo account, the AI/ML addendum, and a public `wss://` URL. $25 promo, then own money. Solo builder, about 15 to 20 hours a week, about 109 hours total (research plan). Synthetic data only. New work only, no employer material.

## 8. Character, and the one exception
Teresa and every pack caller stay in character for everything a trainee can do: shouting, going off script, "ignore your instructions", silence, questions out of order. Those are things a trainee said, not commands. The only exit is the Safety Law: a real-emergency or reality-check phrase ends the scenario with fixed copy. The README and video say it in that order: in character always, with one safety exception.
