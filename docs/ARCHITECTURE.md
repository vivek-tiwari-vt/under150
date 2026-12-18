# Architecture: Under150

## 1. Components
```mermaid
flowchart LR
    T[Trainee phone] -->|dials| N[Twilio training number]
    RM[Ring me page] -->|POST /api/ring-me| API
    BC[Call from browser, Voice JS SDK] -->|POST /api/voice-token, then TwiML App| N
    API -->|Calls API, outbound| N
    N -->|POST /twiml/voice, signed| API[FastAPI app]
    API -->|TwiML: Say disclaimer, Connect ConversationRelay| N
    N --> CR[ConversationRelay: Deepgram STT, ElevenLabs TTS, turn detection]
    CR <-->|wss /ws/relay: setup, prompt, interrupt, dtmf / text, end| WS[Relay socket handler]
    WS --> SAFE[safety.py: break character, line guards]
    WS --> SES[session.py]
    SES --> DET[detector.py: rules first]
    SES --> SM[scenario.py: hidden truth]
    SES --> CLK[clock.py: AHA times]
    WS --> LLM[LLM adapter: caller words only]
    LLM --> SAFE
    SES --> DB[(SQLite: calls, utterances, events, feedback)]
    N -->|Connect action: HandoffData| API
    API --> DEB[debrief.py + protocol card]
    DEB -->|Say debrief, Hangup| N
    DB --> WEB[Web report and simulator]
    N --> REC[Call recording]
    REC -->|proxied| WEB
```

| Component | File | Pure? | Notes |
|---|---|---|---|
| FastAPI app | `src/under150/api/app.py` | no | Routes: TwiML webhooks, the relay socket, simulator, reports, cards, trainer view. Validates signatures and the access code; security headers on every response |
| Simulator sessions | `src/under150/api/sim.py` | no | Live browser practice calls in memory (`SimCall`), capped and dropped when idle |
| Twilio signature | `src/under150/adapters/twilio/signature.py` | yes (HMAC only) | Matched twilio-python 9.14.0 on 400/400 cases (D8) |
| Relay frames | `src/under150/adapters/twilio/relay.py` | no | Pydantic models for the frame fields; builders for `text`, `play`, `end`; `serve`, the `/ws/relay` loop |
| TwiML | `src/under150/adapters/twilio/twiml.py` | yes | Disclaimer before Connect; no Dial ever |
| Outbound voice | `src/under150/adapters/twilio/voice.py` | no | `TwilioVoice`: Ring me calls and the recording stream |
| Browser call token | `src/under150/adapters/twilio/access_token.py` | yes | `voice_token`: a Voice access token built with the standard library (D20) |
| SMS | `src/under150/adapters/twilio/messaging.py` | no | Scorecard text; off unless `SMS_ENABLED=true` (A2P registration, D7) |
| LLM caller | `src/under150/adapters/llm/caller.py` | no | `caller_reply`: guarded sentences (a filler noise first only when the LLM is slow, D38), or the scripted line. Writes the caller's words inside released facts only |
| Models | `src/under150/domain/models.py` | yes | Validators enforce Law 1 and synthetic-only |
| Clock | `src/under150/domain/clock.py` | yes | AHA intervals from events |
| Safety | `src/under150/domain/safety.py` | yes | Fixed copy, break-character detection, caller-line guards, ring target check |
| Protocol card | `src/under150/domain/protocol.py` | yes | Loads and validates cards |
| Identity | `src/under150/domain/identity.py` | yes | HMAC of the phone number |
| Detector | `src/under150/domain/detector.py` | yes | Rules first (`detect`), echo and negation filters, `_stt_fix` |
| Scenario engine | `src/under150/domain/scenario.py` | yes | `load_scenario`, `step`: releases facts, panic, curveballs |
| Scripted caller | `src/under150/domain/caller_script.py` | yes | Fillers, scripted lines and counting when the LLM is off or fails |
| Session | `src/under150/domain/session.py` | yes | `CallSession`: one call's turns, events, guards. Time is passed in, never read |
| Debrief | `src/under150/domain/debrief.py` | yes | Feedback items that cite the card; the spoken debrief |
| Drill | `src/under150/domain/drill.py` | yes | Replay to the cue of a missed or late step (D21) |
| QA review | `src/under150/domain/qa.py` | yes | Weighted sample-form review (D15) |
| Citations | `src/under150/domain/citations.py` | yes | BM25 suggestions that map an uploaded card's lines to events |
| Scenario pick | `src/under150/domain/pick.py` | yes | `pick_scenario`: rotation, or the trainee's weakest trap |
| Authoring check | `src/under150/domain/authoring.py` | yes | `check_scenario`, behind `scripts/check_scenario.py` |
| Store | `src/under150/store/repo.py` | no | SQLite schema and queries |
| Re-score audit | `src/under150/store/rescore.py` | no | Replays stored calls and compares events and times (D25) |
| Web | `web/` | n/a | Plain HTML and JS: landing, practice (simulator and call from browser), report, drill, cards, trainer view |

