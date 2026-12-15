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
New 911 telecommunicators and their training officers. Trainees mostly meet their first cardiac arrest call live. This line lets them practice the hard parts (a panicked caller, a patient on a bed, a speakerphone that drops) any time, for free.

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
| Event recall on 30 real harness calls | [TBD] | `scripts/run_evals.py --cases evals/harness_calls.jsonl` |
| False credits | [TBD] | same |
| Timer error | [TBD] | same |
| Caller first audio p50 / p95 | [TBD] | `prompt` to first `text` frame, from logs |
| Tester quote | [QUOTE, with permission] | |

## Safety
Training line only. Spoken disclaimer on every call. Any real-emergency phrase makes Teresa break character and tell the person to hang up and dial 911. The caller never gives medical advice. The debrief says it is practice feedback from a public outline, not a certified protocol. Scenarios are synthetic. Ring me refuses emergency numbers and short codes.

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
