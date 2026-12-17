# Submission Write-up (draft)

Fill every [bracket] with a real value before you submit. Do not submit until the number works from a different phone.

## Name
Under150

## Track
Track 2: Voice-First NPC

## Tagline
Dial in. Take a cardiac arrest call from a frightened caller. Beat 150 seconds.

## What it does
Under150 is a practice phone line for new 911 call-takers. You dial [PHONE NUMBER] and hear a short disclaimer: this is a training line, not 911. Then you answer like a dispatcher. Teresa, an AI caller, says her father collapsed. She panics, talks over you, and only tells you what you ask for. If you recognize that his gasping is not normal breathing, get him to the floor and coach compressions, she counts out loud. Press star to end. A spoken debrief gives the simulator’s times for recognition and the last required instruction detected. The 90- and 150-second practice lines draw on American Heart Association median goals for real calls; they are not measurements of physical compressions or a trainee certification. For phone calls, the simulation clock starts after the disclaimer. A report link shows the timeline and the source line behind each piece of feedback.

## Who it is for
New 911 telecommunicators and their training officers. Many meet their first cardiac arrest call live (r/911dispatchers threads, linked in `docs/research/reddit-x-evidence.md`). This line lets them practice the hard parts (a panicked caller, a patient on a bed, a speakerphone that drops) any time, for free.

## How it uses Twilio
- ConversationRelay for the whole call: speech to text, text to speech, one WebSocket.
- Interrupts are the core mechanic: when the trainee cuts in, we store `utteranceUntilInterrupt` as what the trainee actually heard.
- Turn detection, DTMF star to end, call recording on the report.
- An outbound "Ring me" call so judges do not need to dial.
- TwiML `<Say>` before `<Connect>` for the disclaimer on every call.

## How it works
The LLM only writes Teresa's words, one short line at a time, from facts the scenario state machine has released. Deterministic code decides everything that is scored: a rules-first event detector, a clock built from Twilio's own prompt times, and a protocol card where every line has a public source. Every caller line passes an advice guard and a hidden-fact guard before it is spoken.

## Results
| Metric | Result | How measured |
|---|---|---|
| Offline, fitted: 190 labelled seed calls the rules were tuned against | PASS: 1246 turns, recall 0.996, precision 0.992, false credits 0, max timer error 0.0 s | `uv run python scripts/run_evals.py --engine src` |
| Offline, blind: 20 cardiac calls nobody tuned on, run once; the last blind pack, shipped as is (D37) | **FAIL**: 236 turns, recall 0.966, precision 0.962, false credits 2, interval mismatches 1, max timer error 0.0 s. Recall and timer meet the bar; it misses on an approval credited as an order ("flat on his back on the floor is perfect"), a deferred order credited ("once we've got you set up, I'll have you get him on the floor") and one floor order missed ("You put him down on the floor now") | `uv run python scripts/run_evals.py --engine src --cases evals/blind_packs_L.jsonl` |
| Offline, fitted: 30 scripted calls through the simulator engine (typed, not phone calls; first blind run failed, D18) | PASS: recall 1.0, precision 0.977, false credits 0, max timer error 0.0 s | `uv run python scripts/harness/run_harness.py` |
| Event recall, false credits, timer error on 30 real calls from a second phone | [TBD] | `uv run python scripts/harness/run_harness.py --live --case <id>`, once per call |
| Caller first audio p50 / p95 | [TBD] | `prompt` to first `text` frame, from logs |
| Tester quote | [QUOTE, with permission] | |

## Safety
Training line only. Spoken disclaimer on every call. Any real-emergency phrase makes Teresa break character and tell the person to hang up and dial 911. The caller never gives medical advice. Every debrief ends with: "Practice feedback based on public guidance. Not a certified protocol. Your center's card wins." Scenarios are synthetic. Ring me refuses emergency numbers and short codes.

## Testing instructions
1. Call [PHONE NUMBER] from any US phone, or open [LIVE URL], enter access code [CODE] and press Ring me.
2. Answer as the dispatcher: "911, what is the address of your emergency?"
3. Press star at any time to end and hear the debrief. The report opens at [LIVE URL]/report/[id].
The line is free and open for testing until the end of judging (Feb 16, 2027).

## Built with
Python, FastAPI, Twilio ConversationRelay, [LLM PROVIDER AND MODEL], SQLite, [HOST].

## Pre-existing work
Built Dec 13, 2026 to Jan 25, 2027. No prior code. No employer material.

## Links
Repo: https://github.com/vivek-tiwari-vt/under150 (license in About). Video: [YOUTUBE URL].