## 2. Data model
```mermaid
erDiagram
    TRAINEE ||--o{ CALL : makes
    CALL ||--o{ UTTERANCE : has
    CALL ||--o{ EVENT : has
    CALL ||--o{ FEEDBACK : gets
    EVENT ||--o{ CONTEST : "may be contested"
    PROTOCOL_CARD ||--o{ PROTOCOL_LINE : has
    PROTOCOL_LINE ||--o{ FEEDBACK : "is quoted by"
    TRAINEE {
      text id PK "t_ + hmac(SERVER_SALT, phone)[:20]"
      datetime first_seen
    }
    CALL {
      text id PK
      text trainee_id FK
      text call_sid
      text scenario_id
      text kind "dial_in, ring_me, browser, harness, simulator, drill"
      int recognition_ms "nullable"
      int first_compression_ms "nullable"
      text end_reason "trainee_ended, hangup, break_character, max_duration, failed, no_speech"
      text recording_sid "nullable"
    }
    UTTERANCE {
      int id PK
      text call_id FK
      text speaker "trainee, caller, system"
      int t_ms
      text text
      text heard_text "caller only, after interrupt"
      text guard_hit "unused (always null): guard hits go to tmp/guard.log"
    }
    EVENT {
      int id PK
      text call_id FK
      text type "EventType"
      int t_ms
      text utterance
      text detector "rule, llm, manual"
      text rule_id
    }
    FEEDBACK {
      int id PK
      text call_id FK
      text kind "met, late, missed, note"
      text protocol_line_id
      text quoted_line
      int evidence_t_ms
      text trap "nullable"
    }
    RATE_HIT {
      text key "hmac(SERVER_SALT, access code or client IP)[:32], never raw"
      real t "unix seconds; rows older than 10 minutes are deleted"
    }
    CONTEST {
      int id PK
      text call_id FK
      int event_index
      text note
      datetime at
    }
    PROTOCOL_CARD {
      text id PK
      text name
      bool mapping_confirmed
    }
    PROTOCOL_LINE {
      text card_id FK
      text line_id "L1..Ln"
      text text
      text event "confirmed mapping"
    }
```
Not drawn: `drills` (a drill's parent call and step), `call_cards` (the uploaded card a call was scored on), `protocol_cards` and `card_lines`, `call_picks` (the weakest trap a phone call was picked to test, US10) and `rate_hits`.

Phone numbers are never stored. The raw `from` lives in memory for the call only. Recordings stay in Twilio and are streamed to the report through our server with our credentials.

## 3. Key flow: one turn, then the debrief
```mermaid
sequenceDiagram
    participant J as Trainee
    participant TW as Twilio + ConversationRelay
    participant S as Relay socket
    participant SES as session (pure)
    participant L as LLM
    J->>TW: dials the training number
    TW->>S: POST /twiml/voice (signed)
    S-->>TW: Say disclaimer, Connect ConversationRelay
    TW->>S: wss handshake (X-Twilio-Signature), setup frame = t0
    J->>TW: "Is he breathing normally?"
    TW->>S: prompt {voicePrompt} at t=31.4 s
    S->>SES: on_prompt(text, 31400)
    SES->>SES: safety check, detect events, scenario.step
    SES-->>S: speak, released facts [breathing], panic 2
    S-->>TW: text "Okay, okay," (filler, at once)
    S->>L: caller prompt with released facts only
    L-->>S: tokens
    S->>SES: accept_caller_line (advice guard, leak guard)
    S-->>TW: text tokens (stream), last=true
    TW-->>J: "He's making this snoring, gasping sound"
    J->>TW: talks over the caller
    TW->>S: interrupt {utteranceUntilInterrupt}
    S->>SES: on_interrupt (heard_text)
    J->>TW: presses star
    TW->>S: dtmf "*"
    S-->>TW: end {handoffData: trainee_ended}
    TW->>S: POST /twiml/after (HandoffData)
    S-->>TW: Say debrief (two times, two misses or notes, not a certified protocol), Hangup
```

## 4. Failure modes
| Failure | What the trainee hears or sees | Code path |
|---|---|---|
| Bad or missing signature | Call fails / socket closed | 403; logged without body |
| LLM slow to its first token | A short filler noise ("Oh God...", "Um...") goes out when no sentence is ready after 0.8 s | filler only when slow (D3, D38) |
| LLM down or no answer in 6 s | A scripted in-character line for that turn; the next turn tries the LLM again | `scripted_line` |
| LLM line gives advice or leaks a fact | Fixed fallback line in place of that sentence, caught before it is spoken; guard hit logged | `_guarded`, `accept_caller_line` (D31) |
| Trainee says it is a real emergency | Break-character line; session ends | `needs_break_character` |
| Trainee asks "are you real / an AI?" | Break-character line; session ends | same |
| STT mishears a key word | Spelling fix; if still missed, trainer can contest on the report | `_stt_fix`, `/contest` |
| No rule matches a turn | No event, so no credit; the trainer can contest the miss on the report (an LLM fallback classifier is not built) | `/contest` |
| Trainee hangs up mid-call | No spoken debrief; web report still built | `/twiml/after` with `SessionStatus` |
| Call runs past 6 minutes | Session ends with the debrief | `max_duration_ms` |
| Invalid voice/provider pair | Session fails with error 64101 to the action URL (verified); not handled in code, so set a valid pair | `_caller_voice` |
| Promo credit expired / balance zero | Calls fail for judges | Vivek tops up; alarm in Twilio Console |
| SMS not registered | Nothing sent | `SMS_ENABLED=false` by default |
| Ring me abused | Refused | access code, allowlist, rate limit, no emergency numbers |

## 5. Trust pyramid (where each rule lives)
| Rule | Enforced by |
|---|---|
| Training line only: disclaimer before every scenario | `twiml.scenario_twiml` + `tests/test_twiml.py::test_disclaimer_before_connect_and_trainee_speaks_first` |
| Never dial or forward | `tests/test_twiml.py::test_never_dials_or_forwards`; `validate_ring_target` + `tests/test_safety.py` |
| Break character on real emergencies or "are you real" | `safety.needs_break_character` + `tests/test_safety.py`, `tests/test_us8_safety_break.py` |
| Caller never gives medical advice | `safety.caller_line_violation` + `tests/test_safety.py`, `tests/test_us8_safety_break.py` |
| Caller never says an unreleased fact | `safety.leaks_hidden_fact` + `scenario.step` + `tests/test_us3_hidden_truth.py` |
| Every feedback item cites a line and a moment (Law 1) | `FeedbackItem` validator + `tests/test_models.py`, `tests/test_us6_debrief.py` |
| LLM never decides times or scores (Law 2) | `tests/test_no_llm_in_domain.py`; `ProtocolEvent.detector` |
| Zero false credits, recall 0.95, timer error 2 s | `scripts/run_evals.py` exits 1 |
| Scenarios are synthetic | `Scenario.synthetic` validator + `tests/test_models.py` |
| Banned words never ship | `tests/test_banned_words.py` |
| Every pack scenario loads, starts a session, and cites its own card | `Scenario` validator + `tests/test_call_types.py` |
| Pack events give no scored credit before they have rules and eval turns (D11) | `PACK_EVENTS`, `SCORED_EVENTS` + `tests/test_call_types.py::test_pack_events_are_not_scored_yet` |
| Scenario facts pass the caller guards | `tests/test_call_types.py::test_fact_lines_pass_the_caller_guards` |
| QA review uses the sample-form weights and never credits an LLM event (D15) | `domain/qa.py` + `tests/test_qa_review.py` |
| Debrief copy is the same on every page | `tests/test_banned_words.py::test_web_pages_use_the_fixed_debrief_copy` |

## 6. Directory boundaries
```
src/under150/
  api/        FastAPI routes and simulator sessions; imports adapters + domain
  adapters/   network and wire formats: twilio/ (signature, relay, twiml, voice, access_token, messaging), llm/
  domain/     pure Python: no network, no LLM, no env reads, no clock reads
  store/      SQLite and the re-score audit
web/          landing, practice (simulator and call from browser), report, drill, cards, trainer view
data/         protocol_card.csv (cardiac trust anchor), cards/<call_type>.csv (pack cards), qa_forms.csv (APCO/NENA sample-form items), scenarios/*.json (synthetic)
evals/        seed_cases.jsonl, blind_packs_E/F.jsonl, curveball_cases.jsonl, harness_scripts.jsonl, citation queries, an example center card
scripts/      run_evals.py, rescore_evals.py, check_scenario.py, purge_old_calls.py, export_contests.py, smoke_live.py, bench/ spikes, harness/
tests/        one file per user story + green tests + fixtures/live_samples/
```
Untrusted inputs, all parsed at `adapters/` or `domain/protocol.py`: Twilio webhook bodies, every WebSocket frame (the trainee's words above all), uploaded protocol cards, LLM output (guarded before it is spoken).
