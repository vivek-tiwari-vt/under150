# Sponsor Tech: Twilio

Read Sun Dec 13, 2026. **Verified** = read on the official page that day. **Cited** = from the research file (Dec 12 to 13) or a secondary source. **Unverified** = not seen in a source: capture a real sample before trusting it.

## Contest facts
| Fact | Value | Status | Source |
|---|---|---|---|
| Submission window | Dec 1, 2026, 9:00 AM PT to Jan 25, 2027, 5:00 PM PT | verified | twilio.devpost.com/rules |
| Required voice path | ConversationRelay, Agent Connect (recommended), Media Streams, or Elastic SIP Trunking | verified | rules |
| Trial accounts | "Some Twilio features, including Conversation Relay, are not available on trial accounts" | verified | rules |
| Promo code | One $25 code per entrant, request by Jan 22, 12:00 PM PT, expires Jan 25, 5:00 PM PT, about 3 business days, no fulfillment Dec 23 to Jan 4 | verified | rules, resources |
| Video | Under 3 minutes, public on YouTube, shows the project on its intended device | verified | rules |
| Repo | Public, all code and instructions, open source license visible in About | verified | rules |
| Testing | Free and unrestricted until judging ends | verified | rules |
| Judging | Five criteria, equal weight; may use automated AI-driven analysis | verified | rules |
| Starter kits | OpenAI (Node), Anthropic (Node), **Gemini (Python)**: `github.com/rishabkumar7/twilio-cr-gemini-python` | verified | resources |
| Office hours | Thu Jan 21, 2027, 2 to 3 PM CT, Twilio Discord (plus EMEA and APJ sessions) | verified | resources |

## ConversationRelay
| Fact | Value | Status |
|---|---|---|
| Server URL | Must be `wss://` | verified (onboarding) |
| AI/ML addendum | Console > Communications > Voice > Settings > Privacy & Security, accept, Save | verified (onboarding) |
| Handshake auth | `X-Twilio-Signature` on the initial WebSocket request, same mechanism as webhooks | verified (onboarding) |
| Inbound frames | `setup` (sessionId, accountSid, parentCallSid, callSid, from, to, forwardedFrom, callType, callerName, direction, callStatus, customParameters), `prompt` (voicePrompt, lang, last, turnState), `dtmf` (digit), `interrupt` (utteranceUntilInterrupt, durationUntilInterruptMs), `info` (name, value), `error` (description) | verified (websocket-messages) |
| Outbound frames | `text` (token, last, lang, interruptible, preemptible), `play` (source, loop, preemptible, interruptible), `sendDigits` (digits), `language` (ttsLanguage, transcriptionLanguage, hints, ttsProvider, voice, transcriptionProvider, speechModel), `config` (language, session), `hints` (hints), `end` (handoffData) | verified (websocket-messages) |
| TwiML attributes | `url` (required), `welcomeGreeting` (optional), `welcomeGreetingInterruptible` (any), `interruptible` (any), `interruptSensitivity` (high), `language` (en-US), `ttsProvider` (ElevenLabs; also Google, Amazon), `voice`, `transcriptionProvider` (Deepgram; also Google; accounts used before Sep 12, 2025 default to Google), `speechModel`, `hints`, `dtmfDetection` (false), `reportInputDuringAgentSpeech` (none), `preemptible` (false), `intelligenceService`, `elevenlabsTextNormalization` (off) | verified (TwiML noun page) |
| Default voices | ElevenLabs `UgBBYS2sOqTuMpoF3BR0`, Google `en-US-Chirp3-HD-Aoede`, Amazon `Joanna-Neural` | verified |
| `<Parameter>` | `name`/`value` pairs arrive in `setup.customParameters` | verified |
| `<Connect action>` | Receives CallSid, SessionId, SessionStatus (ended, completed, failed), SessionDuration, HandoffData (when we ended it), ErrorCode, ErrorMessage | verified |
| Bad voice/provider pair | Session ends with error 64101, reported to the action URL | verified |
| Turn detection | `turnDetection="true"`; `includeInPrompt="turn-state"`, `partialPrompts="true"` for `turnState` start/interim/end; `turnMinSilence` 100 to 2000 ms (300), `speechTimeout` auto or 600 to 5000 ms (2000), `eotThreshold` 0.5 to 0.9 (0.8); changeable mid-call with `config`; not used with Deepgram Flux | verified (turn-detection) |
| Turn detection compliance | "Turn Detection isn't PCI compliant or a HIPAA Eligible Service" | verified |
| Outbound calls with ConversationRelay | Not stated on the overview page. The research plan and many starter repos use it on outbound calls | **unverified**: test Ring me in Phase 3 |
| Turn-state start timing usable for event stamps | | **unverified** (D4) |
| Which ElevenLabs voices are offered | Voice configuration page | **unverified**: read in Phase 1 |

## Prices (twilio.com/en-us/voice/pricing, read Dec 13)
| Item | US price | Status |
|---|---|---|
| Inbound local call | $0.0085/min | verified |
| Outbound call (US and Canada) | $0.0140/min | verified |
| ConversationRelay | $0.07/min | verified |
| Call recording | $0.0025/min (storage, transcription extra) | verified |
| Local number | $1.15/month | verified |
| Toll-free number | $2.15/month | verified |
| Separate ElevenLabs or Deepgram charges on top | | **unverified** |

