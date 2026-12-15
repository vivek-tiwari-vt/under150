# Under150: slides

Generated from `deck.json` by `node build_deck.js deck.json --md SLIDES.md`. Edit `deck.json`, not this file.

## 1. Under150 (title)

A practice 911 line. The AI caller hides the truth until you ask the right question. Code, not the AI, keeps the clock and the score.

[0:00 to 3:00 bar: 1:30 recognition line, 2:30 instructions line]

> Speaker notes: Open on a practice call, not on this slide. Say the training-line sentence out loud before anything else.

## 2. Two practice lines on one call clock (clock)

Counted from the moment you answer. Gray is normal; color only ever marks a line.

- Cardiac arrest calls are timed against both lines, inspired by AHA T-CPR system goals
- The other call types end with a call-review checklist, shown as practice and not scored
- The simulator times a typed or spoken conversation; it does not measure physical compressions

> Speaker notes: Same bar as the landing page, the console and the report. Amber is the 1:30 recognition line, red the 2:30 instructions line.

## 3. The caller is the hard part (bullets)

- She panics, talks over you, and leaves out anything you don't ask for
- She calls it breathing when it's gasping, and never offers the apartment number
- Many new call-takers meet this call first live, with a trainer listening
- Under150 is a line to practice on first

> Speaker notes: Evidence: r/911dispatchers threads on trainee fear, sign-off pressure and CPR calls, linked in docs/research/reddit-x-evidence.md. Read them before quoting. Tester quote: TBD.

## 4. You take the call. The AI is the caller. (two-col)

**What the trainee does**
- Answers and gets the address first
- Asks: is he awake? is he breathing normally?
- Hears gasping and calls it
- Gets him flat on the floor, coaches compressions
- Ends the call and reads the debrief

**What the caller does**
- Panics and talks over you
- Says a hidden fact only when you ask for it
- Calms down on short, firm commands
- Stops and says dial 911 if you call it a real emergency
- Never gives medical advice

> Speaker notes: Most voice entries put the AI in the dispatcher's seat. Under150 puts it in the caller's seat.

## 5. The model talks. The code keeps score. (two-col)

**The LLM: the caller's words only**
- Writes one short caller line per turn
- Sees only the facts the scenario has released
- Every line passes the advice and leak guards
- A fixed line stands in if a guard fails

**Deterministic code**
- Rules-first event detector
- The call clock, from the moment you answer
- The scenario state machine holds the hidden facts
- Every debrief note quotes a card line and the second you said it

> Speaker notes: Law 2 in docs/SAFETY.md. Tests: test_no_llm_in_domain.py, test_safety.py.

## 6. Practice library: six call types (table)

| Call type | What the trainee practices |
|---|---|
| Cardiac arrest | Recognition by 1:30, required instructions by 2:30. Curveballs: a caller who won't calm down, a dropped call, a bystander who takes the phone |
| Choking | Tell a mild obstruction from a severe one; re-check when things change |
| Stroke | The last-known-well time, not when it was noticed; face, arm, speech |
| Overdose | Breathing checks, naloxone, and when it becomes a CPR call |
| Structure fire | Get people out, keep them out, close doors, stay on the line |
| Domestic violence | Safe-to-talk checks, weapons, where the suspect is, caller safety |

_16 synthetic practice calls (ls data/scenarios/*.json | wc -l). Every caller and address is synthetic. Curveballs and drills run in the browser simulator only._

> Speaker notes: A new practice call is one JSON file in data/scenarios/, checked by tests/test_call_types.py.

## 7. Built on Twilio (bullets)

- ConversationRelay: speech in, speech out, over one WebSocket
- Three ways in: dial the number, Ring me (an outbound call), or call from the browser with the Voice JavaScript SDK
- The disclaimer plays before every scenario; star ends the call and plays the debrief
- Works today: the browser simulator at /practice.html, the same engine without a phone. Phone paths built and tested offline; first live call: TBD

> Speaker notes: Every Twilio fact is marked verified, cited or unverified in docs/SPONSOR_TECH.md. Steps for the first call: docs/FIRST_CALL.md.

## 8. Eval numbers: run them yourself (table)

| Command | What it printed on Dec 15, 2026 (UTC) |
|---|---|
| uv run pytest -q | All pass. CI runs it on every push and pull request (.github/workflows/ci.yml) |
| uv run python scripts/run_evals.py --engine src | PASS: 88 calls, 419 trainee turns, recall 0.998, precision 0.988, false credits 0, max timer error 0.0 s |
| uv run python scripts/harness/run_harness.py | PASS, fitted: 30 scripted calls, 318 turns, recall 1.0, precision 0.977, false credits 0; cardiac recognition in 1:30 on 5 of 12 |
| uv run python scripts/rescore_evals.py | 123 of 123 scripted calls re-score identically |

_Typed scripts through the simulator engine, not phone calls. Both sets are fitted; the first blind runs, one of which missed the bar, are in DECISIONS.md D17 and D18._

> Speaker notes: Every number here is in the README's eval table next to its command. Never add one that a command did not print.

## 9. Live numbers: not measured yet (table)

| Measure | Result |
|---|---|
| First live call: dial in, Ring me, browser | TBD |
| ConversationRelay latency | TBD |
| Speech-to-text accuracy on trainee speech | TBD |
| LLM time to first token | TBD |
| 30 harness calls placed from a second phone | TBD |

_No Twilio keys yet. Fill these only from a real call's logs._

> Speaker notes: Say this slide out loud: everything so far is offline. That honesty is part of the pitch.

## 10. Safety by design (bullets)

- A spoken disclaimer before every scenario: training line, not 911
- Say it's a real emergency and the caller stops and tells you to dial 911
- The caller never gives medical advice: guards, plus tests that check them
- Every debrief: Practice feedback based on public guidance. Not a certified protocol. Your center's card wins.
- Ring me never dials emergency numbers or short codes

> Speaker notes: The Safety Law is in docs/SAFETY.md, each rule with the code and test that enforce it.

## 11. Take the call (closing)

Open the practice page and pick a cardiac call.
Phone number: TBD.
github.com/vivek-tiwari-vt/under150

[0:00 to 3:00 bar: 1:30 recognition line, 2:30 instructions line]

> Speaker notes: Fill the phone number only once the line has taken a live call. Leave it on screen for five seconds.
