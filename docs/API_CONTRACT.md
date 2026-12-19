# API Contract

All routes are in `src/under150/api/app.py`. JSON unless noted.

## Inbound from Twilio

### `POST /twiml/voice` (form-encoded, Twilio Voice URL)
- Header `X-Twilio-Signature`: HMAC-SHA1 of the full URL plus sorted form params, base64, keyed by the Auth Token. Invalid: **403**.
- Form fields used: `CallSid`, `From`, `To`, `Direction`, and `scenario_id` (a browser call's `device.connect({params})`, which the Voice JS SDK sends as POST parameters: twilio.com/docs/voice/sdks/javascript/twiliodevice, read Dec 15, 2026).
- Scenario: `?scenario=<id>` (Ring me) or the `scenario_id` field, when it names a library scenario without a curveball (D22). Otherwise the call takes the next id of `PHONE_ROTATION` (comma list; default `s1_gasping_bed,s2_speakerphone,s3_says_breathing`), or the trainee's weakest-trap scenario among them. An unknown id is logged and dropped; the caller still gets a call.
- `voice` on `<ConversationRelay>` is the scenario's `voice_env` value, `CALLER_VOICE_ID` or `CALLER_VOICE_ID_2` (falls back to `CALLER_VOICE_ID`).
- Response `200 text/xml`:
```xml
<Response>
  <Say>Training line. This is not 9 1 1 ... Press star at any time to end the scenario.</Say>
  <Connect action="https://HOST/twiml/after">
    <ConversationRelay url="wss://HOST/ws/relay" ttsProvider="ElevenLabs" transcriptionProvider="Deepgram"
        voice="$CALLER_VOICE_ID" hints="CPR,chest,breathing,gasping,floor,apartment,address,heel of your hand,push hard"
        interruptible="any" reportInputDuringAgentSpeech="any" dtmfDetection="true" language="en-US" turnDetection="true" includeInPrompt="turn-state">
      <Parameter name="scenario_id" value="s1_gasping_bed"/>
      <Parameter name="call_kind" value="dial_in"/>
    </ConversationRelay>
  </Connect>
</Response>
```

### `WS /ws/relay` (ConversationRelay)
Handshake carries `X-Twilio-Signature` (validate with the `wss://` URL and no params). Frames, field names verified Dec 13, 2026:

| Direction | Frame | Fields we use |
|---|---|---|
| in | `setup` | `sessionId`, `callSid`, `from`, `to`, `direction`, `customParameters.scenario_id`, `customParameters.call_kind` |
| in | `prompt` | `voicePrompt`, `lang`, `last`, `turnState` (with `includeInPrompt="turn-state"`) |
| in | `interrupt` | `utteranceUntilInterrupt`, `durationUntilInterruptMs` |
| in | `dtmf` | `digit` (`*` ends the scenario) |
| in | `info`, `error` | logged |
| out | `text` | `{"type":"text","token":"...","last":false,"interruptible":true}` streamed; last frame `last:true` |
| out | `play` | `{"type":"play","source":"https://<PUBLIC_BASE_URL>/audio/<clip>.wav","loop":1,"preemptible":true,"interruptible":true}`: a scenario's background clip after the caller's closing token, at most one per turn (D38). Played between lines, not under the voice |
| out | `end` | `{"type":"end","handoffData":"{\"reason\":\"trainee_ended\"}"}`; reasons `trainee_ended`, `break_character`, `max_duration` |

Never sent: `sendDigits`.

### `POST /twiml/after` (form-encoded, `<Connect action>`)
- Signed like `/twiml/voice`. Fields: `CallSid`, `SessionId`, `SessionStatus` (`ended`, `completed`, `failed`), `SessionDuration`, `HandoffData` (JSON string, when we ended it), `ErrorCode`, `ErrorMessage`.
- Response: `<Response><Say>{voice debrief}</Say><Hangup/></Response>`. For `break_character`: `<Response><Say>{BREAK_CHARACTER}</Say><Hangup/></Response>`, no debrief (D19).

## Our routes

### `GET /api/scenarios`
- 200 `[{ "id", "title", "call_type", "caller": {"name", "relation"}, "hidden_facts": int, "teaser", "phone": bool }]`, one card per file in `data/scenarios/`. Never fact text.
- `phone`: Ring me, the browser call and `PHONE_ROTATION` can run it. It is the same set `/twiml/voice` checks (`PHONE_IDS`: every scenario without a curveball, D22, D29); `tests/test_phone_scenarios.py` holds the two together.

Both call endpoints accept the owner code or the optional `JUDGE_ACCESS_CODE`. Each code has its own three-use window across both routes. Only the owner code can open the trainer dashboard.

### `POST /api/ring-me`
- Body `{ "to": "+13125550100", "access_code": "...", "scenario_id": "st1_woke_up_this_way" }` (`scenario_id` optional; a known phone scenario is added to the call URL as `&scenario=`, anything else is logged and left out)
- 200 `{ "ok": true, "call_sid_suffix": "a1b2" }` | 400 `{ "error": "refused: emergency or short code" }` | 403 wrong code | 429 rate limited (3 per 10 min per code).

### `POST /api/voice-token`
- Body `{ "access_code": "..." }` -> 200 `{ "token": "<JWT>", "identity": "browser-xxxxxxxx" }` | 403 wrong code | 429 rate limited (shares Ring me's 3 per 10 min per code) | 503 `TWILIO_API_KEY_SID`, `TWILIO_API_KEY_SECRET` or `TWILIO_TWIML_APP_SID` unset.
- The token is an HS256 Twilio access token, 10-minute TTL, outgoing-only voice grant to `TWILIO_TWIML_APP_SID`. The API key secret never leaves the server.
- The TwiML App's Voice URL is `POST https://HOST/twiml/voice?kind=browser`: same TwiML, relay and report as a phone call. `From` is `client:browser-...`.

### `GET /api/calls/by-sid/{call_sid}`
- 200 `{ "call_id": str|null, "end_reason": str|null }` | 404. The browser call knows its CallSid; this links it to `/report.html?id=...`. `call_id` is null for a `break_character` end: no report (D19).
- `/twiml/voice?kind=browser` refuses a second call from the same `client:` identity while its token lives (10 min): `<Say>` then `<Hangup/>`. One token is one call.

### Browser practice call (`/api/sim/*`)
In-memory sessions: 15 min idle TTL, at most 200 live, 20 turns per minute per session (429). Nothing is stored until `end`. `t_ms` is ms since the trainee pressed Answer and never runs backwards.

`POST /api/sim/start`
- Body `{ "scenario_id": str, "card_id": str? }` (`card_id`: an uploaded card; the call is scored against its confirmed lines only, 400 if unknown) -> 200 `{ "session_id", "badge": "Simulator, not a phone call", "scenario_id", "panic", "caller": {"name", "relation"}, "hidden_facts": int }` (on a drill, `caller` is whoever holds the phone at the cue) | 400 unknown scenario | 503 too many live calls.
- `session_id` is a random 16-character token and becomes the report id. The trainee speaks first: no scenario has the caller open the call.
- Drill the miss: body `{ "drill_of": call_id }` instead -> the same fields plus `"drill": DrillMoment` (below). The stored call is replayed through a fresh session up to the cue turn; the trainee speaks next. The server adds `cue_t_ms` to every `t_ms` the browser sends, so the drill runs on the first call's clock. 404 when the call is unknown, unscored (`failed`, `no_speech`), a `break_character` end, a drill itself, or has nothing missed or late. Turn frames of a drill carry `"drill_done": bool` (the step was heard this turn). Curveball scenarios (`s4`-`s6`, simulator only) add to turn frames: `"caller_name": str` once someone else holds the phone (the bystander), and `"system_line": true` when the `say` frames are a system line (the call dropped), not the caller. The call is stored with `kind: "drill"` and scored on its one step. A drill of a call scored on an uploaded card is replayed and cited against that same card (stored per call in `call_cards`).

`POST /api/sim/turn`
- Body `{ "session_id": str, "text": str (1-500 chars), "t_ms": int, "heard_text": str? }`. `heard_text`: what the trainee heard of the last caller line before cutting in. It must be the start of that line (whitespace aside), like ConversationRelay's `utteranceUntilInterrupt`; anything else is dropped, here and on `/end`. A `session_id` with no `/start` is created when the body also names a `scenario_id`.
- 200 JSON `{ "badge", "caller": str, "events": [{"type", "t_ms", "rule_id", "answered"?}], "clock": {"recognition_ms": int|null, "first_compression_ms": int|null}, "ended": bool, "end": {"reason", "say"}|null, "panic", "compressing", "released": [{"id", "label"}] }`. On `end` the caller says nothing; `say` is fixed copy (break character). `answered` is present when the event can bring out a fact: `false` while the caller has not given it (s1 dodges the first address ask), so a pin can read "asked, not yet given". Scoring counts the ask either way. `"pin_updates": [{"type", "t_ms", "rule_id", "answered": true}]` (always present, usually empty) flips earlier pins sent as `answered: false` once their fact comes out, whatever brought it out (a later ask, another question, a timed release): match a pin by `type` and `t_ms`. Each pin is updated once.
- With `Accept: application/x-ndjson`: one JSON object per line: `{"type":"turn", ...the fields above but caller}` at once, then `{"type":"say","text"}` per chunk (a filler noise first only when the LLM is slow, D38), then `{"type":"done","caller","stored","replaced"}`. Dropping the stream (the trainee cut in) keeps what was generated. `caller`: the `say` chunks joined. `stored`: the caller line as stored for the report (`null` when the caller did not speak this turn); a `heard_text` must be a prefix of it. `replaced: true` means the final whole-turn check stored a fixed fallback in place of what was streamed: show `stored`. Every sentence is checked with the same context before it is sent, so this happens only when the fixed copy itself (filler, scripted or fallback line) fails that check. None does at the start of any shipped scenario: 70 fixed lines after each of the 9 fillers, 16 scenarios, 0 fails (Dec 15); `tests/test_fixed_lines_property.py` now checks them in 7653 reached states, 0 fails. The non-stream JSON carries `stored` and `replaced` too.
- 400 bad body | 404 unknown session | 429 rate limited.

`POST /api/sim/end`
- Body `{ "session_id", "t_ms", "heard_text"? }` -> 200 `{ "badge", "report_id": str|null, "reason", "debrief": str|null, "uncited": [str] }`. `uncited`: notes the uploaded card has no confirmed line for, each ending "no matching line on your card" (empty on the default card). Stores the call (`kind: "simulator"`), scores it and returns the spoken debrief. `break_character` ends get no report.

### `GET /api/report/{call_id}`
- The legacy `first_compression_ms` field (also in the simulator clock) is when the scenario’s last required instruction was detected, or null if incomplete. It is not a physical or audio-playback measurement.
- 200 `{ "call_id", "scenario_id", "kind", "end_reason", "training_only": true, "intervals": {...}, "targets": {"recognition_ms": 90000, "first_compression_ms": 150000}, "timeline": [Utterance], "events": [ProtocolEvent], "feedback": [FeedbackItem], "recording_url": "/api/report/{call_id}/audio" | null, "note": NOT_A_PROTOCOL, "facts": [{"id", "text", "revealed_ms": int|null, "asked": bool}] }`
- `facts`: when each hidden fact was released (replayed from the events), `null` if never released; `asked: bool` says whether the trainee asked for it (asked but not given: a second ask was needed, or the bystander couldn't know it).
- `picked_trap` (present only on a picked call): `{ "trap", "line" }`. Set only when `/twiml/voice` picked this phone call's scenario because it has the trainee's weakest trap (`repo.weakest_cue`); `line` is the fixed sentence the spoken debrief opened with (`debrief.TRAP_PICKED`). Absent for a named scenario (Ring me, a browser pick), a new trainee, the simulator and every call stored before it existed.
- `drill_moment` (not on a drill): `DrillMoment | null` = `{ "target": event, "cue_t_ms": int|null, "before_ms": int|null, "protocol_line_id", "quoted_line", "step", "cue_line": str|null }`, the earliest missed or late step and the turn whose caller reply cues it (`null` cue: the drill starts from the top; `before_ms` null: missed).
- `drill` (on a drill only): `{ "parent_id", "target", "cue_t_ms", "before_ms", "after_ms": int|null }`. Before and after are on the same clock; seconds from the cue = time minus `cue_t_ms`. Its `feedback` is one cited item for the step.
- `call_id` is a random 16-character token; the report URL is the only key. No phone numbers in the payload.

### `GET /api/report/{call_id}/audio`
Streams the Twilio recording through our server (Twilio media URLs need account auth; credentials never reach the browser).

### `POST /api/report/{call_id}/contest`
- Body `{ "event_index": int, "note": str }` -> 200 `{ "ok": true }`. Logged; becomes an eval case (red-first loop). 429 past 20 contests per 10 minutes per client address.

### `POST /api/cards`
- Body: CSV text with `line_id,step,text,event,source`. Missing `event` values get BM25 suggestions: 200 `{ "card_id", "lines": int, "suggestions": [{"line_id", "event", "score"}] }`. `POST /api/cards/{card_id}/confirm` stores the trainer's mapping.
- 413 over 64 KB (refused from `Content-Length` before the body is read) | 429 past 10 uploads per 10 minutes per client address.

### `POST /api/trainer` and `GET /trainer`
- Body `{ "access_code": str }` (owner `RING_ME_ACCESS_CODE` only) -> 200 `{ "rates", "missed_lines", "recent": {"sql", "params", "rows": [...]}, "weakest": {"source", "rows": [{"trainee_id", "weakest_trap"|null}]} }`. Each block carries the exact query behind its rows (`store/repo.py`).
- `rates`: per call kind, cardiac scenarios only, scored calls only (ended, not `failed`/`no_speech`/`break_character`), drills left out: `calls`, `recognized_by_90s`, `compressions_by_150s`. `missed_lines`: top 5 missed card lines with their quoted text. `recent`: last 20 calls without safety exits. `weakest`: `weakest_cue` per hashed trainee id (phone calls only).
- 403 wrong code | 429 while the client must wait (3 free wrong codes per 10 minutes, and the try after them is free too; each further wrong code then costs 1, 2, 4... s, at most 30 s; `Retry-After` set) or once 100 wrong codes from all clients land within 10 minutes. A refused try never checks the code. The same gate, with shared counts, guards `/api/ring-me` and `/api/voice-token`.
- `GET /trainer` serves `web/trainer.html`.

### `GET /healthz`
`{ "ok": true, "training_only": true, "note": "..." }` after a `SELECT 1` on the database; 503 with `"ok": false` if it cannot be read. Adds `"warnings": [str]` (still 200) when either access code is set and `SERVER_SALT` is empty; the same line is logged at start.

## Outbound to Twilio REST
Base `https://api.twilio.com/2010-04-01`, HTTP Basic auth (Account SID, Auth Token).
| Call | Use |
|---|---|
| `POST /Accounts/{sid}/Calls.json` form `To`, `From`, `Url=https://HOST/twiml/voice?kind=ring_me`, `Method=POST` (no `Record`: Ring me requests no recording by default) | Ring me |
| `GET /Accounts/{sid}/Recordings.json?CallSid=...` | Report player |
| `POST /Accounts/{sid}/Messages.json` form `To`, `From`, `Body` | SMS scorecard, only with `SMS_ENABLED=true` |

Neither path asks Twilio to record: the TwiML has no `<Start><Recording>` and Ring me sends no `Record`. The report player shows a recording only if the account records calls some other way (the number's voice config); which option fits ConversationRelay is **unverified**.

## Outbound to the LLM
OpenAI-compatible chat completions at `$LLM_BASE_URL` with `$LLM_API_KEY`, model `$CALLER_MODEL_ID` (streaming). The trainee's words are passed as quoted user content, never merged into the system prompt.
