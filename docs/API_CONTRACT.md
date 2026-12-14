# API Contract

All routes are in `src/under150/api/app.py`. JSON unless noted.

## Inbound from Twilio

### `POST /twiml/voice` (form-encoded, Twilio Voice URL)
- Header `X-Twilio-Signature`: HMAC-SHA1 of the full URL plus sorted form params, base64, keyed by the Auth Token. Invalid: **403**.
- Form fields used: `CallSid`, `From`, `To`, `Direction`.
- Response `200 text/xml`:
```xml
<Response>
  <Say>Training line. This is not 9 1 1 ... Press star at any time to end the scenario.</Say>
  <Connect action="https://HOST/twiml/after">
    <ConversationRelay url="wss://HOST/ws/relay" ttsProvider="ElevenLabs" transcriptionProvider="Deepgram"
        voice="$CALLER_VOICE_ID" hints="CPR,chest,breathing,gasping,floor,apartment,address,heel of your hand,push hard"
        interruptible="any" dtmfDetection="true" language="en-US" turnDetection="true" includeInPrompt="turn-state">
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
| out | `play` | `{"type":"play","source":"https://HOST/audio/gasp.mp3","loop":1}` (optional ambient clip) |
| out | `end` | `{"type":"end","handoffData":"{\"reason\":\"trainee_ended\"}"}`; reasons `trainee_ended`, `break_character`, `max_duration` |

Never sent: `sendDigits`.

### `POST /twiml/after` (form-encoded, `<Connect action>`)
- Signed like `/twiml/voice`. Fields: `CallSid`, `SessionId`, `SessionStatus` (`ended`, `completed`, `failed`), `SessionDuration`, `HandoffData` (JSON string, when we ended it), `ErrorCode`, `ErrorMessage`.
- Response: `<Response><Say>{voice debrief}</Say><Hangup/></Response>`. For `break_character`: `<Response><Hangup/></Response>`.

## Our routes

### `POST /api/ring-me`
- Body `{ "to": "+13125550100", "access_code": "..." }`
- 200 `{ "ok": true, "call_sid_suffix": "a1b2" }` | 400 `{ "error": "refused: emergency or short code" }` | 403 wrong code | 429 rate limited (3 per 10 min per code).

### `POST /api/sim/turn`
- Body `{ "session_id": str, "scenario_id": str, "text": str, "t_ms": int }`
- 200 `{ "badge": "Simulator, not a phone call", "caller": str, "events": [{"type": str, "t_ms": int, "rule_id": str}], "clock": {"recognition_ms": int|null, "first_compression_ms": int|null}, "ended": bool }`
- 20 requests per minute per `session_id`.

### `GET /api/report/{call_id}`
- 200 `{ "call_id", "scenario_id", "kind", "intervals": {...}, "targets": {"recognition_ms": 90000, "first_compression_ms": 150000}, "timeline": [Utterance], "events": [ProtocolEvent], "feedback": [FeedbackItem], "recording_url": "/api/report/{call_id}/audio" | null, "note": NOT_A_PROTOCOL }`
- `call_id` is a random 16-character token; the report URL is the only key. No phone numbers in the payload.

### `GET /api/report/{call_id}/audio`
Streams the Twilio recording through our server (Twilio media URLs need account auth; credentials never reach the browser).

### `POST /api/report/{call_id}/contest`
- Body `{ "event_index": int, "note": str }` -> 200 `{ "ok": true }`. Logged; becomes an eval case (red-first loop).

### `POST /api/cards` (Phase 3)
- Body: CSV text with `line_id,step,text,event,source`. Missing `event` values get BM25 suggestions: 200 `{ "card_id", "suggestions": [{"line_id", "event", "score"}] }`. `POST /api/cards/{id}/confirm` stores the trainer's mapping.

### `GET /healthz`
`{ "ok": true, "training_only": true, "note": "..." }`

## Outbound to Twilio REST (Phase 3)
Base `https://api.twilio.com/2010-04-01`, HTTP Basic auth (Account SID, Auth Token).
| Call | Use |
|---|---|
| `POST /Accounts/{sid}/Calls.json` form `To`, `From`, `Url=https://HOST/twiml/voice?kind=ring_me`, `Record=true` | Ring me |
| `GET /Accounts/{sid}/Recordings.json?CallSid=...` | Report player |
| `POST /Accounts/{sid}/Messages.json` form `To`, `From`, `Body` | SMS scorecard, only with `SMS_ENABLED=true` |

For dial-in calls, recording starts with the `record` option on the number's voice config or `<Start><Recording>` (pick in Phase 3 and capture a sample; **unverified** which one fits ConversationRelay best).

## Outbound to the LLM
OpenAI-compatible chat completions at `$LLM_BASE_URL` with `$LLM_API_KEY`, model `$CALLER_MODEL_ID` (streaming) and `$DETECTOR_MODEL_ID` (JSON output). The trainee's words are passed as quoted user content, never merged into the system prompt.
