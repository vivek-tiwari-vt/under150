# Under150: take the call

[![CI](https://github.com/vivek-tiwari-vt/under150/actions/workflows/ci.yml/badge.svg)](https://github.com/vivek-tiwari-vt/under150/actions/workflows/ci.yml)

**A practice 911 line where AI callers hide the truth until you ask the right question.**
Twilio Voice AI Hackathon (Devpost), Track 2: Voice-First NPC. Built on Twilio ConversationRelay.

**What it is:** a practice line for new 911 call-takers. The trainee answers a call from a frightened AI caller and works it like a real one: get the address, ask the right questions, give instructions. Each caller holds back key facts (an apartment number, that the "breathing" is really gasping) and only says them when the trainee asks the right question. When the call ends, deterministic code, not the AI, scores the call and quotes the guideline line behind every comment.

**Practice library: 16 synthetic calls across 6 call types** (`ls data/scenarios/*.json | wc -l`). Three of them are cardiac calls with a scripted curveball (simulator only, D22).

| Call type | Practice calls | What the trainee practices |
|---|---|---|
| Cardiac arrest (scored core) | Gasping father on a bed; caller alone on a speakerphone; neighbor who insists "he's breathing". Curveballs: a wife who won't calm down, a call that drops mid-question, a neighbor who takes the phone | Practice lines: recognition under 90 s and detection of all required instructions under 150 s (inspired by AHA T-CPR system goals) |
| Choking | Coworker gone quiet at a diner; mother who coughs, then goes silent | Tell a mild obstruction from a severe one; re-check when things change |
| Stroke | Husband who woke up slurring; roommate who says "she's just tired" | Get the last-known-well time, not the time it was noticed; face, arm, speech |
| Overdose | Roommate with gurgling breathing and a naloxone kit; brother slumped in a parked car | Breathing checks, naloxone, and when it becomes a CPR call |
| Structure fire | Kitchen fire with a grandfather upstairs; caller trapped in a smoky bedroom | Get people out, keep them out, close doors, stay on the line |
| Domestic violence | Caller whispering from a locked bathroom; neighbor hearing a fight through the wall | Safe-to-talk checks, weapons, where the suspect is, caller safety |

Cardiac arrest calls are scored against the two AHA times. The other call types end with a call-review checklist weighted by the APCO/NENA sample call-taking forms, shown as practice and not scored: on the last fresh blind test the checklist rules still ticked lines the trainee never asked (`docs/DECISIONS.md` D17). A new practice call is one JSON file in `data/scenarios/`, checked by `tests/test_call_types.py`.

## What you can do with it
| Feature | Where | Status |
|---|---|---|
| Practice call in the browser, typed or spoken, on the real engine | `/practice.html` | Works (simulator, badged "Simulator, not a phone call") |
| Drill the miss: retry a call from the moment it slipped, with before and after times | "Retry this moment" on a report, `/drill.html` | Works, simulator only (D21) |
| Caller curveballs: hard to calm, dropped call, bystander | Scenarios `s4` to `s6` | Works, simulator only (D22) |
| Trainer view: on-time shares, most missed card lines, weakest trap per trainee, each number shown next to its SQL | `/trainer`, behind the access code | Works (D24 for the gate) |
| Your center's card: upload a CSV, confirm the line mapping, score practice calls against it | `POST /api/cards`, `card_id` on a practice call | Works; drills of those calls cite the same card |
| Re-score audit: replay every stored call and check it scores the same | `uv run python scripts/rescore_evals.py` | Works (D25) |
| Dial in, Ring me, call from the browser (ConversationRelay, Voice JavaScript SDK) | `/twiml/voice`, `/api/ring-me`, `/api/voice-token` | Built and tested offline. **TBD:** no live call yet |
| Spanish-speaking caller | | Not built: the safety checks are English-only (D23) |

**Training line only.** Every caller is fictional, every scenario is synthetic, the line never acts as 911 and the caller never gives medical advice. See the Safety Law in `docs/SAFETY.md`.

**Evidence rating: SUPPORTED** (Reddit check, Dec 13). Four r/911dispatchers threads on trainee fear, sign-off pressure and CPR calls; links in `docs/research/reddit-x-evidence.md`. Not yet shown: that trainees or trainers would use a phone simulator. Talk to 2 or 3 people with dispatch or EMS background (Phase 5).

## Screens
Captured from synthetic simulator calls on a local server.

![A typed practice cardiac call in the simulator, from the first line to the report: the call clock runs and each right question pins to it. The caller dodges the first address ask, so it pins gray as not given yet, and turns green when a later ask gets the address. The report then opens with its result line, both times and the debrief](docs/media/practice-call.webp)

| | |
|---|---|
| ![Landing page: the 0:00 to 3:00 call clock with the 1:30 and 2:30 practice lines, and Take a practice call](docs/media/landing.webp) | ![The practice console mid-call: caller card, transcript, and the clock with the dodged address ask pinned gray as not given yet, and conscious and breathing pinned green at their seconds](docs/media/console.webp) |
| ![Report: a result line (both practice lines met, one missed card line), recognition at 0:17 and required instructions at 0:24 on the call clock, and a Retry this moment offer for the missed apartment line](docs/media/report.webp) | ![Report debrief: each note quotes the protocol card line it is checked against and what the trainee said, next to the facts the caller held back](docs/media/report-citations.webp) |
| ![Drill one moment: the call picks up where the apartment number was missed, and the trainee asks for it 3 seconds after the cue](docs/media/drill.webp) | ![Trainer view: cardiac simulator calls on time against 1:30 and 2:30, and the most missed card lines](docs/media/trainer.webp) |
| ![Card upload: a fictional center card mapped line by line to the checks the rules listen for, with the full wording of each picked line under its dropdown](docs/media/card-map.webp) | <img src="docs/media/landing-phone.webp" width="180" alt="Landing page on a phone at 375 px"> <img src="docs/media/console-phone.webp" width="180" alt="Practice console on a phone at 375 px, mid-call, with the status strip above the input: last pin, and the address asked but not given yet"> |

## Start in 3 commands
```bash
uv sync
uv run pytest -q                                   # the whole suite
uv run python scripts/run_evals.py --engine src    # release gate for the detector and the clock, exits 1 below the bar
```
Then copy `.env.example` to `.env` and fill it in: an upgraded Twilio account with the AI/ML addendum accepted, a voice number, an LLM key and a public `https://` host (`docs/FIRST_CALL.md` walks through it). Without them the browser simulator (`/practice.html`) still runs the whole engine.

## What is inside
| Path | What |
|---|---|
| `docs/SAFETY.md` | The Safety Law and the three design laws, each with the code and test that enforce it |
| `docs/HACKATHON_GUIDE.md` | Dates (Chicago + PT), credits step by step, costs, prizes and odds, judging, checklist, gotchas, corrected facts |
| `docs/PRD.md`, `GLOSSARY.md`, `FEATURE_MAP.md` | Problem, evidence, US1 to US13, non-goals, metrics; terms to code names; features to scores |
| `docs/ARCHITECTURE.md`, `API_CONTRACT.md` | Mermaid diagrams, components, failure modes, trust pyramid; every route and WebSocket frame |
| `docs/ROADMAP.md`, `DECISIONS.md`, `EVALS.md`, `RISKS.md` | Phases with executable acceptance; D1 to D26 with measured numbers; release bar; risks |
| `docs/AUTHORING.md` | Writing your own scenario file, checked by `scripts/check_scenario.py` against the Safety Law |
| `docs/SPONSOR_TECH.md` | Every Twilio fact marked verified, cited or unverified, with code snippets |
| `docs/DEMO_SCRIPT.md`, `docs/presentation/` | Timed demo, 10-slide deck (built and validated), slides with notes, video shot list, write-up draft |
| `data/` | `protocol_card.csv` (cardiac card, L1 to L12), `cards/` (5 scenario-pack cards: choking, stroke, overdose, structure fire, domestic violence, each line with its source), `qa_forms.csv` (APCO/NENA sample-form items and weights), 16 synthetic scenarios |
| `evals/` | `seed_cases.jsonl` (labelled calls, some with the caller's line before each turn), `curveball_cases.jsonl`, citation queries, a fictional alternate card |
| `scripts/bench/` | Detector, turn latency and citation spikes; signature cross-check |
| `scripts/run_evals.py` | Release gate, exits 1 below the bar |
| `scripts/harness/bot_twiml.py` | Trainee bot script generator for the Phase 4 harness |
| `scripts/rescore_evals.py` | Re-score audit over every scripted call, exits 1 on any difference |
| `scripts/harness/run_harness.py` | Offline harness: 30 scripted calls (`evals/harness_scripts.jsonl`) through the simulator engine, writes `docs/HARNESS.md` |
| `src/under150/` | `domain/` (pure: detector, clock, scenario state machine, session, debrief, citations, safety guards), `adapters/` (Twilio, LLM caller), `store/` (SQLite), `api/` (FastAPI routes, simulator). The ConversationRelay socket (`/ws/relay`) is built and tested offline; no live call yet |
| `web/` | Landing page with Ring me, the practice call (simulator, and a real call from the browser with the Voice JavaScript SDK, not yet tried live), the report page, the drill page, the card upload (with a fictional example card), the trainer view (with a preview for visitors without a code) |
| `tests/` | One file per user story plus the safety, detector-pack, store and API tests |

## Eval numbers
Run them yourself; each line is the command and what it printed on Dec 15, 2026 (UTC).

| Command | Result |
|---|---|
| `uv run pytest -q` | All pass; the count changes as tests are added, so CI runs it on every push (badge at the top) |
| `uv run python scripts/run_evals.py --engine src` | **PASS**, fitted: 189 calls, 1244 trainee turns, recall 0.996, precision 0.992, false credits 0, pack false credits 0, interval mismatches 0, max timer error 0.0 s |
| `uv run python scripts/run_evals.py --engine src --cases evals/blind_packs_L.jsonl` | **FAIL**, blind (one run, nothing tuned on it, D37; the last blind pack): 20 cardiac calls, 236 turns, recall 0.966, precision 0.962, false credits 2, pack false credits 0, interval mismatches 1, max timer error 0.0 s |
| `uv run python scripts/harness/run_harness.py` (table in `docs/HARNESS.md`) | **PASS**, fitted (first blind run FAILED, D18): 30 scripted calls, 318 turns through the simulator engine, recall 1.0, precision 0.977, false credits 0, pack false credits 0, interval mismatches 0, max timer error 0.0 s; cardiac recognition in 1:30 on 5 of 12 (good 4 of 4, slow 1 of 4, missed 0 of 4); median engine turn 0.5 ms. Typed scripts, not phone calls: no speech-to-text, LLM or voice |
| `uv run python scripts/rescore_evals.py` | 188 of 188 scripted calls (153 seed, 30 harness, 5 curveball) placed through the simulator re-score identically: same events, same rule ids, same clock |
| `uv run python scripts/harness/run_harness.py --live --case s1-good` | Not run yet (TBD): one real call from a second Twilio number (`HARNESS_FROM_NUMBER`) to the line, then its report scored. `--dry-run` prints the plan without credentials; missing settings exit 2 |
| `uv run python scripts/run_evals.py --engine spike` | **PASS**: 19 calls, 155 turns, recall 0.966, precision 1.0 on the calls the old bench strategies were built for (64 pack calls, 83 calls with caller lines, 5 opening-complaint labels and 23 training calls skipped) |

The seed set is fitted: its training and old blind-set turns were added after the rules were fixed against them, so its PASS is a floor check, not proof. The number that counts is the blind row: the one run on the newest blind pack, written by a fresh agent that never saw the rules, logged in `docs/DECISIONS.md` D37. It fails the bar: recall and timer meet it, two false floor credits and one missed floor order do not. The other call types are a different story: their pack checklists stay unscored because the rules missed the bar on their last blind set (D17). The harness scripts (set D, labels not adjudicated) failed their first run on one lost first-compression time and one wrong callback tick on an overdose call, and are fitted now (D18). The real test is 30 harness calls placed from a second phone (#19's phone part, not run: no Twilio keys yet).

**Not measured:** real ConversationRelay latency, STT accuracy on trainee speech, LLM time to first token.

## NOT VERIFIED
- Drills and curveballs run in the browser simulator only; the phone line never picks a curveball scenario.
- Outbound calls (Ring me) and browser calls (Voice JavaScript SDK) with ConversationRelay: built, not yet tried on a live call. Steps in `docs/FIRST_CALL.md`.
- Whether ElevenLabs or Deepgram add charges on top of $0.07/min.
- Which ElevenLabs voices are offered for the caller.
- Whether turn-state timing can stamp events more precisely than `prompt` arrival (D4).
- Exact live frame shapes: the first real call saves `setup`, `prompt`, `interrupt`, `dtmf` with `RELAY_CAPTURE_DIR` (`docs/FIRST_CALL.md`); `tests/fixtures/live_samples/` is still empty.
- Protocol card wording: based on public AHA measures and cited studies, not reviewed by a dispatcher. Not a certified protocol.
- Scenario-pack cards (D11): every line cites a public page that was opened and read (D11, D17). Pack checklists are **not scored**: the rules missed the bar on the last blind set (D17).

## Content note
The practice calls depict simulated emergencies: cardiac arrest, choking, stroke, overdose, fire and domestic violence. No real calls, patients, addresses or audio are used. Keep the YouTube description note: "Simulated cardiac arrest call for 911 training."
