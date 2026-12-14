# Twilio Voice AI Hackathon: Hackathon Guide

Checked on Sun Dec 13, 2026 against the official rules (`twilio.devpost.com/rules`), the resources page (`twilio.devpost.com/resources`) and Twilio's docs. Times are Chicago (CST, UTC-6) with the official zone (PT) in brackets. The research file (`docs/research/original-research.md`) was written Dec 12 to 13.

## 1. What it is
An online Devpost contest run by Twilio (sponsor) and Devpost (administrator). Build a phone experience on Twilio voice that people would want to call. Two tracks; you pick one. We enter **Track 2, Voice-First NPC**: a character that comes alive on a live phone call and reacts to the caller. Our character is Teresa, a frightened caller whose father has collapsed. The trainee is the dispatcher.

Scale: 3,579 registered as of Dec 12 (research file). The project gallery showed 0 projects on Dec 13. Over 110 public GitHub repos mention the contest or ConversationRelay already; none puts the AI in the caller's seat (research file section 5).

## 2. Dates

| Milestone | Chicago | Official (PT) |
|---|---|---|
| Submission period opened | Tue Dec 1, 2026, 11:00 AM | 9:00 AM |
| Office hours EMEA (Discord) | Mon Dec 21, 8:00 to 9:00 AM | 2 to 3 PM GMT |
| **Promo code holiday pause** (no codes sent) | Wed Dec 23 to Mon Jan 4 | same |
| Office hours APJ (Discord) | Tue Jan 12, 11:00 PM to midnight | Wed Jan 13, 1 to 2 PM Taipei |
| Office hours EMEA | Mon Jan 18, 8:00 to 9:00 AM | 2 to 3 PM GMT |
| **Office hours NAMER/Global** | **Thu Jan 21, 2:00 to 3:00 PM** | 2 to 3 PM CT |
| **Last day to request the $25 promo code** | **Fri Jan 22, 2:00 PM** | 12:00 PM PT |
| Our feature freeze | Sat Jan 23, 6:00 PM | |
| **Our submit target** | **Mon Jan 25, 12:00 PM (noon)** | 10:00 AM PT |
| **Submission deadline** | **Mon Jan 25, 7:00 PM** | 5:00 PM PT |
| **Promo code expires** | **Mon Jan 25, 7:00 PM** | 5:00 PM PT |
| Judging | Thu Feb 4, 11:00 AM to Tue Feb 16, 7:00 PM | Feb 4, 9:00 AM to Feb 16, 5:00 PM PT (rules, verified Dec 13) |
| Winners announced | Fri Feb 19, 4:00 PM | 2:00 PM PT |

**Two dates that bite:**
1. **The promo code expires at the deadline, but judges test until Feb 16.** Your number and server must keep working with your own money on the account. Keep the server up through Fri Feb 19.
2. **No codes are sent Dec 23 to Jan 4.** The resources page says requests made around Dec 20 should still arrive within 3 business days. Request it **today** (Sun Dec 13) so the build is never blocked.

## 3. How to join (all steps are yours; Claude Code never does them)
1. Register on `twilio.devpost.com` (Devpost account). You accept the rules there, including the marketing license (section 8).
2. Pick **Track 2** when you submit. Solo is fine.
3. Join the Twilio Discord for office hours (link on the resources page).

## 4. Credits, keys and accounts, step by step

