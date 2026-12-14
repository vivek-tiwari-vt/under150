# Twilio Voice AI Hackathon: what to build

Researched 2026-12-13. All times are shown in Chicago time (CST, UTC-6) with the original zone in brackets.

Recommended idea: **Under150**, a dial-in practice line where 911 trainees take a realistic cardiac-arrest call from an AI caller, and get a timed, cited scorecard against the American Heart Association's telecommunicator CPR standards. Track: **Track 2, The Voice-First NPC**.

---

## 1. The hackathon in plain words

**What it is, with an analogy.** Think of Twilio as the phone company plus the ears and mouth. Twilio picks up the call, turns the caller's speech into text, and turns your text back into a human-sounding voice. You bring the brain (an LLM and your own code). The contest asks: build a phone experience so good that people would actually want to call it. It is online, runs on Devpost, and Twilio staff judge it.

**Who runs it.** Twilio is the sponsor. Devpost administers it. Judges are Twilio people (developer evangelists, product and marketing leaders, VPs).

**Key dates (Chicago time)**

| What | Chicago time | Original |
|---|---|---|
| Submission period opened | Tue Dec 1, 2026, 11:00 a.m. | 9:00 a.m. PT |
| Twilio office hours (Discord, NAMER) | Thu Jan 21, 2027, 2 to 3 p.m. | 2 to 3 p.m. CT |
| Promo credit holiday pause (no codes sent) | Dec 23, 2026 to Jan 4, 2027 | same |
| Last day to request $25 promo credit | Fri Jan 22, 2027, 2:00 p.m. | 12:00 p.m. PT |
| **Submission deadline** | **Mon Jan 25, 2027, 7:00 p.m.** | 5:00 p.m. PT |
| Promo code expires | Mon Jan 25, 2027, 7:00 p.m. | 5:00 p.m. PT |
| Judging | Feb 4, 11:00 a.m. to Feb 16, 7:00 p.m. | 9 a.m. to 5 p.m. PT |
| Winners announced | Fri Feb 19, 2027, 4:00 p.m. | 2:00 p.m. PT |

You have about 6 weeks from today (Dec 13). At 15 to 20 hours a week that is roughly 90 to 110 build hours.

**Prizes ($30,000 total cash)**

| Prize | Amount | How many |
|---|---|---|
| Track 1 (Voice AI Agent), 1st | $7,500 | 1 |
| Track 1, 2nd | $3,000 | 1 |
| Track 2 (Voice-First NPC), 1st | $7,500 | 1 |
| Track 2, 2nd | $3,000 | 1 |
| Honorable Mention (any track) | $1,500 each | 6 |

One project can win only one prize. You pick one track.

**The two tracks, simply**
- **Track 1, Voice AI Agent:** a phone line or agent that does real work. Example: a hotline that books, triages or files something.
- **Track 2, Voice-First NPC:** a character that comes alive on a live phone call and reacts to what you say. Example: a detective game, a historical figure, a training character. "NPC" means non-player character, the people you talk to in a video game.

**Judging.** Stage 1 is pass/fail: is it viable, does it fit the theme, does it use the required Twilio products. Stage 2 has five criteria, each worth 20%:

| Criterion | Weight | What judges look for (from the official page) |
|---|---|---|
| Technological Implementation | 20% | Use of Twilio products, real-time speech, interruptions, latency, AI integration |
| Design | 20% | Natural call, clear turn-taking, fitting voice, graceful errors |
| Potential Impact | 20% | Solves a real problem for a specific audience, or is a memorable experience |
| Innovation / Idea | 20% | Creativity beyond a standard support bot |
| Presentation | 20% | Demo shows a live call end to end; explains agent, audience, and how Twilio powers it |

Big gotcha: the rules say judges are **not required to test your project**. They may judge from the video and write-up alone. So the 3-minute video carries most of the weight.

**Required tech, explained simply.** You must use one of four Twilio voice paths:

