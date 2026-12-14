# Demo script (2:30)

Judges may only see the video, so open on the call itself: the clock running and the caller counting compressions. Every number on screen comes from a command listed under "Numbers" below, or from the live call itself (the clock). No number is typed in by hand.

**Path:** the browser simulator at `/practice.html` (the same session code as the phone line's `/ws/relay`, badged "Simulator, not a phone call"). Until Twilio keys are in, this is the demo. Once the phone path is live, swap in a phone on speaker for 0:00 to 1:30 and keep the simulator as the fallback.

**Rehearsal script:** speak the trainee lines of seed case `s1-good` (`evals/seed_cases.jsonl`), Teresa's call. The practice page times the call with a wall clock, so the on-screen times are whatever the take produces. Spoken at the case's own seconds, the engine lands recognition at 0:38 and the first compression at 1:04 (`uv run pytest -q tests/test_harness.py` checks exactly those two times).

| Time | On screen | Heard |
|---|---|---|
| 0:00 to 0:10 | Cold open mid-call: the call timer running, the clock column with its 1:30 and 2:30 lines, the "instructed push" chip already above the 2:30 line. | Teresa counting: "One, two... three... four, five..." Trainee: "Keep going, don't stop until the paramedics take over." |
| 0:10 to 0:22 | Title card: "Under150. A practice 911 line." Caption: "AHA telephone CPR targets: recognize the arrest in 90 s, first compression in 150 s." | Narrator: "New call-takers get one shot at this call. This is a place to practice it." |
| 0:22 to 0:35 | Back to the start of the same call. Red banner: "Training line. Not 911." | The disclaimer. Trainee: "911, what is the address of your emergency?" Teresa panics and doesn't answer. |
| 0:35 to 1:05 | The live call, clock running. Released facts appear in the side panel as Teresa gives them up. | Trainee asks the address twice, the unit, a callback number, "Is he awake?", "Is he breathing normally?" Teresa: "He's making this snoring, gasping sound." |
| 1:05 to 1:25 | **Moment 1:** the trainee says it. The recognition chip lands above the 1:30 line. | "That's not normal breathing. This is cardiac arrest." Then "Pull him off the bed onto the floor", "Heel of your hand in the center of his chest", "Push hard and fast, count out loud with me." Teresa starts counting. |
| 1:25 to 1:40 | The End button. The spoken debrief text. | "Scenario over. Recognition at (the clock's time), target 1:30. First compression at (time), target 2:30. ... Not a certified protocol." |
| 1:40 to 2:05 | **Moment 2:** the report page. The timeline ticks land in call order; scrub to 0:31; a feedback card with "Protocol line L12" and the trainee's own words; one "I disagree" opened. | Narrator: "Code scores the call, not the model. Every note cites a card line and the moment you said it. Disagree, and it becomes a test case." |
| 2:05 to 2:22 | The two tables below, 4 s each: run_evals and the harness. | Narrator: "The language model only writes the caller's lines. Rules find the steps and a clock times them, and a release gate checks both before a change ships." |
| 2:22 to 2:30 | The landing page, "Take a practice call". | "Free and open source. Practice tonight." |

Cuts if long: drop 0:10 to 0:22 to one caption over the call; shorten 0:35 to 1:05 to the breathing question and answer.

## Numbers (run before recording; paste the output, not these lines, if they differ)

| Shown at | Command | Output on Dec 14, 2026 (re-run after the browser call and audit: unchanged) |
|---|---|---|
| 2:05 | `uv run python scripts/run_evals.py --engine src` | **PASS**: 66 calls, 367 trainee turns, recall 0.997, precision 0.997, false credits 0, pack false credits 0, interval mismatches 0, max timer error 0.0 s |
| 2:09 | `uv run python scripts/harness/run_harness.py` (writes `docs/HARNESS.md`) | **PASS**, fitted (first blind run FAILED, D18): 30 scripted calls, 318 turns through the simulator engine, recall 1.0, precision 0.996, false credits 0, pack false credits 0, interval mismatches 0, max timer error 0.0 s; cardiac recognition in 1:30 on 5 of 12 (good 4 of 4, slow 1 of 4, missed 0 of 4); median engine turn 0.5 ms |
| 1:25 | `uv run pytest -q tests/test_harness.py` | 0:38 and 1:04 for `s1-good` through the simulator engine |

Say out loud, or caption, what the harness numbers are: typed scripts through the simulator engine, not real phone calls. Do not call them "real calls" until the phone part of #19 has run.

## Backup order
1. Browser simulator on the live page (today's main path).
2. "Call from browser" on `/practice.html` (Voice JavaScript SDK, the same TwiML and relay as a phone call), or Ring me or a phone on speaker, once a first real call has worked (`docs/FIRST_CALL.md`; all built and tested offline, no live call yet).
3. The recorded video.