| # | What | Where | What you get | Notes |
|---|---|---|---|---|
| 1 | Twilio account | `twilio.com` sign-up | Account SID, Auth Token | A **trial account cannot run ConversationRelay** (rules, verified Dec 13). You need the promo code or an upgraded account |
| 2 | **$25 promo code** | Google Form linked on `twilio.devpost.com/resources` | One $25 code per entrant | First come, first served. About 3 business days. Pause Dec 23 to Jan 4. Last request Fri Jan 22, 2:00 PM Chicago. **Expires Mon Jan 25, 7:00 PM Chicago** |
| 3 | Upgrade the account with your own card | Twilio Console > Billing | Paid account | Needed anyway: the code expires before judging ends. Budget in section 5 |
| 4 | **Accept the AI/ML addendum** | Twilio Console > Communications > Voice > Settings > Privacy & Security | ConversationRelay switched on | Verified on the onboarding page Dec 13. Without it ConversationRelay will not run |
| 5 | Buy one local voice number | Console > Phone Numbers | The training line | $1.15/month (pricing page, Dec 13). Optional second number for the Phase 4 trainee bot |
| 6 | LLM key | Your provider of choice (OpenAI-compatible endpoint) | `LLM_API_KEY`, two model IDs | Pick a fast model for the caller. IDs go in `.env`, never in code |
| 7 | Hosting | Render or Fly.io | Public `https://` and `wss://` URL | ConversationRelay needs `wss://` (verified). Always on through Feb 19 |
| 8 | GitHub public repo | `gh repo create` | Repo with an open source license shown in **About** | Required by the rules (verified) |
| 9 | YouTube | Your channel | Public video under 3 minutes | Required (verified) |
| 10 | SMS (optional) | Console > Messaging > A2P 10DLC (or toll-free verification) | Permission to text US phones | Unregistered US 10DLC texts are **blocked** (Twilio changelog, verified Dec 13). Registration takes days and may need fees. Default: skip SMS, use the spoken debrief and the web report (DECISIONS D7) |

## 5. What it will cost you (from cited prices, Dec 13)
Prices from `twilio.com/en-us/voice/pricing` read Dec 13: inbound local $0.0085/min, outbound $0.014/min, ConversationRelay $0.07/min, recording $0.0025/min, local number $1.15/month. LLM cost not included.

| Use | Minutes | Arithmetic | Cost |
|---|---|---|---|
| One 3-minute trainee call (inbound) | 3 | 3 x (0.0085 + 0.07 + 0.0025) | $0.24 |
| One 3-minute Ring me call (outbound) | 3 | 3 x (0.014 + 0.07 + 0.0025) | $0.26 |
| Phase 4 harness: 30 bot calls, both legs on our account, bot uses `<Say>` (no relay) | 90 | 90 x (0.014 + 0.0085 + 0.07 + 0.0025) | $8.55 |
| Two numbers, Dec to Feb (3 months) | | 2 x 3 x 1.15 | $6.90 |
| Judging buffer: 60 judge calls of 4 minutes | 240 | 240 x 0.081 | $19.44 |

