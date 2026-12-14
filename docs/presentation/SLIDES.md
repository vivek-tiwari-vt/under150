# Under150: slides

Generated from `deck.json`. Edit `deck.json`, rebuild, then regenerate this file.

## 1. Under150 (title)

A practice phone line for new 911 call-takers. The AI plays the frightened caller. You are the dispatcher.

- Training line only. Not 911. Synthetic scenarios.

> Speaker notes: Open on the live call, not on this slide. Say the training-line sentence out loud before anything else.

## 2. Two numbers decide the call (stat)

- **90 s**: AHA target: recognize the cardiac arrest
- **150 s**: AHA target: first compression
- **0.8%**: Lower survival odds per extra second before compressions (Resuscitation 2022, 2,574 arrests)
- Median time to first compression in that study: 213 s, above the 150 s goal
- Most common barrier: the patient was not in position, for example on a bed

> Speaker notes: All three numbers are cited, not measured by us: AHA T-CPR program page and PMC10013180. Do not round or restate them.

## 3. Trainees meet this call live, first (bullets)

- New call-takers learn mostly on live calls with a trainer listening
- r/911dispatchers: a trainee fears they will not be signed off, "overwhelmed when things happen that have never happened before"
- A cardiac arrest call is rare per trainee and costly to get wrong
- There is no free line to practice the panicked caller at 2 AM

> Speaker notes: Reddit threads are in docs/research/reddit-x-evidence.md. Read them yourself before quoting. Add one tester quote here once you have one: [TESTER QUOTE].

## 4. The AI sits in the caller's seat (two-col)

**What the trainee does**
- Dials the number and answers like a console
- Asks address, phone, is he awake, is he breathing
- Hears gasping, decides it is not normal breathing
- Gets him to the floor, coaches compressions
- Presses star to end and hear the debrief

**What Teresa does**
- Panics and talks over you
- Calms down on short, firm commands
- Reveals facts only when asked (code, not prompt)
- Counts compressions out loud
- Breaks character if anyone says it is a real emergency

> Speaker notes: About 15 public entrants put the AI in the dispatcher's seat (research file section 5). We put it in the caller's seat.

## 5. The model talks. The code keeps score. (two-col)

**LLM (Teresa's words only)**
- Writes one short caller line per turn
- Gets only facts the state machine released
- Every line passes the advice and leak guards
- Fixed fallback line if a guard fails

**Deterministic code**
- Rules-first event detector, 13 event types
- Clock from real Twilio prompt arrival times
- Scenario state machine holds the hidden truth
- Every feedback item cites a protocol card line and a call moment

> Speaker notes: This is Law 2 in docs/SAFETY.md. Tests: test_no_llm_in_domain.py, test_safety.py, test_models.py.

## 6. Twilio does the hard parts of a phone call (bullets)

- ConversationRelay: speech in, speech out, over one wss WebSocket
- Interrupts: what the trainee actually heard is stored from utteranceUntilInterrupt
- Turn detection, DTMF star to end, recording on the report
- Ring me: an outbound call so judges need not dial
- Disclaimer in Say before Connect, every call

> Speaker notes: All features checked against Twilio docs on Dec 13, 2026. See docs/SPONSOR_TECH.md.

## 7. Design choices, measured on Dec 13 (ran) (table)

| Choice | Options measured | Result |
|---|---|---|
| Event detector | keyword, fuzzy, regex, hybrid | hybrid: recall 1.000, 0 false credits on 133 seed turns |
| First audio | batch, stream, filler then stream | first frame 915 ms, 451 ms, 0.5 ms (simulated model) |
| Protocol citation | token set, TF-IDF, BM25 | default card 12/12 for all; alt card BM25 10/11 |
| Signature check | ours vs twilio-python 9.14.0 | 400/400 agree |

> Speaker notes: Numbers from scripts/bench, see DECISIONS.md D2 to D5. The latency spike uses a simulated model (450 ms to first token), so it ranks the options; it is not a real phone latency.

## 8. Harness: 30 real calls by a trainee bot (table)

| Metric | Target | Result |
|---|---|---|
| Event recall | 0.95 or more | TBD |
| False credits | 0 | TBD |
| Timer error | within 2 s | TBD |
| Hidden-fact leaks spoken | 0 of 30 | TBD |
| Caller first audio p50 | under 1.2 s | TBD |

> Speaker notes: Fill from evals/harness_calls.jsonl in Phase 4. Never put a number here that the harness did not produce.

## 9. Safety by design (bullets)

- Spoken disclaimer before every scenario: training line, not 911
- Any real-emergency phrase: break character, tell the person to hang up and dial 911
- The caller never gives medical advice; guards plus tests
- Debrief says: not a certified protocol, your center's card wins
- Ring me refuses emergency numbers and short codes

> Speaker notes: Training-line safety skill: .claude/skills/training-line-safety/SKILL.md.

## 10. Practice tonight (closing)

[PHONE NUMBER] · [REPO URL]

- Free and open source
- Training line only. Not 911.

> Speaker notes: Leave the number on screen for 5 seconds. Fill the brackets only when the number is live.

