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

## 5. Every right question pins to the clock (screen)

![Mid-call at 0:13. She dodged the address, so its pin is gray: asked, not given yet.](screens/console-gray-pin.jpg)
![In the recorded call, a later ask gets the address and the same pin turns green.](screens/clock-green-pin.jpg)

> Speaker notes: Alt text, left: the practice console mid-call, transcript on the left (the caller answers the address question with 'Please, you have to hurry'), the clock on the right with a gray dashed pin '0:01 asked address, not given yet' and green pins for conscious at 0:05 and breathing at 0:09. Right: the clock from the recorded call, the 0:03 address pin now green after a second ask at 0:16. Both are synthetic simulator calls (docs/media/console.webp and frame 50 of docs/media/practice-call.webp); screens.py cuts them.

## 6. The model talks. The code keeps score. (two-col)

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

## 7. How a call is scored (screen)

![From the landing page. The dashed step is the only one a language model runs, and nothing it writes can earn a point.](screens/scoring-flow.jpg)

> Speaker notes: Alt text: five boxes left to right. Twilio: you talk. Fixed rules: your words are scored (rule detector, clock, hidden-facts state machine). Language model, dashed: the caller answers from the facts released so far. Fixed rules: safety guards check every caller line. Fixed rules: your report cites a card line and the second. Captured from web/index.html on a local server.

## 8. The report shows the time and the card line behind it (screen)

![Opens with a result line, then both times on the call clock.](screens/report-result.jpg)
![Each note quotes the card line it is checked against and what you said, at the second you said it.](screens/report-cited-line.jpg)

> Speaker notes: Alt text, left: the report for the synthetic s1 call: 'Both practice lines met. Recognition at 0:17, inside 1:30; all required instructions at 0:24, inside 2:30. Still to tighten: 1 missed card line', then the two times with 1:13 and 2:06 to spare. Right: a debrief note, 'Good. You called it at 0:17', quoting protocol line L12 and the trainee's words. From docs/media/report.webp and report-citations.webp.

## 9. Practice library: six call types (table)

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

## 10. Built on Twilio (bullets)

- ConversationRelay: speech in, speech out, over one WebSocket
- Three ways in: dial the number, Ring me (an outbound call), or call from the browser with the Voice JavaScript SDK
- The disclaimer plays before every scenario; star ends the call and plays the debrief
- Works today: the browser simulator at /practice.html, the same engine without a phone. Phone paths built and tested offline; first live call: TBD

> Speaker notes: Every Twilio fact is marked verified, cited or unverified in docs/SPONSOR_TECH.md. Steps for the first call: docs/FIRST_CALL.md.

## 11. Eval numbers: run them yourself (table)

| Command | What it printed on Dec 15, 2026 (UTC) |
|---|---|
| uv run pytest -q | All pass. CI runs it on every push and pull request (.github/workflows/ci.yml) |
| uv run python scripts/run_evals.py --engine src | PASS, fitted (rules tuned on these): 189 calls, 1244 turns, recall 0.996, precision 0.992, false credits 0, max timer error 0.0 s |
| uv run python scripts/run_evals.py --engine src --cases evals/blind_packs_L.jsonl | FAIL, blind (run once, nothing tuned on it): 20 cardiac calls, 236 turns, recall 0.966, precision 0.962, false credits 2, interval mismatches 1, max timer error 0.0 s |
| uv run python scripts/harness/run_harness.py | PASS, fitted: 30 scripted calls, 318 turns, recall 1.0, precision 0.977, false credits 0 |
| uv run python scripts/rescore_evals.py | 188 of 188 scripted calls re-score identically |

_The blind row is the honest one: one run on 20 calls nobody tuned on (D37). Recall and timer meet the bar; it fails on two false floor credits, an approval and a deferred order, and one missed floor order. Typed scripts, not phone calls._

> Speaker notes: Say the blind row out loud. Pack L is the last blind pack: 20 calls the rules never saw, run once, shipped as is. Recall 0.966 and a 0.0 s timer error meet the bar for the first time. It still fails: "Good, flat on his back on the floor is perfect." is approval of what the caller did, not an order, and was credited; "Okay, so once we've got you set up, I'll have you get him on the floor." is a deferred order and was credited; "You put him down on the floor now, on his back." is an order and was missed. The fitted rows show the rules do what they were built to do; the blind row is what a new trainee call would get. Every number here is in the README eval table next to its command. Never add one that a command did not print.

## 12. Live numbers: not measured yet (table)

| Measure | Result |
|---|---|
| First live call: dial in, Ring me, browser | TBD |
| ConversationRelay latency | TBD |
| Speech-to-text accuracy on trainee speech | TBD |
| LLM time to first token | TBD |
| 30 harness calls placed from a second phone | TBD |

_No Twilio keys yet. Fill these only from a real call's logs._

> Speaker notes: Say this slide out loud: everything so far is offline. That honesty is part of the pitch.

## 13. Safety by design (bullets)

- A spoken disclaimer before every scenario: training line, not 911
- Say it's a real emergency and the caller stops and tells you to dial 911
- The caller never gives medical advice: guards, plus tests that check them
- Every debrief: Practice feedback based on public guidance. Not a certified protocol. Your center's card wins.
- Ring me never dials emergency numbers or short codes

> Speaker notes: The Safety Law is in docs/SAFETY.md, each rule with the code and test that enforce it.

## 14. Take the call (closing)

Open the practice page and pick a cardiac call.
Phone number: TBD.
github.com/vivek-tiwari-vt/under150

[0:00 to 3:00 bar: 1:30 recognition line, 2:30 instructions line]

> Speaker notes: Fill the phone number only once the line has taken a live call. Leave it on screen for five seconds.