1. **ConversationRelay (what I recommend).** Twilio answers the call, does speech-to-text and text-to-speech, and talks to your server over a WebSocket. Your server receives a message like `{"type":"prompt","voicePrompt":"what's the address?"}` and answers with `{"type":"text","token":"It's 41... 4120 North...","last":true}`. Twilio speaks your words in the voice you chose (Google, Amazon Polly or ElevenLabs voices; Deepgram or Google for listening). It also tells you when the caller talks over the AI (an `interrupt` message with exactly how much of your sentence they heard), can detect keypad presses, can switch language and voice mid-call, and has an optional ML "turn detection" model that guesses when a person has really finished speaking rather than just pausing. Analogy: ConversationRelay is a simultaneous interpreter sitting between the phone and your code. You only ever handle text.
2. **Agent Connect (Twilio calls it "recommended").** A newer kit that hooks an AI agent (example uses OpenAI's Agents SDK, Python or TypeScript) to Twilio SMS and Voice at once, with built-in "Conversation Memory" of the customer. Think of it as a ready-made chassis for an agent that remembers people across texts and calls.
3. **Media Streams.** Twilio sends you the raw audio of the call, and you do speech yourself (for example with a realtime speech-to-speech model). More control, more work.
4. **Elastic SIP Trunking.** Connects Twilio phone numbers to another voice system over SIP (the internet phone protocol), for example OpenAI's Realtime SIP endpoint. Enterprise plumbing.

**Submission checklist**
1. A working voice agent on a Twilio phone number (or a hosted trigger that calls the judge).
2. Text description: what it does, who it is for, how it uses Twilio.
3. Public repo (GitHub, GitLab or Bitbucket) with an open source license visible in the repo's About section, all code, assets and setup steps.
4. Public YouTube demo under 3 minutes. Devpost advises showing a live call in the first 10 to 15 seconds.
5. Testing instructions, phone number, login if any. Must stay free to test until judging ends (Feb 16).
6. Optional architecture diagram (do it anyway; it helps "Technological Implementation").
7. Everything in English.

**Eligibility.** Age of majority where you live; most countries allowed except sanctioned ones, Brazil, Quebec and Russia. Twilio and Devpost employees and their families cannot enter. Solo is allowed. Teams and organizations appoint one representative. A team size limit is not stated. As a U.S. adult who does not work for Twilio or Devpost, he qualifies.

**Gotchas (read these twice)**
- **ConversationRelay does not work on a Twilio trial account.** You need the $25 promo code or a paid (upgraded) account. Request the code **before Dec 23** or you wait until after Jan 4. Processing takes about 3 business days.
- **The promo code expires at the deadline (Jan 25), but judging runs to Feb 16.** Your number and server must still work for judges. Keep some of your own money on the account (roughly $10 to $20) and keep the server up through Feb 19.
- **You must accept Twilio's AI/ML addendum** in Console (Voice > Settings > Privacy and Security) before ConversationRelay will run.
- **Twilio's "Turn Detection" model is not HIPAA-eligible or PCI-compliant.** Do not use real patient data. Use synthetic scenarios only (we do).
- **Pre-existing projects** are allowed only if significantly modified after Dec 1, 2026, and you must explain what changed. Do not reuse employer code.
- **Marketing license.** By entering, you grant Twilio a broad, perpetual license to use your video, description and visuals for promotion, plus your name and likeness for three years. Normal for sponsor hackathons, but know it.
- **Judges may not call your number.** Design the video as if it is the only thing they see.
- **Each project wins only one prize**, so there is no stacking an honorable mention with a track prize.
- Disputes go to individual arbitration under New York law.

**PDF corrections and additions**
- The PDF's dates, credit deadline (Jan 22, 2 p.m. Chicago), prize amounts and track names are **correct**.
- The PDF says judging "balances" five things. Confirmed: five criteria at exactly 20% each.
- The PDF did not mention: ConversationRelay is blocked on trial accounts; the promo expires before judging ends; one prize per project; judges may not test; 3,579 people were registered as of Dec 12; Agent Connect is the "recommended" path; English is required.
- The PDF's ten idea list was not used. Under150 is a different user (911 trainees) and a different problem (cardiac-arrest call speed), and is not a reskin of "Stubborn Landlord", "Grid mentor" or "Museum" NPCs.

---

## 2. What past winners built

There is no earlier "Twilio Voice AI Hackathon" on Devpost, and this edition's gallery is not published yet (it showed zero projects on Dec 13). So I looked at Twilio's past contests, a sister voice contest, and, most usefully, at what current entrants are already building in public.

**Past Twilio contests**
- **Twilio Challenge on DEV (winners June 25, 2024).** Overall winner was **HealthLingo**, multilingual doctor consults over WhatsApp; the judges said it "has the power to save lives". Others: a WhatsApp recycling helper, **Xpenser** (expense manager), **Dungeons and Twilio** (an AI dungeon master game). Lesson: the top prize went to the most socially important use case, and one "fun" project won its own category.
- **Twilio x DEV hackathon (winners May 5, 2020, 200+ submissions).** Winners: **HomeBound** (COVID isolation helper), Stream My PC, Trello + Twilio SMS, **Hypothetitech** (choose-your-own-adventure vacations in Twilio Studio). Same pattern: one timely real-world helper, one playful experience.
- **Twilio ConversationRelay hotline contest (winners Dec 11, 2025, via Twilio's Discord).** **ARC Line** won: a voice-only hotline themed on the game ARC Raiders, built on ConversationRelay with a human moderator for user-submitted content. Lesson: Twilio rewards a polished, themed, voice-only experience that clearly shows ConversationRelay.
- **CodeTV Web Dev Challenge, "Twilio Hotline" episode (due Nov 21, 2025).** Ideas suggested by the organizers: office hours line, pizza ordering, campus shuttle tracker. Winners were not published on the page I opened.

**Sister event: AssemblyAI Voice Agents Challenge on DEV (winners Aug 7, 2025).** Winners: **Wynnie** (shopping companion), **Hogwarts Spell Caster** (spoken spells drive a video game, rewarded for low latency), **AI Debate** (debate partner grounded in a curated philosophy knowledge base). Lesson: grounding in a knowledge base and measurable latency both get rewarded.

**What current entrants are building (GitHub search, Dec 13).** I searched GitHub repo names and descriptions for "Twilio Voice AI Hackathon" and "ConversationRelay" created after Nov 25. Over 110 public repos already exist after 12 days. Rough count of themes:
- **Small-business receptionists and booking** (restaurants, warungs in Indonesia, dental clinics, salons, workshops, sports classes): about 25. Saturated.
- **Dispatch, incident commander, on-call SRE, field-tech hotlines:** about 15 (RelayOps, ShiftLine, DispatchPulse, GridDispatch, Crewline, Field Tech Line). Saturated. Note: all of these put the AI in the dispatcher's seat. None puts the AI in the caller's seat.
- **Clinic triage, senior check-ins, scam defense:** about 10 (CallWell, warmcall, pingon-line, Guardline, SachAI, naija-shield).
- **Crypto price lines, payments, escrow:** about 6.
- **Track 2 NPCs:** about 30, and most are **murder mysteries, noir detectives and historical characters** (Alibi Line x2, Dead Line, Night Clerk, Switchboard 1947, Lighthouse 1912, Mayday 1979, Submarine 1962, a Thai grandmother, a cat, a DJ, Santa). Only a handful have a real-world purpose.
- Notable clever ones: **Paddle** (phone auction you win by interrupting the auctioneer; uses `utteranceUntilInterrupt` to know exactly what price you heard), **my-turn** (a held-turn protocol for people who stammer), **second-ear** (a whisper coach during hard calls), **hold-for-you**.

**What this tells us**
1. Generic receptionists and dispatch bots will be judged against 40+ look-alikes. Avoid.
2. Track 2 is about a quarter of entries, and most NPCs are games with no impact story. An NPC with a serious purpose stands out on "Potential Impact" while still scoring on "memorable experience".
3. Strong entrants show a deep, specific ConversationRelay mechanic (interrupt handling, turn-taking). We need one too.
4. Twilio has rewarded "could save lives" before (HealthLingo).

---

## 3. The idea

**Name:** Under150

**One-sentence pitch:** A phone number that 911 trainees dial to take a realistic cardiac-arrest call from an AI caller who behaves like real panicked callers do, then get a timed scorecard against the American Heart Association's standard (recognize the arrest in under 90 seconds, get compressions started in under 150 seconds), with every comment cited to the protocol.

**Who has the problem.** New 911 telecommunicators (call-takers) and their Communications Training Officers. Nationally, many centers are short-staffed, more than 1 in 5 new hires do not finish onboarding, and trainees learn mostly by taking live calls with a trainer listening. Cardiac arrest is the call where seconds most directly decide whether someone lives: in a large study, each extra second before the first compression was linked to 0.8% lower odds of survival.

**Why a phone call is essential, not bolted on.** 911 is a phone job. The skill being trained is talking to a frightened stranger you cannot see, through a bad phone line, while the clock runs. A web chat or a browser simulation cannot recreate that. A real phone number also means any trainee can practice at 2 a.m. from their own phone, with no software for the center to buy or install.

**Why it is an NPC.** The AI is a character: a frightened caller with hidden facts (the patient's real breathing, whether he is on a bed or the floor, the apartment number). The character reacts to the trainee's words: calm, direct commands lower its panic; vague questions get vague answers; the right instruction makes it start counting compressions out loud.

**Walk-through with a fictional person**

Jordan is five weeks into training at a county 911 center. Jordan has taken real calls with a trainer listening, but has never had a cardiac arrest call. Tonight after shift, Jordan dials the Under150 number from home.

1. A neutral voice says: "Training line. This is not 911. Scenario 3. Your call is connecting." Then silence, like a console line opening.
2. Jordan says, "911, what is the address of your emergency?"
3. The AI caller, Teresa, sobs: "My dad, he just fell over, he's not, please send someone!" She does not give the address, because panicked callers often don't.
4. Jordan repeats firmly: "Ma'am, I need the address." Teresa: "4120 North Larkhaven Avenue." She forgets the apartment number. If Jordan never asks, the scorecard will flag it.
5. Jordan asks, "Is he awake?" "No, he won't answer me." "Is he breathing?" Teresa: "Yeah, he's breathing, he's making this snoring, gasping sound." This is the trap. Gasping (agonal breathing) is a sign of cardiac arrest, not normal breathing. Studies say it accounts for up to half of missed arrests.
6. Jordan hesitates for 25 seconds asking about his history. Then recognizes it: "That's not normal breathing. I'm going to tell you how to do CPR." Under150 timestamps that moment: 1:52 into the call. Target was 1:30.
7. Teresa: "He's on the bed!" (the most common real barrier). Jordan must get him to the floor. Then: "Put the heel of your hand in the center of his chest, push hard and fast, count out loud." Teresa starts counting: "One, two, three, four..." First compression: 2:31. Target was 2:30.
8. Jordan hangs up. Within 20 seconds a text arrives: "Recognition 1:52 (target under 1:30). First compression 2:31 (target under 2:30). You missed: apartment number. Gasping was described at 0:58; per your protocol card line 4, treat gasping as not breathing. Full report: [link]."
9. The report page shows a timeline with the recording, each event pinned to the second, and each piece of feedback quoting the exact protocol line it is based on. Tomorrow, when Jordan calls again, Under150 remembers Jordan missed the gasping cue and picks a variant that tests it differently ("he's breathing funny, like he's choking").

The trainer, Sam, sees a dashboard of every trainee's runs and their trend on the two AHA times.

---

## 4. Evidence the pain is real

Note on Reddit: Reddit (www and old.reddit) refused all access from this research environment, so no Reddit threads are cited. The evidence below is from the AHA, peer-reviewed studies, a national industry survey, local news and vendor pages.

1. **American Heart Association, T-CPR Recommendations and Performance Measures** (cpr.heart.org). Who: the AHA. Says: recognition of cardiac arrest in "<90 Seconds from AHJ receiving the call", first compression in "<150 Seconds". It also recommends supervisors review 100% of cardiac arrest calls and give feedback. Proves: there is an official, measurable standard, so a scorecard is meaningful and credible. It also shows that today's feedback happens after real calls, on real patients.
2. **Resuscitation 2022 study of 2,574 cardiac arrests (Singapore PAROS registry), PMC10013180.** Who: researchers. Found: median time to first compression was 213 seconds, well above the 150-second goal, and "each additional second" was associated with 0.8% lower odds of survival. The most common barrier was not being able to get the patient into position (for example, on a bed). Proves: even good systems miss the compression target, and seconds matter. Our "patient on the bed" scenario comes straight from this.
3. **BMC Emergency Medicine 2009 protocol on Ontario 911 call takers, PMC2727488.** Who: researchers. Says: agonal breathing occurs in up to 40% of cardiac arrest victims early on and accounts for up to 50% of missed arrest recognitions; call-taker recognition ranges from 47% to 90% across studies. Proves: the gasping trap is the single most important thing to practice, and it is hard to practice without a realistic caller.
4. **Police1 on the 2025 Pulse of 9-1-1 report (Carbyne and NENA, 1,379 respondents, June 2025).** Says: about 74% of centers have open positions, a 22% failure rate among new trainees, and "more than one in five new hires don't finish onboarding"; 86% are at least somewhat comfortable with AI assisting. Proves: the training pipeline is leaking, and the field is open to AI tools.
5. **Ottawa News Network, "Answering the call" (Dec 9, 2025).** Who: a county 911 center in Michigan. Says: becoming an independent dispatcher takes six to nine months; a supervisor said, "You don't know how things are going to affect you until it happens to you." Proves: realistic exposure before the real thing is exactly what trainers lack.
6. **WCMU, Michigan 911 centers (Dec 1, 2025).** Says: Ingham County has filled 42 of 56 positions but only 28 are fully trained, so a dispatcher may take 100+ calls in a shift. Proves: trainers have no spare time for one-on-one role play, so a self-serve practice line has real value.
7. **ElevenLabs blog on ThisGen (Jan 2025, updated Sep 2026).** Says: vacancy rates over 25% at many U.S. centers; over 100 dispatch centers used AI-voice simulations within months. Proves: centers will adopt AI caller simulations, so demand is validated (and see the crowding note in section 5).
8. **PSS360 blog (Apr 28, 2026).** Who: a 911 training vendor. Says: retention "once averaged seven to ten years" and now sits "closer to three to five at many centers". Proves: centers are constantly training new people, so practice tools are used continuously, not once.

---

## 5. Why it is unique

**How I checked**
- GitHub repository search (via the GitHub API) for "Twilio Voice AI Hackathon" and for "ConversationRelay" repos created after Nov 25, 2026: about 120 repos. None simulates a 911 caller for trainees. Fifteen or so are dispatch or incident bots where the AI is the dispatcher.
- GitHub search for "911 dispatcher training simulator", "dispatcher training AI caller", "telecommunicator CPR", "911 call taker training voice", "emergency dispatcher trainee simulation": one result, a 2026 CAD (dispatch software) simulator with no voice.
- Devpost gallery for this hackathon: not published yet.
- Past Twilio contest winners (2020, 2024, 2025): no dispatcher trainers.
- Market search: found several commercial products.

**What exists in the market (be honest: it is crowded)**
- **Sklls** (sklls.ai): AI virtual callers for emergency operators; can call the operator's phone; cardiac arrest scenarios; scoring against your protocols; sold by demo request.
- **ThisGen 911** (Chicago-based, seed stage): AI-voice call simulations; used by Orange County Fire Authority, Dane County, Milwaukee.
- **GovWorx CommsCoach TRAIN**, **PSS360 Dispatch360**, **Equature SmartSim** (page did not load), **ctReadySim**, **CallSimulator**: training suites for centers.

**How Under150 differs**
1. **Depth on one call type, tied to the official numbers.** Commercial suites are broad. Under150 does only cardiac arrest and measures exactly the two AHA intervals (90 s and 150 s) plus the known failure causes (gasping, bed, missing address).
2. **A caller with hidden truth, enforced by code.** The LLM writes Teresa's lines, but a state machine decides what she knows and when she reveals it. She cannot "leak" the apartment number or start CPR before being told. This is what makes the scoring fair.
3. **Bring your own protocol card.** The debrief retrieves and quotes the center's own T-CPR script (or the AHA public one by default). This is RAG with citations, the builder's specialty.
4. **Free, open source, dial-in.** No procurement, no install. A trainee can practice from a personal phone tonight.
5. **Memory across calls.** It remembers which cue each trainee missed and serves a variant that tests it again.

**Crowding rating**
- Inside this hackathon: **low.** No public entrant does this, and role reversal (AI as caller, human as dispatcher) is the opposite of the 15 dispatch bots.
- In the market: **high.** At least five funded vendors sell AI dispatcher simulations. That is a weakness for "complete uniqueness" and a strength for "proven pain". Say it openly in the write-up: "Commercial suites exist and prove demand; Under150 is a free, open, single-scenario rehearsal line built around the AHA intervals." Judges respect honesty more than a fake "first ever" claim.

---

## 6. Why it fits the judging

| Criterion | Weight | How Under150 scores |
|---|---|---|
| Technological Implementation | 20% | Uses ConversationRelay's interrupt events (the trainee cutting off the panicked caller is the core mechanic), Turn Detection, per-character ElevenLabs voice, `play` for a synthetic breathing clip, call recording for the timeline, outbound call trigger for "ring my phone", SMS scorecard. A deterministic event clock gives second-level timestamps. A scripted "trainee bot" places 30 automated test calls to measure accuracy and latency. |
| Design | 20% | Turn-taking is the subject itself. The caller talks over you when panicked, calms when you use firm short commands, and counts compressions out loud in rhythm. A clear "Training line, not 911" opening and a keypad escape (press star to end the scenario) handle safety and errors. |
| Potential Impact | 20% | Specific audience (911 trainees and trainers), specific measurable outcome (two AHA intervals), and a mortality link (0.8% lower survival odds per second). Easy for a judge to grasp in one sentence. |
| Innovation / Idea | 20% | Role reversal: every other dispatch entry makes the AI the dispatcher. Here the AI is the caller and the human is trained. Hidden-truth state machine plus cited debrief is beyond "a standard support bot". |
| Presentation | 20% | The video opens on a live call in the first 10 seconds, with a ticking on-screen clock against the 90 s and 150 s lines. The gasping trap and the counting caller are memorable. The scorecard text arriving on the phone closes the loop on camera. |

---

## 7. MVP scope

**Must-have (ship these)**
1. A Twilio number that answers with a 4-second "Training line, not 911" disclaimer, then connects to ConversationRelay with the trainee speaking first.
2. A "Ring me" web button that places an outbound call to a judge's or trainee's number (so judges can test even without dialing; it is also more realistic).
3. One fully built scenario (witnessed collapse, gasping breathing, missing apartment number, patient on a bed) and two lighter variants (caller alone with phone on speaker; caller who says "he's breathing" without describing it).
4. Hidden-truth state machine: patient state, caller panic level (0 to 3), facts revealed only when asked, compressions only after correct instruction.
5. Event detector: classifies each trainee utterance into protocol events (asked address, asked conscious, asked breathing normally, recognized arrest, instructed floor, instructed hand position, instructed push hard and fast, started count) with timestamps from the WebSocket message arrival.
6. Live AHA clock: time to recognition and time to first compression, compared against 90 s and 150 s.
7. Debrief: SMS scorecard within 30 seconds of hang-up, plus a web report with transcript timeline, recording, and each feedback item quoting a protocol line (RAG over the default AHA script or an uploaded card).
8. Safety: never gives real medical advice outside the scenario, never claims to be a real emergency, star key ends the scenario, number displayed everywhere as a training line.
9. Evaluation harness: 30 automated test calls with a scripted trainee (good, slow, and "missed the gasp" scripts) and a results table.

**Nice-to-have (only if ahead of schedule)**
- Per-trainee memory: next call targets their weakest cue.
- Trainer dashboard with trends across trainees.
- Spanish-speaking caller variant (language switch mid-call via ConversationRelay `language` message).
- Compression rhythm check: count the caller's spoken numbers per minute and flag if the trainee coached a rate far from 100 to 120.

**Explicitly out of scope**
- Real CAD (dispatch software) integration, radio traffic, multiple call types, real patient audio, certification claims, HIPAA workflows, center procurement features, mobile app.

---

## 8. Tech stack

| Component | Choice | Why |
|---|---|---|
| Phone and voice | Twilio Programmable Voice + ConversationRelay | Required tech; gives STT, TTS, interrupts and turn detection so he can focus on the brain |
| Caller voice | ElevenLabs voice via ConversationRelay | Most emotional, natural voice for a distressed caller; supported provider |
| Speech-to-text | Deepgram via ConversationRelay, with `hints` for "CPR", "chest", street names | Better on short noisy utterances; hints raise accuracy on key terms |
| Server | Python, FastAPI + WebSockets | His strongest language; the Gemini starter kit is Python |
| NPC brain | A fast, cheap LLM for caller lines (pick a low-latency model from his preferred provider) + structured output | Latency matters more than depth for the caller's lines |
| Event detector | Same LLM with strict JSON schema, plus keyword fallback rules | Deterministic timestamps; rules catch obvious phrases even if the LLM is slow |
| Scenario engine | Plain Python state machine (Pydantic models) | Hidden truth must be enforced by code, not by the prompt |
| Protocol RAG | Small vector index (e.g., SQLite + an embedding model, or pgvector) over the AHA script and uploaded cards | Short documents; citations need exact line IDs |
| Storage | SQLite or Postgres (Render/Fly/Supabase) | Calls, events, trainees, memory |
| Recording | Twilio call recording | Timeline playback in the report |
| SMS | Twilio Messaging | Scorecard delivery; shows a second Twilio product |
| Web report and dashboard | FastAPI + HTMX, or a small Next.js page | Fast to build, looks clean in the video |
| Hosting | Fly.io or Render with a public `wss://` URL | ConversationRelay needs a public WebSocket |
| Test harness | Second Twilio number + a "trainee bot" (ConversationRelay or Twilio `<Say>` scripts) calling the main number | Real end-to-end calls for the metrics table |

---

## 9. Architecture diagram

```mermaid
flowchart LR
    T[Trainee phone] --> TW[Twilio number]
    TW --> CR[ConversationRelay STT TTS]
    CR <--> WS[FastAPI WebSocket server]
    WS --> SM[Hidden truth state machine]
    WS --> NPC[Caller line LLM]
    WS --> EV[Event detector and clock]
    EV --> DB[(Calls events memory)]
    DB --> RAG[Protocol RAG debrief]
    RAG --> SMS[Twilio SMS scorecard]
    RAG --> WEB[Web report dashboard]
    TW --> REC[Call recording]
```

**How the parts work.** The trainee's phone reaches a Twilio number, and ConversationRelay turns their speech into text and streams it over a WebSocket to the FastAPI server. For each utterance, the event detector stamps the time and labels what protocol step it was (for example "asked breathing"), and the hidden-truth state machine decides what the caller is allowed to know and do next (for example, she can start counting only after a hand-position instruction). The caller-line LLM then writes Teresa's next words inside those limits, and ConversationRelay speaks them in an ElevenLabs voice; if the trainee interrupts, Twilio sends an interrupt message and the state machine records what Teresa actually got out. After hang-up, the debrief step retrieves the relevant protocol lines, writes feedback that quotes them, and sends a short SMS plus a full web report that links to the Twilio recording. Memory of each trainee's misses lives in the database and shapes the next scenario.

---

## 10. User flow diagram

```mermaid
sequenceDiagram
    participant J as Trainee Jordan
    participant TW as Twilio ConversationRelay
    participant S as Under150 server
    J->>TW: Dials training number
    TW->>J: Says training line, not 911
    J->>TW: 911, what is the address
    TW->>S: prompt text at t=0:03
    S->>TW: Panicked caller reply
    J->>TW: Is he breathing normally
    S->>TW: He is gasping, snoring sound
    J->>TW: That is not normal, start CPR
    S->>S: Stamp recognition at 1:52
    J->>TW: Push hard and fast, count
    S->>TW: Caller counts one two three
    S->>J: SMS scorecard and report link
```

**Explanation.** The trainee always speaks first, as in a real center. Every trainee sentence arrives at the server with a time, which is how the clock works. The caller's lines are short and emotional, and the gasping clue appears only when asked about breathing. The moment the trainee recognizes the arrest and the moment compressions begin are the two numbers that matter, and both land on the scorecard text within seconds of hang-up.

---

## 11. Build plan

Assume 6 weeks, about 15 to 20 hours a week (weeknights plus weekends). Dates are suggestions.

| Week | Dates | Hours | Work | Done means |
|---|---|---|---|---|
| 0 | Sun Dec 13 to Sat Dec 19 | 12 | Request the $25 promo code today (before the Dec 23 pause). Create Twilio account, buy a number, accept AI/ML addendum. Run the Python Gemini starter kit end to end. Read AHA T-CPR page and write the default protocol card (10 to 12 numbered lines). | A phone call reaches your Python server and an LLM answers by voice. |
| 1 | Dec 20 to Dec 26 | 15 | Build state machine (patient, panic, reveals), caller prompt, ElevenLabs voice, interrupt handling. Trainee-speaks-first flow. Disclaimer. | You can play the full gasping scenario by phone and the caller never leaks hidden facts in 10 tries. |
| 2 | Dec 27 to Jan 2 | 18 | Event detector with JSON schema plus keyword fallback. Event clock from WebSocket timestamps. Recording on. SMS scorecard. | After a call, a correct SMS with both AHA times arrives within 30 s. |
| 3 | Jan 3 to Jan 9 | 18 | Protocol RAG with line citations. Web report with timeline and recording player. Two variant scenarios. "Ring me" outbound trigger. | Report page shows each feedback item with a quoted protocol line; outbound call works to any verified number. |
| 4 | Jan 10 to Jan 16 | 18 | Test harness: second number plus scripted trainee bot; run 30 calls (10 good, 10 slow, 10 miss-the-gasp). Tune detection, latency, voice. Add per-trainee memory. | Metrics table filled: event accuracy, timer error, p50/p95 response latency, leaks = 0. |
| 5 | Jan 17 to Jan 23 | 18 | Polish: trainer dashboard (simple), README with architecture diagram, license, setup steps. Ask 2 to 3 people with EMS or dispatch background to try it (local EMT classes, community college public safety programs). Attend Jan 21 office hours with one sharp question. | Two outside testers have called it; one quote for the write-up. |
| 6 | Sun Jan 24 to Mon Jan 25 | 10 | Record and edit the video (several takes). Write Devpost text. Submit by Monday noon Chicago, not 6:59 p.m. Keep server and balance alive to Feb 19. | Submitted early; number tested from a different phone after submission. |

Total: about 109 hours. If time is short, cut per-trainee memory and the dashboard first. Never cut the test harness: it is the proof.

---

## 12. Demo script

Limit: under 3:00. Target 2:50.

| Time | What is on screen | What is heard |
|---|---|---|
| 0:00 to 0:08 | Phone on speaker, big on-screen clock starting at 0:00, two lines marked 90 s and 150 s | "Training line, not 911." Then the trainee: "911, what is the address of your emergency?" and the caller sobbing. |
| 0:08 to 0:20 | Caption: "Every year 911 call-takers must talk strangers through CPR. The AHA standard: recognize in 90 seconds, compressions in 150." | Live call continues underneath, quieter. |
| 0:20 to 0:55 | Live call. Caption pops when the caller says "he's gasping, like snoring". Clock keeps ticking. | Trainee interrupts the panicked caller; she actually stops mid-word (interrupt handling). |
| 0:55 to 1:20 | **Wow moment 1:** trainee says "That is not normal breathing." On-screen stamp: "Recognized 1:12". Caller: "He's on the bed!" Trainee: "Pull him to the floor." | Caller grunts, then "OK, OK he's down." |
| 1:20 to 1:40 | **Wow moment 2:** "Push hard and fast, count out loud." Caller starts counting in rhythm. Stamp: "First compression 1:38, under 150." | "One, two, three, four..." |
| 1:40 to 2:00 | Phone screen: SMS arrives with both times and one missed item (apartment number). | Narrator, one sentence. |
| 2:00 to 2:25 | Report page: timeline, recording, feedback quoting "Protocol line 4: treat gasping as not breathing." Quick cut to the same scenario taken badly: recognition 2:10, red. | Narrator: hidden truth is enforced in code, not by prompt. |
| 2:25 to 2:45 | Architecture diagram (5 seconds) and metrics table from 30 automated test calls (event accuracy, timer error, latency, zero leaks). | Narrator: what Twilio does (ConversationRelay, interrupts, recording, SMS). |
| 2:45 to 2:55 | Number on screen, "Free. Open source. Practice tonight." | End. |

The memorable moment is the caller counting compressions out loud because the trainee coached her correctly, while the clock lands under 150.

---

## 13. What to measure and show judges

From the 30-call automated harness plus a few human calls:
1. **Event detection accuracy** per event type (target 95%+ on scripted calls).
2. **Timer error**: detected recognition and first-compression times versus the script's true times (target within plus or minus 2 seconds).
3. **Leak rate**: times the caller revealed a hidden fact without being asked or started CPR without instruction (target 0 of 30).
4. **Caller response latency**: from end of trainee speech to first audio, p50 and p95 (target p50 under 1.2 s).
5. **Interrupt handling**: share of trainee interruptions where the caller stopped and the state machine logged what was actually said (target 100%).
6. **Discrimination**: the scorecard separates the "good", "slow" and "missed gasp" scripts (show the three average times side by side).
7. **Human testers**: number of people with EMS or dispatch background who tried it, and one honest quote.
Show these in one table in the README and for 5 seconds in the video.

---

## 14. Risks and weak spots

1. **Commercial competitors exist (Sklls, ThisGen, GovWorx).** A judge who knows the space may mark down innovation. Mitigation: name them in the write-up, and stress the three differences (AHA-interval scoring, hidden-truth engine, free open dial-in).
2. **He is not a dispatcher; protocol details could be wrong.** Mitigation: base everything on the public AHA page and a generic script; label it "not a certified protocol"; let centers upload their own card; get 2 to 3 testers with EMS or dispatch background.
3. **Latency kills realism.** A caller who pauses 3 seconds feels fake. Mitigation: fast model, short replies, stream tokens, pre-generated filler sobs for the first 300 ms, measure p95.
4. **Event detection mistakes make scoring unfair.** Mitigation: rules-first detection for key phrases ("not breathing", "push", "center of the chest"), LLM as backup, and a "contest this event" button on the report.
5. **Sensitive content.** A crying caller and a dying parent could upset some viewers. Mitigation: tasteful, no gore, clear training framing, synthetic breathing sound only, content note at the top of the README.
6. **Confusion with real 911.** Mitigation: disclaimer on every call, never route anywhere, number labeled "training line" everywhere.
7. **Judges may not call.** Mitigation: the video must stand alone; first live call at second 0.
8. **Track fit questioned** ("is a training sim an NPC?"). Mitigation: the official Track 2 text is "a persona or character that comes to life over a live phone call and reacts to the caller". Teresa is exactly that. Lead the write-up with the character.
9. **Credits run out.** 30 test calls plus judging could exceed $25. Mitigation: keep calls short in tests, top up $10 to $20 of own money.
10. **Solo bandwidth.** Mitigation: the week plan has 20% slack; cut memory and dashboard first.

---

## 15. Win odds

**Submissions estimate.** 3,579 registered as of Dec 12, twelve days into an eight-week window. Large online Devpost contests usually keep growing; assume 6,000 to 8,000 registrants by Jan 25. Typical submission rates for big online Devpost hackathons are roughly 5% to 8% of registrants. That gives about 300 to 640 submissions; I use **450** as the central guess. The GitHub count (over 110 public repos after 12 days) supports a number in this range.

**Track split.** In the GitHub sample, about 25% of entries are Track 2. So about **110 Track 2 entries** and about 340 Track 1.

**Serious competitors.** Many public repos look auto-generated or thin (one account alone has six near-identical repos). Assume about 35% are serious (working number, real video). That is about **40 serious Track 2 entries** and about 160 serious entries overall.

**Prizes he can win:** Track 2 1st ($7,500), Track 2 2nd ($3,000), or one of 6 honorable mentions ($1,500) across all tracks. One prize max.

**Arithmetic**
- Base chance for an average serious Track 2 entry at Track 2 1st: 1 in 40 = 2.5%. Under150 is, I judge, about 3 times stronger than an average serious entry on impact and presentation, and average to good on tech. So about **7%**.
- Track 2 2nd: similar, about **7%**.
- Honorable mention: 6 slots among about 160 serious entries = 3.75% base, times 3 = about **11%**.
- Any prize: 1 minus (0.93 x 0.93 x 0.89) = 1 minus 0.77 = **about 23%**.

**Result**
- **Chance of any prize: about 20% to 25% (central 23%)** if the build, harness and video are excellent.
- **Chance of top prize (Track 2 1st, $7,500): about 7%.**
- If the video is mediocre or the latency is bad, divide both by three.

**Why Track 2 beats Track 1 here.** Same prize money in each track, but Track 2 has about one third as many entries, and most Track 2 entries are games with weak impact stories. A serious, measurable NPC competes against fewer like-for-like rivals. In Track 1, the same idea would sit among 340 entries, many of them dispatch and triage bots that judges may lump it with.

**What would raise the odds**
1. A short quote from a real dispatcher or dispatch trainer who tried it (huge for "Potential Impact").
2. The metrics table from 30 real calls (rare in hackathons; shows rigor).
3. A flawless first 15 seconds of video.
4. Submitting a day early and re-testing from a different carrier.
5. Optional: a Spanish-speaking caller variant (language barrier is one of AHA's listed reasons for missed recognition).

---

## 16. Backup idea

**Label Line (Track 1).** A phone line for farmers and lawn-care applicators standing in a field with gloves on and weak data signal. They ask "What's the re-entry interval and max wind speed for this product?" and the agent answers only by quoting the official EPA-registered pesticide label (RAG with exact page citations, refusing when the label is silent), pulls the current wind from the National Weather Service for their location, and then, hands-free, records the application ("20 acres, field 7, 1 pint per acre") as a restricted-use pesticide record and texts it to them. It plays to exact-citation RAG, voice is essential (gloves, cab noise, voice-only coverage), and no public entrant is near it. Weakness: a less emotional demo and less evidence gathered so far.

---

## 17. Sources

Official hackathon pages
- https://twilio.devpost.com/ : overview, tracks, prizes, criteria, 3,579 registrants
- https://twilio.devpost.com/rules : official rules, dates in PT, eligibility, promo code rules, trial-account gotcha, judging stages, one prize per project, license
- https://twilio.devpost.com/resources : starter kits, docs links, credit form deadline, holiday pause, office hours
- https://twilio.devpost.com/project-gallery : gallery not yet published (0 projects on Dec 13)

Twilio technical docs
- https://www.twilio.com/docs/voice/conversationrelay : ConversationRelay overview, providers
- https://www.twilio.com/docs/voice/conversationrelay/onboarding : setup steps, AI/ML addendum, signature validation
- https://www.twilio.com/docs/voice/conversationrelay/websocket-messages : prompt, interrupt, dtmf, text, play, language, config, end messages
- https://www.twilio.com/docs/voice/twiml/connect/conversationrelay : TwiML attributes, Language element
- https://www.twilio.com/docs/voice/conversationrelay/turn-detection : semantic turn detection settings, not HIPAA eligible
- https://www.twilio.com/docs/conversations/agent-connect/quickstart : Agent Connect explained

Past winners and current entrants
- https://dev.to/devteam/congrats-to-the-twilio-challenge-winners-2b1n : Twilio Challenge winners, June 2024
- https://www.twilio.com/en-us/blog/announcing-dev-hack-winners-april : Twilio x DEV winners, May 2020, 200+ submissions
- https://jasonrundell.com/projects/arcline-twilio-hackathon : ARC Line, ConversationRelay hotline contest winner, Dec 2025
- https://codetv.dev/blog/web-dev-challenge-hackathon-s2e11-code-powered-phone-hotline : CodeTV Twilio hotline challenge, Nov 2025
- https://dev.to/devteam/congrats-to-the-assemblyai-voice-agents-challenge-winners-1ppk : AssemblyAI Voice Agents Challenge winners, Aug 2025
- https://github.com/openai-lover/my-turn : current entrant (held-turn protocol for people who stammer), opened
- https://dev.to/edycutjong/what-did-the-caller-actually-hear-pricing-a-phone-auction-on-conversationrelay-interrupts-1p4i : Paddle phone auction, current entrant
- GitHub repository search API results (names and descriptions only, not opened individually), Dec 13, 2026, for "Twilio Voice AI Hackathon", "ConversationRelay", and five dispatcher-training queries

Pain evidence
- https://cpr.heart.org/en/resuscitation-science/telecommunicator-cpr/telecommunicator-cpr-recommendations-and-performance-measures : AHA T-CPR standards (90 s, 150 s, QI review)
- https://pmc.ncbi.nlm.nih.gov/articles/PMC10013180 : Resuscitation 2022, 213 s median, 0.8% per second
- https://pmc.ncbi.nlm.nih.gov/articles/PMC2727488 : agonal breathing and missed recognition
- https://www.police1.com/911-and-dispatch/ai-seen-as-lifeline-as-911-centers-report-rising-burnout-and-record-outages-survey-shows : 2025 Pulse of 9-1-1 survey
- https://www.ottawanewsnetwork.org/answering-the-call-ottawa-county-navigates-critical-911-dispatcher-shortage/ : 6 to 9 months training, supervisor quote
- https://www.wcmu.org/local-regional-news/2025-12-01/michigan-911-centers-turn-to-overtime-temp-workers-amid-staffing-crunch : Ingham County trained staff gap
- https://elevenlabs.io/blog/ai-voices-helping-train-911-dispatchers : ThisGen, vacancy over 25%
- https://www.pss360.net/blog/the-911-staffing-crisis-is-a-training-problem : retention 3 to 5 years

Market and uniqueness
- https://www.sklls.ai/ : Sklls AI caller simulator
- https://www.govworx.ai/solutions/ecc-call-radio-simulations-training : GovWorx CommsCoach TRAIN
- https://startuply.vc/startup/thisgen-ai-15z8dj : ThisGen 911 profile
- https://equature.com/solutions/smartsim : tried, page did not load (robots.txt unreachable)

Tried and refused
- Reddit search and threads (www.reddit.com and old.reddit.com): blocked from this environment, so no Reddit evidence is cited.
- Further web searches: the shared search budget ran out near the end of research; a sister-event search for Vapi, Retell and ElevenLabs hackathon winners was not run.
