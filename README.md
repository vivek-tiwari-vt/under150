# Under150: take the call

**A practice 911 line where AI callers hide the truth until you ask the right question.**
Twilio Voice AI Hackathon (Devpost), Track 2: Voice-First NPC. Built on Twilio ConversationRelay.

**What it is:** a practice line for new 911 call-takers. The trainee answers a call from a frightened AI caller and works it like a real one: get the address, ask the right questions, give instructions. Each caller holds back key facts (an apartment number, that the "breathing" is really gasping) and only says them when the trainee asks the right question. When the call ends, deterministic code, not the AI, scores the call and quotes the guideline line behind every comment.

**Practice library: 13 synthetic calls across 6 call types, with more being added.**

| Call type | Practice calls | What the trainee is practising |
|---|---|---|
| Cardiac arrest (scored core) | Gasping father on a bed; caller alone on a speakerphone; neighbor who insists "he's breathing" | Recognize the arrest in under 90 s, first compression in under 150 s (AHA T-CPR targets) |
| Choking | Coworker gone quiet at a diner; mother who coughs, then goes silent | Tell a mild obstruction from a severe one; re-check when things change |
| Stroke | Husband who woke up slurring; roommate who says "she's just tired" | Get the last-known-well time, not the time it was noticed; face, arm, speech |
| Overdose | Roommate with gurgling breathing and a naloxone kit; brother slumped in a parked car | Breathing checks, naloxone, and when it becomes a CPR call |
| Structure fire | Kitchen fire with a grandfather upstairs; caller trapped in a smoky bedroom | Get people out, keep them out, close doors, stay on the line |
| Domestic violence | Caller whispering from a locked bathroom; neighbor hearing a fight through the wall | Safe-to-talk checks, weapons, where the suspect is, caller safety |

Cardiac arrest calls are scored against the two AHA times. The other call types end with a call-review checklist weighted by the APCO/NENA sample call-taking forms. Scoring for those comes once each has labelled eval calls. A new practice call is one JSON file in `data/scenarios/`, checked by `tests/test_call_types.py`.

**Training line only.** Every caller is fictional, every scenario is synthetic, the line never acts as 911 and the caller never gives medical advice. See the Safety Law in `docs/SAFETY.md`.

**Evidence rating: SUPPORTED** (Reddit check, Dec 13). Four r/911dispatchers threads on trainee fear, sign-off pressure and CPR calls; links in `docs/research/reddit-x-evidence.md`. Not yet shown: that trainees or trainers would use a phone simulator. Talk to 2 or 3 people with dispatch or EMS background (Phase 5).

## Start in 3 commands
```bash
uv sync
uv run pytest -q                                    # 130 pass, 29 red stubs waiting for the build
uv run python scripts/run_evals.py --engine spike   # PASS on the 15-call seed set
```
Then copy `.env.example` to `.env` and fill it in: an upgraded Twilio account with the AI/ML addendum accepted, a voice number, an LLM key and a public `https://` host.

