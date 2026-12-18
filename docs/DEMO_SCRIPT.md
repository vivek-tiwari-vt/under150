# Demo script (2:30)

Judges may only see the video, so open on the call itself: the clock running and the caller counting compressions. Every number on screen comes from a command listed under "Numbers" below, or from the live call itself (the clock). No number is typed in by hand.

**Path:** the browser simulator at `/practice.html` (the same session code as the phone line's `/ws/relay`, badged "Simulator, not a phone call"). Until Twilio keys are in, this is the demo. Once the phone path is live, swap in a phone on speaker for 0:00 to 1:30 and keep the simulator as the fallback.

**Rehearsal script:** speak the trainee lines of seed case `s1-good` (`evals/seed_cases.jsonl`), Teresa's call. The practice page times the call with a wall clock, so the on-screen times are whatever the take produces. Spoken at the case's own seconds, the engine lands recognition at 0:38 and instruction completion at 1:04 (`uv run pytest -q tests/test_harness.py` checks exactly those two times).

| Time | On screen | Heard |
|---|---|---|
| 0:00 to 0:10 | Cold open mid-call: "Call time" running, the Clock panel with its 1:30 and 2:30 lines, the "instructed push" pin already above the 2:30 line. | Teresa counting: "One, two... three... four, five..." Trainee: "Keep going, don't stop until the paramedics take over." |
| 0:10 to 0:22 | Title card: "Under150. A practice 911 line." Caption: "Practice lines: 90 s recognition / 150 s instructions complete. Inspired by AHA system-level goals." | Narrator: "New call-takers get one shot at this call. This is a place to practice it." |
| 0:22 to 0:35 | Back to the start of the same call: the "Before the line rings" screen, "Got it, put the call through", the ring, Answer. The "Training line. Not 911." banner stays on top of every page. | The disclaimer. Trainee: "911, what is the address of your emergency?" Teresa panics and doesn't answer. |
| 0:35 to 1:05 | The live call, clock running. Under the Clock, the "Facts still hidden" cards open as Teresa gives them up. | Trainee asks the address twice, the unit, a callback number, "Is he awake?", "Is he breathing normally?" Teresa: "He's making this snoring, gasping sound." |
| 1:05 to 1:25 | **Moment 1:** the trainee says it. The recognition chip lands above the 1:30 line. | "That's not normal breathing. This is cardiac arrest." Then "Pull him off the bed onto the floor", "Heel of your hand in the center of his chest", "Push hard and fast, count out loud with me." Teresa starts counting. |
| 1:25 to 1:40 | The End call button. The end message. | "You hung up at (the clock's time). You recognized the arrest at (time), (N) seconds inside the 1:30 practice line. All the instructions were in by (time), ... Not a certified protocol." On the phone the same lines follow "Scenario over." |
| 1:40 to 1:55 | **Moment 2:** the report page. The two times on their 0:00 to 3:00 bars; a Debrief note with its protocol line and the trainee's own words; one "I disagree" opened. | Narrator: "Code scores the call, not the model. Every note cites a card line and the moment you said it." |
| 1:55 to 2:10 | **Moment 3, Drill the miss:** a second, slower take's report, "Retry this moment". The drill opens on the caller's gasping line; the trainee calls the arrest; the drill clock with "First try" beside it. | Narrator: "Missed it? Retry just that moment, on the same engine and the same clock." The before and after times are whatever the two takes produce. |
| 2:10 to 2:22 | The number tables below, 3 s each: run_evals, the harness, the re-score audit. | Narrator: "The language model only writes the caller's lines. Rules find the steps, a clock times them, and every stored call re-scores the same." |
| 2:22 to 2:30 | The landing page, "Take a practice call". | "Free and open source. Practice tonight." |

Drill rehearsal: a late take is seed case `s1-slow` (recognition at 1:52 in `evals/seed_cases.jsonl`). On camera, show whatever the takes produce; no saved command measures a drill take (TBD).

Cuts if long: drop Moment 3 to its drill clock; drop 0:10 to 0:22 to one caption over the call; shorten 0:35 to 1:05 to the breathing question and answer.

## Numbers (run before recording; paste the output, not these lines, if they differ; re-run Dec 15, 2026 UTC on main d324ea5)

| Shown at | Command | Output on Dec 15, 2026 |
|---|---|---|
| 2:10 | `uv run python scripts/run_evals.py --engine src` | **PASS**: 93 calls, 439 trainee turns, recall 0.998, precision 0.989, false credits 0, pack false credits 0, interval mismatches 0, max timer error 0.0 s |
| 2:13 | `uv run python scripts/harness/run_harness.py` (writes `docs/HARNESS.md`) | **PASS**, fitted (first blind run FAILED, D18): 30 scripted calls, 318 turns through the simulator engine, recall 1.0, precision 0.977, false credits 0, pack false credits 0, interval mismatches 0, max timer error 0.0 s; cardiac recognition in 1:30 on 5 of 12 (good 4 of 4, slow 1 of 4, missed 0 of 4); median engine turn 0.5 ms |
| 2:16 | `uv run python scripts/rescore_evals.py` | 231 of 231 scripted calls re-score identically (events, rule ids, clock) |
| 1:25 | `uv run pytest -q tests/test_harness.py` | 0:38 and 1:04 for `s1-good` through the simulator engine |

Say out loud, or caption, what the harness numbers are: typed scripts through the simulator engine, not real phone calls. Do not call them "real calls" until the phone part of #19 has run.

## Backup order
1. Browser simulator on the live page (today's main path).
2. "Call from browser" on `/practice.html` (Voice JavaScript SDK, the same TwiML and relay as a phone call), or Ring me or a phone on speaker, once a first real call has worked (`docs/FIRST_CALL.md`; all built and tested offline, no live call yet).
3. The recorded video.
