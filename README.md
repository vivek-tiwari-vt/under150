# Under150: Claude Code starter pack

**Twilio Voice AI Hackathon (Devpost), Track 2: Voice-First NPC.** Deadline **Mon Jan 25, 2027, 5:00 PM PT = 7:00 PM Chicago**. Our submit target: Mon Jan 25, 12:00 PM Chicago.

**What it is:** a practice phone line for new 911 call-takers. The trainee dials a number and takes a realistic cardiac arrest call from Teresa, an AI caller whose father has collapsed. The trainee is the dispatcher. Deterministic code times the two American Heart Association targets (recognize the arrest in under 90 seconds, first compression in under 150 seconds) and the debrief quotes the protocol card line behind each piece of feedback.

**Training line only.** Teresa is fictional, every scenario is synthetic, the line never acts as 911 and the caller never gives medical advice. See the Safety Law in `docs/SAFETY.md`.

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
| `.claude/skills/` | Harness skills plus `twilio-conversationrelay` and `training-line-safety` |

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
The demo depicts a simulated cardiac arrest call. No real calls, patients, addresses or audio are used. Keep the YouTube description note: "Simulated cardiac arrest call for 911 training."