## What is inside
| Path | What |
|---|---|
| `docs/SAFETY.md` | The Safety Law and the three design laws, each with the code and test that enforce it |
| `docs/HACKATHON_GUIDE.md` | Dates (Chicago + PT), credits step by step, costs, prizes and odds, judging, checklist, gotchas, corrected facts |
| `docs/PRD.md`, `GLOSSARY.md`, `FEATURE_MAP.md` | Problem, evidence, US1 to US11, non-goals, metrics; terms to code names; features to scores |
| `docs/ARCHITECTURE.md`, `API_CONTRACT.md` | Mermaid diagrams, components, failure modes, trust pyramid; every route and WebSocket frame |
| `docs/ROADMAP.md`, `DECISIONS.md`, `EVALS.md`, `RISKS.md` | Phases with executable acceptance; D1 to D10 with measured numbers; release bar; risks |
| `docs/SPONSOR_TECH.md` | Every Twilio fact marked verified, cited or unverified, with code snippets |
| `docs/DEMO_SCRIPT.md`, `docs/presentation/` | Timed demo, 10-slide deck (built and validated), slides with notes, video shot list, write-up draft |
| `data/` | `protocol_card.csv` (cardiac card, L1 to L12), `cards/` (5 scenario-pack cards: choking, stroke, overdose, structure fire, domestic violence), `qa_forms.csv` (APCO/NENA sample-form items and weights), 13 synthetic scenarios |
| `evals/` | 15 labelled calls (133 trainee turns), citation queries, a fictional alternate card |
| `scripts/bench/` | Detector, turn latency and citation spikes; signature cross-check |
| `scripts/run_evals.py` | Release gate, exits 1 below the bar |
| `scripts/harness/bot_twiml.py` | Trainee bot script generator for the Phase 4 harness |
| `src/under150/` | Real: models, clock, safety guards, protocol card, identity hash, Twilio signature, relay frames, TwiML. Stubs: detector, scenario step, session, debrief, LLM caller, store, routes |
| `web/` | Report and Ring me page stubs |
| `tests/` | 11 green test files for the real pieces (incl. `test_call_types.py` and `test_qa_review.py`), 11 red files (one per user story) |

## Benchmarks
**Ran** in this sandbox on Sun Dec 13, 2026 (Linux x86_64, 4 CPUs, Python 3.13.18; details in `docs/DECISIONS.md`):

| Spike | Result | Decision |
|---|---|---|
| `spike_detector.py` (133 seed turns) | keyword: recall 0.934, 14 false credits; fuzzy: 0.702, 15; regex: 0.975, 0; **hybrid: 1.000, 0 false credits, 0 interval mismatches**, median 20.3 µs per turn | D2: rules first, hybrid |
| `spike_turn_latency.py` (n=29, simulated model: 450 ms to first token) | first frame: batch 915.2 ms, stream 451.3 ms, **filler then stream 0.5 ms** | D3: filler line, then guarded sentences |
| `spike_citation.py` (12 topics) | default card 12/12 for all three; alternate card token set 8/11, TF-IDF 9/11, **BM25 10/11**; none abstains on the uncovered topic | D5 |
| `check_signature_vs_sdk.py` | **400/400** agree with twilio-python 9.14.0 | Our signature check is safe to use |

The seed set and the rules share an author, so 1.000 is a floor check, not proof. The real test is 30 harness calls in Phase 4 (TBD).

**Cited, not measured:** AHA targets 90 s and 150 s; Resuscitation 2022 (2,574 arrests): median 213 s to first compression, 0.8% lower survival odds per second; Twilio voice prices (Dec 13). **Not measured:** real ConversationRelay latency, STT accuracy on trainee speech, LLM time to first token.

## NOT VERIFIED
- Outbound calls (Ring me) with ConversationRelay: not stated on the overview page. Test in Phase 3.
- Whether ElevenLabs or Deepgram add charges on top of $0.07/min.
- Which ElevenLabs voices are offered for the caller.
- Whether turn-state timing can stamp events more precisely than `prompt` arrival (D4).
- Exact live frame shapes: capture `setup`, `prompt`, `interrupt`, `dtmf` into `tests/fixtures/live_samples/` in Phase 0.
- Protocol card wording: based on public AHA measures and cited studies, not reviewed by a dispatcher. Not a certified protocol.
- Scenario-pack cards (D11): lines marked UNVERIFIED in `data/cards/*.csv` (choking CH3, stroke ST6, overdose OD7) come from search results, not a read primary page. Pack events are **not scored** yet: no detector rules or labelled eval turns.

## Content note
The practice calls depict simulated emergencies: cardiac arrest, choking, stroke, overdose, fire and domestic violence. No real calls, patients, addresses or audio are used. Keep the YouTube description note: "Simulated cardiac arrest call for 911 training."
