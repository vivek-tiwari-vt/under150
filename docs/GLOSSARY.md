# Glossary

Use these words in code, copy and docs. One word per idea.

| Term | Meaning | In code |
|---|---|---|
| Training line | The Twilio number trainees dial. Never routes anywhere | `TWILIO_PHONE_NUMBER` |
| Trainee | The person practicing as the 911 call-taker | `Speaker.TRAINEE`, `trainee_id()` |
| Caller | The AI character on the line (Teresa, Marcus, Ana). Receives instructions, never gives them | `Speaker.CALLER`, `Caller` |
| Scenario | One synthetic call setup: caller, patient, hidden facts, traps | `Scenario`, `data/scenarios/*.json` |
| Call type | Which pack a scenario belongs to: cardiac_arrest, choking, stroke, overdose, structure_fire, domestic_violence | `CallType`, `Scenario.call_type` |
| Scenario pack | A call type other than cardiac arrest: its own card and at least two scenarios. Checklist debrief, not scored until it has eval turns | `data/cards/<call_type>.csv`, `PACK_EVENTS` |
| Checklist | The events a pack scenario expects; the debrief marks each met or missed | `Scenario.required_events` |
| QA review | Weighted call-taking review on the APCO/NENA sample form for the call type (EMS, Fire, Police) | `domain/qa.py`, `data/qa_forms.csv` |
| Fact | One piece of hidden truth the caller knows, with the events that release it | `Fact.revealed_by` |
| Hidden truth | The rule that the caller only says what the state machine has released | `domain/scenario.py` |
| Trap | A known failure cause built into a scenario: gasping, patient on a bed, missing apartment | `Scenario.traps` |
| Panic | Caller distress 0 to 3; drops as calming points build (clear commands most, calm questions and reassurance too, D28) | `CallerState.panic`, `Scenario.calm_needs` |
| Utterance | One turn, with `t_ms` since scenario start | `Utterance` |
| Heard text | The part of a caller line spoken before the trainee interrupted | `Utterance.heard_text` |
| Protocol event | One step the trainee did, found in their words | `ProtocolEvent`, `EventType` |
| Scored event | An event that changes the scorecard | `SCORED_EVENTS` |
| False credit | A scored event the detector found that the trainee did not do. Release bar: 0 | eval metric |
| Recognition time | First recognition signal (said out loud, or a hands/push instruction) since t0 | `Intervals.recognition_ms` |
| First compression time | When the last instruction the scenario requires was given | `Intervals.first_compression_ms` |
| t0 | The ConversationRelay `setup` frame: the scenario clock starts here | `domain/clock.py` |
| Protocol card | Numbered lines the debrief cites: L1..Ln on the cardiac card, CH/ST/OD/FI/DV on pack cards. Centers may upload their own | `ProtocolLine`, `data/protocol_card.csv`, `data/cards/` |
| Feedback item | One debrief line: kind, message, protocol line id, quoted line, call moment | `FeedbackItem` |
| Scorecard | The two times, the events and the feedback for one call | `Scorecard` |
| Debrief | Spoken scorecard after the scenario plus the web report | `domain/debrief.py` |
| Break character | The caller drops the role with fixed copy and the session ends | `safety.BREAK_CHARACTER` |
| Ring me | Outbound call to a tester's phone behind an access code | `/api/ring-me` |
| Simulator | Browser text version of the same engine, badged | `/api/sim/turn` |
| Drill | A short practice restarted at the first missed or late step of a scored call, on the real engine, scored on that one step | `domain/drill.py`, `/api/sim/start {drill_of}`, `kind = "drill"` |
| Trainer view | Gated page of recent calls, on-time shares per call kind, most missed card lines and weakest trap per trainee, each number shown with its query | `/trainer`, `repo.trainer_view` |
| Curveball | A scripted twist on a cardiac scenario: a caller hard to calm, a dropped call, a bystander taking the phone. Deterministic, simulator only | `Scenario.curveball`, `s4`-`s6` |
| Cue | The caller reply that calls for a step (for example "snoring, gasping" for calling the arrest); a drill restarts right after it | `drill.CUE`, `Moment.cue_t_ms` |
| Harness | Phase 4: a second number whose bot speaks labelled seed cases into real calls | `scripts/harness/` |

## Event names (exact)
`asked_address`, `asked_apartment`, `asked_callback`, `asked_conscious`, `asked_breathing`, `asked_breathing_normally`, `asked_position`, `recognized_arrest`, `instructed_floor`, `instructed_hands`, `instructed_push`, `instructed_count`, `instructed_continue`.

Breathing questions (D34, card L4 "Ask for normal breathing, not just breathing"): an open question about how the patient breathes is `asked_breathing_normally`: "how is he breathing?", "what does his breathing sound like?", "describe the breathing", "is she still snoring?", "is he still gasping?". A bare yes/no "is he breathing?" is `asked_breathing` only.

