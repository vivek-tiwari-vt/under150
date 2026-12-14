# Feature Map

| # | Feature | User story | Version | Twilio capability | Judging score it raises | Status |
|---|---|---|---|---|---|---|
| F1 | Training number: signed TwiML, `<Say>` disclaimer, `<Connect><ConversationRelay>` | US1 | v0.1 | Programmable Voice, TwiML, ConversationRelay, signature validation | Tech, Design | todo (TwiML builder and signature check done) |
| F2 | Relay socket: setup, prompt, streamed text with filler, star to end | US1, US8 | v0.1 | ConversationRelay WebSocket, `dtmfDetection`, `end` + `handoffData` | Tech, Design | todo (frame parser done) |
| F3 | Hidden-truth state machine + caller prompt + line guards | US3, US8 | v0.1 | (ElevenLabs voice via `ttsProvider`) | Innovation, Design | todo (guards done) |
| F4 | Interrupt handling: store what the trainee heard | US4 | v0.1 | `interrupt` frame, `utteranceUntilInterrupt` | Tech, Design | todo |
| F5 | Rules-first event detector + AHA clock | US5 | v0.2 | `hints` for CPR words, Deepgram STT, turn detection | Tech, Impact | todo (clock done; spike detector at 0 false credits) |
| F6 | Spoken debrief via `<Connect action>` | US6 | v0.2 | action URL, `HandoffData`, `<Say>` | Design, Presentation | todo |
| F7 | Web report: timeline, recording, cited feedback, contest button | US6 | v0.3 | Call recording, Recordings API | Presentation, Impact | todo |
| F8 | Ring me outbound call | US2 | v0.3 | Calls API (outbound) | Presentation (judges need not dial) | todo (target validation done) |
| F9 | Two more scenarios (speakerphone, says-breathing) | US3 | v0.3 | `language`/voice per scenario | Innovation | data done |
| F10 | Upload your own protocol card with mapping step | US7 | v0.3 | | Impact | todo |
| F11 | Harness: 30 bot calls from a second number, metrics table | eval | v0.4 | second number, outbound `<Say>` + `<Play digits>` | Tech, Presentation | todo (bot TwiML generator done) |
| F12 | Browser simulator | US9 | v0.4 | | Presentation (judges may not call) | todo |
| F13 | Scenario packs: choking, stroke, overdose, structure fire, domestic violence (checklist debrief; scoring after evals) | US13 | v0.3 data, v0.4 scoring | `hints` per pack, voice per caller | Innovation, Impact | data done (5 cards, 10 scenarios); QA review done (`domain/qa.py`); pack detector rules todo |
| F14 | Per-trainee memory, weakest-trap scenario (D13) | US10 | v0.3 | caller `from` hashed | Impact, Design | todo |
| F15 | Browser call with the Voice JavaScript SDK (D12) | US12 | v0.4 | Voice JS SDK, access tokens, ConversationRelay | Presentation, Tech | built offline, needs a live call |
| N2 | SMS scorecard | US11 | v0.5 nice, gated on A2P | Messaging | Tech (second product) | later |
| N3 | Spanish-speaking caller variant | | nice | `language` message mid-call | Innovation, Impact | later |
| N4 | Trainer dashboard with trends | | nice | | Impact | later |