So $25 covers the build. Keep **$20 to $30 of your own money** on the account for judging (matches the research file's $10 to $20 guess, plus margin). Whether ElevenLabs or Deepgram add a separate charge on top of the $0.07 is **not verified**.

## 6. Prizes we can win (Track 2)

| Prize | Amount | Our odds (research file section 15) |
|---|---|---|
| Track 2, 1st | $7,500 | about 7% |
| Track 2, 2nd | $3,000 | about 7% |
| Honorable mention (6, any track) | $1,500 each | about 11% |
| **Any prize** | | **about 23%** if build, harness and video are excellent; divide by 3 if the video or latency is weak |

One project wins at most one prize (verified). Track 1 has the same money but about 3x the entries.

## 7. Judging
Stage 1 is pass/fail: viable, on theme, uses a required Twilio voice path (ConversationRelay, Agent Connect, Media Streams or Elastic SIP Trunking). Stage 2 scores five criteria at 20% each. The rules also say judging **may use automated AI-driven analysis** (verified Dec 13), and that judges are not required to test the project (research file). Write the README and write-up so a machine reader finds every claim with its evidence.

| Criterion | Weight | What earns it here |
|---|---|---|
| Technological Implementation | 20% | ConversationRelay interrupts used as the core mechanic (`utteranceUntilInterrupt` stored as what the trainee heard), turn detection, DTMF star to end, Ring me outbound call, recording on the report, rules-first detector with a release gate, the 30-call harness table |
| Design | 20% | Trainee speaks first, like a real console. Caller talks over you when panicked, calms on short firm commands, counts compressions out loud. Disclaimer, star key, break-character on real emergencies |
| Potential Impact | 20% | One audience (911 trainees and trainers), two AHA numbers (90 s, 150 s), one study (each second before the first compression cut survival odds by 0.8%), one tester quote |
| Innovation / Idea | 20% | Role reversal: about 15 entrants put the AI in the dispatcher's seat; we put it in the caller's. Hidden truth enforced by code, not by prompt |
| Presentation | 20% | Live call in the first 10 seconds, on-screen clock with 90 s and 150 s lines, the counting caller, the report quoting a protocol line, the metrics table for 5 seconds |

## 8. Submission checklist
- [ ] Working agent on a Twilio number (and the Ring me page so judges need not dial)
- [ ] Text description: what it does, who it is for, how it uses Twilio (draft in `docs/presentation/SUBMISSION_WRITEUP.md`)
- [ ] **Public repo** with all code, assets, setup steps, and an **open source license visible in the About section**
- [ ] **Public YouTube video under 3 minutes**, live call in the first 10 to 15 seconds, project running on its intended device (a phone)
- [ ] Testing instructions: the phone number, the Ring me access code. **Free and unrestricted for testing until the judging period ends (Feb 16)**
- [ ] Architecture diagram (optional; include it: `docs/ARCHITECTURE.md`)
- [ ] Everything in English
- [ ] Pre-existing work statement: "Built Dec 13, 2026 to Jan 25, 2027. No prior code. No employer material."
- [ ] Submitted by **Mon Jan 25, 12:00 PM Chicago**; then dial the number from a different phone and carrier
- [ ] Account balance topped up for judging; server stays up through Feb 19

## 9. Rules and gotchas
- **Trial accounts cannot use ConversationRelay** (rules, verified). Promo code or paid account.
- **AI/ML addendum** must be accepted in the Console before ConversationRelay runs (onboarding page, verified).
- **Turn Detection is not PCI compliant or HIPAA eligible** (verified). Synthetic scenarios only; never real patient data.
- **Judges may not call.** The video must stand alone.
- **Pre-existing projects** only if significantly modified after Dec 1, with an explanation (verified). Ours is new.
- **Marketing license:** entrants grant Twilio a broad license to use the video, description and visuals, plus name and likeness for promotion (research file; read the rules text yourself before you accept).
- **Eligibility:** age of majority; not residents of Brazil, Quebec, Russia, Crimea, Cuba, Iran, North Korea or other sanctioned places; not Twilio or Devpost staff or family (verified). A U.S. adult not employed by them qualifies.
- **One prize per project** (verified).
- **SMS to US phones needs A2P 10DLC registration** or toll-free verification; unregistered 10DLC texts are blocked with error 30034 (verified on Twilio's changelog and docs). The research plan assumed an SMS scorecard; we make it optional.
- **Recording consent:** Illinois requires every party's consent to record a call. The disclaimer says "This call is recorded for your training feedback" before the scenario starts.
- **Outbound calling abuse:** a public "ring me" button can be used to call strangers. Access code, allowlist, rate limit, and never emergency or short codes (`safety.validate_ring_target`).
- Disputes go to individual arbitration under New York law (research file).

## 10. Corrected facts (versus the research file)
| Research file said | Checked Dec 13 | Effect |
|---|---|---|
| SMS scorecard within 30 s of hang-up (must-have) | US 10DLC SMS is blocked unless A2P registered | SMS moved to nice-to-have; spoken debrief + web report are the must-have (D7) |
| "Request before Dec 23 or wait until after Jan 4" | Resources page: requests around Dec 20 should still arrive within 3 business days | Same advice: request today |
| Judging ends Feb 16, 5 PM PT | Rules section 1 confirms Feb 16, 5:00 PM PT (re-checked Dec 13) | Feb 16, 7 PM Chicago; keep the server up to Feb 19 |
| Not mentioned | Judging may use automated AI-driven analysis | Write the README for a machine reader too |
| Not mentioned | ConversationRelay defaults: ElevenLabs TTS, Deepgram STT, `interruptible="any"`, `reportInputDuringAgentSpeech="none"` | Used as defaults in `adapters/twilio/twiml.py` |
| "Trainee speaks first" (design) | `welcomeGreeting` is optional (verified) | Disclaimer in `<Say>` before `<Connect>`, no greeting |

## 11. Sources
Rules `twilio.devpost.com/rules`, overview `twilio.devpost.com`, resources `twilio.devpost.com/resources`, ConversationRelay docs (overview, onboarding, WebSocket messages, TwiML noun, turn detection), Twilio voice pricing, A2P 10DLC docs and the Sep 2023 changelog. Full URL list in `docs/SPONSOR_TECH.md` and `docs/research/original-research.md` section 17.