## Messaging (only for the optional SMS scorecard)
| Fact | Value | Status |
|---|---|---|
| A2P 10DLC | "Anyone sending SMS/MMS messages over a 10DLC number from an application to the US must register" | verified (docs) |
| Unregistered traffic | Blocked since Sep 1, 2023, error 30034, rates still apply | verified (changelog) |
| Toll-free numbers | Outside A2P 10DLC; separate toll-free verification | verified (docs); process **unverified** |

## Code that works today (real, tested in `tests/`)

### Validate a request or the WebSocket handshake
```python
from under150.adapters.twilio.signature import validate

ok = validate(settings.twilio_auth_token, "wss://HOST/ws/relay", None, ws.headers.get("x-twilio-signature"))
# webhooks: validate(token, str(request.url), dict(await request.form()), request.headers.get("x-twilio-signature"))
```
Behind a proxy, rebuild the public URL from `PUBLIC_BASE_URL` / `PUBLIC_WS_URL`, not from `request.url`.

### TwiML for the training number
```python
from under150.adapters.twilio.twiml import scenario_twiml

xml = scenario_twiml(ws_url=settings.public_ws_url, action_url=f"{settings.public_base_url}/twiml/after",
                     params={"scenario_id": "s1_gasping_bed", "call_kind": "dial_in"},
                     voice=settings.caller_voice_id or None)
return Response(xml, media_type="text/xml")
```

### The relay loop (Phase 1 shape)
```python
from fastapi import WebSocket, WebSocketDisconnect
from under150.adapters.twilio.relay import Dtmf, Interrupt, Prompt, Setup, end, parse_inbound, text_token

@app.websocket("/ws/relay")
async def relay(ws: WebSocket):
    if not validate(s.twilio_auth_token, s.public_ws_url, None, ws.headers.get("x-twilio-signature")):
        await ws.close(code=1008); return
    await ws.accept()
    loop = asyncio.get_running_loop(); t0 = None; session = None
    try:
        while True:
            frame = parse_inbound(await ws.receive_text())
            now = int((loop.time() - t0) * 1000) if t0 else 0
            if isinstance(frame, Setup):
                t0 = loop.time(); session = new_session(frame.customParameters.get("scenario_id", "s1_gasping_bed"))
            elif isinstance(frame, Prompt):
                action = session.on_prompt(frame.voicePrompt, now)
                if action.kind == "end":
                    await ws.send_text(text_token(action.say, last=True, interruptible=False))
                    await ws.send_text(end(action.reason)); continue
                await ws.send_text(text_token(pick_filler(action.panic), last=False))
                line = ""
                async for tok in caller_tokens(system_prompt(session, action), history(session), frame.voicePrompt):
                    line += tok
                # guard the whole line before speaking it (see D3 note below)
                safe = session.accept_caller_line(line, now)
                await ws.send_text(text_token(safe, last=True))
            elif isinstance(frame, Interrupt):
                session.on_interrupt(frame.utteranceUntilInterrupt, now)
            elif isinstance(frame, Dtmf):
                if (a := session.on_dtmf(frame.digit, now)): await ws.send_text(end(a.reason))
    except WebSocketDisconnect:
        persist(session)
```
**Guard vs stream trade-off:** the caller-line guards need the whole line, so this shape streams the filler at once and sends the guarded line when the LLM finishes (about 0.9 s in the D3 simulation). If that feels slow on real calls, guard per sentence: buffer tokens to the first `.`, `!` or `?`, check, send, repeat. Never send unguarded tokens.

### Ring me (Phase 3 shape)
```python
from under150.domain.safety import validate_ring_target

to = validate_ring_target(payload["to"], allowlist=s.ring_me_allowlist or None)
r = await http.post(f"/Accounts/{s.twilio_account_sid}/Calls.json",
                    data={"To": to, "From": s.twilio_phone_number,
                          "Url": f"{s.public_base_url}/twiml/voice?kind=ring_me", "Record": "true"})
r.raise_for_status(); call_sid = r.json()["sid"]
```
Create `http = httpx.AsyncClient(base_url="https://api.twilio.com/2010-04-01", auth=(sid, token))` once.

## Doc lookups before writing sponsor code
Context7 for FastAPI, Pydantic, httpx; the Twilio pages below for everything Twilio:
- https://www.twilio.com/docs/voice/conversationrelay
- https://www.twilio.com/docs/voice/conversationrelay/onboarding
- https://www.twilio.com/docs/voice/conversationrelay/websocket-messages
- https://www.twilio.com/docs/voice/twiml/connect/conversationrelay
- https://www.twilio.com/docs/voice/conversationrelay/turn-detection
- https://www.twilio.com/docs/voice/conversationrelay/voice-configuration
- https://www.twilio.com/en-us/voice/pricing
- https://www.twilio.com/docs/messaging/compliance/a2p-10dlc
- https://www.twilio.com/docs/usage/anti-fraud-developer-guide (read before shipping Ring me)