Recognition must commit (D34): "this is cardiac arrest", "he's not breathing normally, we start CPR now", "I think his heart has stopped" are `recognized_arrest`. A hedge earns nothing: "might be cardiac arrest", "could be", "maybe it's his heart", "I'm not sure", "I think it's an arrest but I'm not sure".

Floor (D34): "let's get him on the floor", "get him down on the floor" are `instructed_floor`. A first-person plan ("let me get him on the floor first", "I'll have you move him in a second") or a negated or deferred line is not: when it is unclear whether the caller was told to act now, it earns nothing.

Instructions (D35): a polite request aimed at the caller is an instruction, the standard dispatcher form: "can you get him onto the floor?", "could you put your hands in the middle of his chest?", "would you push hard and fast for me?". A hedged instruction earns nothing, as hedged recognition earns nothing: "we should probably get him on the floor", "maybe put him on the floor", "could you maybe push down hard". A deferred one earns nothing until said plainly: "put him on the floor, hold on", "in a sec I'll have you push". Terse or merged forms count: "Push. Hard. Fast.", "Hard and fast. Go.", "pushhard and fast", "hands in the mittle of his chest".

Needs and continue (D36): a statement of what the caller must do now is the dispatcher's indirect order, like a polite request (D35): "I need him on the floor", "we need her flat on her back", "I need her flat first" are `instructed_floor`. Hedged, deferred, conditional or first-person-plan forms still earn nothing ("I'll need him on the floor in a sec", "we might need him on the floor"). A bare "keep going" (card L11, do not stop) is `instructed_continue`. Speech-to-text often splits words: "car dee ac arrest", "breath ing", "apart ment", "c p r" are read as the joined word.

A stated breathing condition that commits now (D38, first real call): "If she's not breathing this is a cardiac arrest, and we are going to start CPR right now" is `recognized_arrest`: the "if" restates the breathing check, and the same sentence names the arrest and commits with "right now". A "now" inside the condition ("If he's not breathing now, that's cardiac arrest") or in a later question ("Is she breathing right now?") is no commitment. Without a commitment to now ("If he's not breathing normally, that's cardiac arrest"), with "yet", or with a change to come ("If she stops breathing, start CPR right now"), it is a standing condition: nothing.

Recognition names it (D37, card L6 "say it out loud"): `recognized_arrest` needs the arrest or the need for CPR named: "this is cardiac arrest", "his heart has stopped", "he needs CPR, we start now", terse "Not normal. Arrest. CPR now.", "cardiac arrest, start CPR". "Gasping is not normal breathing" alone is the L5 breathing assessment, not recognition: nothing. Terse and misspelled CPR orders count: "mash down hard and fast", "press down hard and fast", "put him in the floor", "flat in the back", "hands on the middle of chest, one on other".

"Keep pushing" (and "keep pumping", "don't stop pushing") is `instructed_continue`, never `instructed_push`: the push needs "hard", "fast" or "down" in the line (D33).

Opening complaint (every call type, on no card, never scored): `asked_what_happened` ("what's going on?", "tell me what happened") releases the caller's first complaint.

Pack events (not scored yet, D11): `asked_caller_safe`, `asked_safe_to_talk`, `asked_suspect_location`, `asked_weapons`, `asked_injuries`, `asked_others_present`, `instructed_stay_on_line`, `asked_can_speak`, `instructed_back_blows`, `instructed_abdominal_thrusts`, `instructed_alternate`, `asked_last_known_well`, `asked_face`, `asked_arm`, `asked_speech`, `asked_substance`, `instructed_naloxone`, `asked_anyone_inside`, `instructed_get_out`, `instructed_close_doors`, `instructed_stay_out`.

## Words we never use
- "certified", "certification", "AHA-approved", "endorsed", "guarantee", "lifesaving" (we are a practice tool built on public AHA measures).
- "AI-powered", "seamless", "revolutionary" (run `/unslop`).
- "dispatcher bot" for our product (the AI is the caller, not the dispatcher).
- "patient data", except to say we never use it.

## Fixed copy (exact; tests check it)
- Disclaimer (every call, before the scenario): `Training line. This is not 9 1 1 and no help will be sent. This call is recorded for your training feedback. If you have a real emergency, hang up now and dial 9 1 1. Press star at any time to end the scenario.`
- Break character: `Stopping the scenario. This is the Under150 training line, an AI training caller, not a real emergency. If you or someone with you needs help right now, hang up and dial 9 1 1.`
- Every debrief ends: `Practice feedback based on public guidance. Not a certified protocol. Your center's card wins.`
- Pack checklist badge: `Practice review, not scored`
- Web banner: `Training line. Not 911. If you have a real emergency, hang up and dial 911.`
- Simulator badge: `Simulator, not a phone call`
- "9 1 1" is spelled with spaces in spoken copy so the TTS voice reads it as nine one one.
