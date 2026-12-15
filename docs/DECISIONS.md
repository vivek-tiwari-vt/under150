# Decisions

Each decision lists what was measured in this pack (**ran**) and what was taken from a source (**cited**), or says **not measured**. Benchmarks ran on **Sun Dec 13, 2026** in a Linux x86_64 sandbox (kernel 6.18), 4 CPUs, Python 3.13.18, rapidfuzz 3.14.7, FastAPI 0.168.0, Starlette 1.10.0, Pydantic 2.14.4, httpx 0.29.0, twilio-python 9.14.0 (cross-check only). Rerun on your machine: `uv run python scripts/bench/<name>.py`.

## D1. Track 2 (Voice-First NPC), not Track 1
- Same prize money per track. Track 2 is about a quarter of public entries and most are games with no impact story; Track 1 holds about 15 dispatch and incident bots that judges might lump us with.
- **Evidence:** cited (research file sections 2 and 15: GitHub repo count Dec 13, odds arithmetic). Not measured here.

## D2. Event detection: rules first ("hybrid"), LLM only as a flagged fallback
Scored on `evals/seed_cases.jsonl`: 15 labelled calls, 133 trainee turns (`scripts/bench/spike_detector.py`, **ran**). "False credits" = scored events the trainee did not do. "Interval mismatches" = a recognition or first-compression time invented or lost. Timer error = largest gap between detected and labelled AHA times.

**First run** (question = clause ends with "?"):
| Strategy | Recall | Precision | False credits | Interval mismatches | Max timer error | Median per turn |
|---|---|---|---|---|---|---|
| keyword | 0.934 | 0.869 | **14** | 1 | 27.0 s | 4.3 µs |
| fuzzy (partial_ratio 85) | 0.702 | 0.833 | **15** | 7 | 42.0 s | 39.9 µs |
| regex (clause-aware) | 0.942 | 1.000 | 0 | 1 | 0.0 s | 12.1 µs |
| hybrid (STT fix + regex) | 0.959 | 1.000 | 0 | 0 | 0.0 s | 19.1 µs |

**What the first run taught us:** speech-to-text often drops the question mark, so "Is he awake" was not seen as a question. Revision v2: a clause that starts with an auxiliary verb (is, does, has, are...) is a question too; "one, two, three" is matched across commas.

**Second run (v2, the numbers to quote):**
| Strategy | Recall | Precision | False credits | Interval mismatches | Max timer error | Median / p95 per turn |
|---|---|---|---|---|---|---|
| keyword | 0.934 | 0.869 | **14** | 1 | 27.0 s | 4.4 / 10.2 µs |
| fuzzy | 0.702 | 0.833 | **15** | 7 | 42.0 s | 40.4 / 61.7 µs |
| regex | 0.975 | 1.000 | 0 | 1 | 0.0 s | 13.8 / 26.6 µs |
| **hybrid** | **1.000** | **1.000** | **0** | **0** | **0.0 s** | **20.3 / 39.3 µs** |

**Third run (Dec 14, 2026, issue #15, pack rules).** `seed_cases.jsonl` grew to 27 calls, 241 turns: one good and one collision call per pack, a cardiac cross-talk call (`pack-cross`) and `holdout-r1`. `src/under150/domain/detector.py` gained 22 pack rules (`PACK_RULES`, each named, each tied to a line on `data/cards/<type>.csv`); the eval now also counts `pack_false_credits` (a checklist line ticked for a step not taken) and fails above 0. `--engine src`: recall 1.000, precision 1.000, false credits 0, pack false credits 0, interval mismatches 0, timer error 0.0 s. A blind held-out set of 10 pack calls, 107 turns, written by a second model that never saw the rules, scored **recall 0.875, 3 false credits, 2 pack false credits** on first run. All 3 false credits came from the older `apt` rule (the word "apartment" in "stay in your apartment"), so `apt` now needs an ask for the unit. Those turns were then added as `holdout-r1` and fixed, so that set is no longer blind. The spike strategies have no pack rules, so `--engine spike` now fails on recall (hybrid 0.69); the bench table above is kept as the cardiac-only record.

**Second blind set (Dec 14, 2026):** 12 calls, 132 turns (4 cardiac, 8 pack, with echo-backs such as "okay, so he has a knife" labelled `[]`), scored once, unfitted: **recall 0.905, false credits 1, pack false credits 5, interval mismatches 1**. The one scored false credit ("stay low to the floor, below the smoke" read as the CPR floor instruction) was fixed and added as `holdout2-r1`; after that the set reads recall 0.905, false credits 0, pack false credits 5. The 5 pack false credits are left open: 3 echo-backs credit an `asked_*` rule, 1 is "can he talk to you?" asked of a cardiac patient, 1 is "keep repeating the back blows" also ticking back blows.

- **What broke keyword and fuzzy:** "That's not normal breathing" scored as *asking* about breathing; "Don't push on his chest yet" scored as a push instruction; fuzzy matched "Is he breathing?" to "Is he breathing normally?" and gave credit for the AHA question the trainee never asked.
- **Why it matters:** a false credit teaches a trainee that a missed step was fine. That is the one error a training tool must not make.
- **Honest limit:** the rules and the 15 cases were written by the same author on the same day, so 1.000 is an upper bound, not a forecast. The Phase 4 harness (30 real calls through real Deepgram STT) is the held-out test. Expect recall to drop; the bar is 0.95 with zero false credits.
- **LLM fallback:** for turns no rule matches, an LLM may propose an event. It is stored as `detector=llm` and never grants scored credit without trainer review. Its latency and accuracy are **not measured** (no key here). **Not built** as of Dec 15: no turn is sent to an LLM for classification.
- **Opening complaint (Dec 15):** new rule `what_happened` -> `asked_what_happened`, on no card and never scored: it releases each caller's first complaint (`docs/SCENARIOS_REVIEW.md`). 15 eval turns that ask it were labelled `[]` because the event did not exist; they now carry it, and 3 calls were added (`complaint-*`). `--engine src`: 91 calls, 432 turns, recall 0.998, precision 0.989, false credits 0, pack false credits 0. `--engine spike` leaves the 5 complaint labels on its calls out (the frozen strategies have no rule for it): recall 0.978, PASS. Bench table (`spike_detector.py`, all cases): hybrid recall 0.449 -> 0.443, false credits 19 unchanged.
- **Drift (Dec 14):** the bench strategies in `spike_detector.py` are frozen at this decision; `domain/detector.py` has moved on (echo gate D17, the "where are you now" lookahead). Re-run Dec 14: the bench output is unchanged, so compare the live detector with `run_evals.py --engine src`, not the bench table.

## D3. Caller replies: filler line at once, then stream LLM tokens
In-process WebSocket, 29 measured turns per design (`scripts/bench/spike_turn_latency.py`, **ran**). The LLM is **simulated**: 450 ms to first token, then 24 tokens at 20 ms. The real detector runs on every turn.
| Design | First frame p50 | First frame p95 | Whole line sent p50 |
|---|---|---|---|
| batch (one `text` frame) | 915.2 ms | 916.5 ms | 915.2 ms |
| stream (token frames) | 451.3 ms | 451.9 ms | 924.8 ms |
| **filler + stream** | **0.5 ms** | **0.8 ms** | 925.4 ms |
- Our server's own overhead, detector included, is about 1 ms per turn (451.3 ms minus the 450 ms simulated wait). Latency is the LLM and Twilio, not our code.
- A panicked caller who says "Okay, okay," at once and then keeps talking sounds real. Batch adds the whole generation time before any sound.
- **Safety comes before speed:** the caller-line guards (the Safety Law, `safety.py`) need text to check, so after the filler the server sends the LLM output **one guarded sentence at a time**, never raw tokens. That sits between the stream and batch rows above.
- **Not measured:** Twilio TTS time to first audio, Deepgram end-of-speech delay, real LLM time to first token. Phase 1 logs all three per turn; the research target is p50 under 1.2 s from end of trainee speech to first caller audio.

## D4. Disclaimer in `<Say>` before `<Connect>`; clock starts at the `setup` frame; no welcome greeting
- `welcomeGreeting` is optional (**cited**, TwiML noun page, verified Dec 13). Without it the trainee speaks first, as in a real center.
- A `<Say>` before `<Connect>` always plays in full and cannot be talked over; the scenario cannot start until it ends. So t0 = `setup` is a clean, repeatable start.
- **Event time = arrival of the `prompt` frame.** That is the END of the trainee's sentence plus end-of-turn wait (turn detection `turnMinSilence` default 300 ms, `speechTimeout` default 2000 ms: **cited**, turn detection page). Every event is late by about the same amount, so the two AHA times are slightly conservative. With `includeInPrompt="turn-state"` the `turnState` field may let us stamp the start of speech; **not verified** whether partial prompts arrive early enough. Phase 4 measures the bias on real calls.

## D5. Citations: direct event-to-line mapping; BM25 only suggests for uploaded cards
12 debrief topics against our card and a fictional center card worded differently that has no callback line (`scripts/bench/spike_citation.py`, **ran**).
| Method | Our card top-1 | Center card top-1 | Abstains on the missing topic | Lowest correct score vs missing-topic score (center card) | Median per lookup |
|---|---|---|---|---|---|
| rapidfuzz token_set_ratio | 12/12 | 8/11 | no | 47.6 vs 42.7 | 73.0 µs |
| TF-IDF cosine | 12/12 | 9/11 | no | 25.7 vs 25.8 | 104.5 µs |
| **BM25** | 12/12 | **10/11** | no | 2.1 vs 2.1 | 100.1 µs |
- No method can tell "this card has no such line" from a weak true match: the score ranges overlap. Automatic retrieval would sometimes quote the wrong line, which breaks Law 1.
- **Decision:** our default card carries an `event` column, so citations are a lookup. For an uploaded card, BM25 suggests a line per event and the trainer confirms the mapping once (US7). The debrief only ever cites confirmed mappings, or says "no matching line on your card".
- Limit: 12 queries, 2 cards. The queries were written knowing our own card's wording, which flatters the 12/12.

## D6. Store: SQLite on the host's disk
- One trainee, a few hundred calls. Stdlib `sqlite3`, no extra service. Switch to Postgres only if more than one instance runs.
- **Evidence:** judgement; not measured.

## D7. Debrief channel: spoken debrief + web report; SMS only after A2P approval
- Unregistered US 10DLC texts are blocked (error 30034) since Sep 1, 2023 (**cited**, Twilio changelog, verified Dec 13). A2P 10DLC registration involves brand and campaign vetting with no timeline on the docs page (**cited**).
- The research plan's "SMS within 30 s" is replaced by a spoken debrief on the same call (`<Connect action>` returns `<Say>`) plus the web report link read out and shown on the Ring me page. SMS stays a nice-to-have behind `SMS_ENABLED`.

## D8. Signature validation: our 25 lines, cross-checked against the official SDK
- `adapters/twilio/signature.py` agreed with twilio-python 9.14.0 `RequestValidator` on **400/400** checks (200 random tokens and URLs, wss and https, with and without params and ports), and rejected every tampered signature (`scripts/bench/check_signature_vs_sdk.py`, **ran**).
- Keeps the twilio package out of runtime dependencies (REST calls use httpx). If Phase 3 needs more of the SDK, adding it is fine.

## D9. Voice and speech providers: ElevenLabs TTS, Deepgram STT, turn detection on
- ConversationRelay defaults are ElevenLabs (TTS, default voice `UgBBYS2sOqTuMpoF3BR0`) and Deepgram (STT, `nova-3-general` model) for new accounts (**cited**, TwiML noun page, verified Dec 13).
- `hints` carry CPR words and street names. Turn detection on (`turnDetection="true"`); not HIPAA eligible or PCI compliant (**cited**, verified), acceptable because all data is synthetic.
- Pick Teresa's voice from the Twilio voice configuration page in Phase 1: **not verified** which ElevenLabs voices are offered.
- **Cost (cited, pricing page Dec 13):** ConversationRelay $0.07/min. Whether ElevenLabs adds a separate charge: **not verified**.

## D10. Hosting: always-on Render or Fly.io
- ConversationRelay needs a public `wss://` URL (**cited**, onboarding, verified). A sleeping free tier adds a cold start to the first ring, and judges test for 12 days.
- **Evidence:** cited for wss; platform choice is judgement; not measured.

## Open decisions for Vivek (reply `go` or `ship defaults`)
1. **LLM provider for the caller.** Default: the provider of the official Python starter kit (Gemini, `rishabkumar7/twilio-cr-gemini-python`), behind `LLM_BASE_URL` so it can change in one line. Phase 1 logs time to first token; switch if p50 is over 600 ms.
2. **SMS scorecard.** Default: **skip** A2P registration; spoken debrief + web report.
3. **Ring me access during judging.** Default: one access code printed in the Devpost testing instructions, no allowlist, 3 calls per 10 minutes, emergency and short codes always refused.

## D11. Scenario packs beyond cardiac arrest (Vivek, Dec 13)
- Six call types: cardiac arrest (the scored core, AHA 90 s / 150 s) plus choking, stroke, overdose, structure fire and domestic violence. Ten new synthetic scenarios, two per pack, each built around a different trap (`data/scenarios/`). Cards in `data/cards/<call_type>.csv`; the cardiac card `data/protocol_card.csv` is unchanged.
- **Sources (read Dec 13 unless marked):** AHA 2025 CPR and ECC Guidelines release (choking: alternate 5 back blows and 5 abdominal thrusts; opioid overdose signs); American Stroke Association B.E. F.A.S.T. page; NFPA home fire escape planning page; "Dispatch/9-1-1 Questions to Ask When Responding to Domestic Violence Calls" (DOJ Office on Violence Against Women grant, LETTAC). **Checked Dec 14 (primary pages opened):** CH3 now cites American Red Cross "Adult/Child Choking" and reads "cannot speak, cry or cough" (the old "or breathe" is not in the source). ST6 cites StatPearls "Acute Stroke: Evaluation and Management" (last-known-well time, the time a wake-up patient went to sleep normal). OD7 cites MedlinePlus "Naloxone Nasal Spray" and CDC "About Naloxone", reworded to "use it as the instructions in the package say". DV9 cites the Saint Paul Blueprint for Safety 911 call-taker policy ("keep the caller on the line until an officer is on the scene" when safe).
- **Guidelines used for scoring:** APCO/NENA ANS 1.107.1-2015 (QA/QI program standard) includes sample call-taking review forms for Police, Fire and EMS calls with interview questions and example point weights (read Dec 13 by keyword search of the full text, not cover to cover). It is the scoring base for every pack (D15). Centers also use their own cards or licensed protocols (IAED, APCO guidecards); we do not reproduce those. NENA-STA-020 call answering times (search result only, not read) measure the center, not the trainee, so they are not used.
- **Scoring:** a pack call gets a checklist debrief (required events met or missed, each citing its card line) and a location-first order note. No time targets outside cardiac arrest, because none are cited. Pack events are outside `SCORED_EVENTS` until each has detector rules and labelled eval turns that pass the release bar (`tests/test_call_types.py` pins this).
- **Cost and pushback:** the scenario data is cheap; the detector rules and labelled calls per pack are the expensive part (about the effort of Phase 2 each). Cardiac arrest stays the demo, the clock and the release bar. Pack scoring is cut before any cardiac feature (ROADMAP cut order: after the nice-to-haves, before F10).
- **Guard limit found:** `caller_line_violation` rejects a natural overdose question such as "should I give him the Narcan?" (drug name plus give). Fallback lines cover it today; revisit the guard red-first in Phase 3 so a caller may ASK about a drug without being blocked.
- **Left out on purpose:** suicide or crisis calls (a real person in crisis may dial a practice line), active assailant, child patients (Safety Law), intruder and traffic crash (no public source found that we read).
- **Fixed copy change:** `NOT_A_PROTOCOL` now reads "Practice feedback based on public guidance. Not a certified protocol. Your center's card wins." (red first: `tests/test_banned_words.py`).
- **Fixed Dec 13:** scenarios s1 to s3 used real Chicago street names with house numbers. Renamed to invented streets (4120 North Larkhaven Avenue, 2209 West Ambrose Road, 5530 South Tolliver Street), keeping the house numbers so the hidden-fact guard tests still match on digits. The eval seed calls never contained the street text, so they did not change. `tests/test_call_types.py::test_no_real_chicago_streets` pins it.

## D12. Browser call with the Twilio Voice JavaScript SDK, simulator kept
- The resources page recommends testing from the browser with the Voice JavaScript SDK: cheaper than phone calls, and judges can use the same page (read Dec 13). A real call through ConversationRelay shows the actual product; the typed simulator does not.
- The simulator (US9) stays: it is the only path with no Twilio credentials, `docs/SAFETY.md` law 3 and the latency pivot depend on it.
- **Not verified:** Voice JS SDK access token setup and cost per browser minute. Read the SDK docs before Phase 4.

## D13. Trainee memory is a must-have
- The Track 2 tips name "remembers past conversations" and the overview asks for an experience "people want to call back" (read Dec 13). US10 moves from nice-to-have to Phase 3 and off the cut list. Storage stays the hashed number plus scenario ids, events and times.

## D14. "Never breaks character", with one exception
- The Track 2 tips say a great character never breaks character. Ours breaks only on the Safety Law triggers. The PRD section 8, README and video state: in character for everything a trainee does, one safety exception. An AI-assisted judge reading the README should find that sentence next to the break-character test.

## D15. QA review weighted by the APCO/NENA sample forms
- `domain/qa.py` reviews one call against the form for its call type: EMS (cardiac arrest, choking, stroke, overdose), Fire (structure fire), Police (domestic violence). Items and example weights from the standard's sample forms (`data/qa_forms.csv`): for example verified address 200, callback 30, weapons 80, offender's location 25, occupants told to get out 25.
- Only items we can hear in the trainee's words are modeled (15 of about 45 form lines). CAD skills, caller name, tone and "answered within 3 seconds" are left out: a practice call has no CAD and no ring time.
- An item counts only when the scenario tests it (its `required_events`, or the cardiac scored events); address and callback always count. Score = earned points / applicable points, as the sample forms show it.
- The standard marks these forms informative: the weights are examples, and a center's own form wins. The report says so. LLM-detected events earn nothing (`tests/test_qa_review.py`).
- Pack calls show the QA review badged "Practice review, not scored" until their events have detector rules and labelled eval turns (D11).

## D16. Public repo contents and license
- MIT license (the rules require an open source license shown in the repo's About section). Change before the first push if you prefer Apache-2.0.
- Never published: `.claude/`, `CLAUDE.md`, `LAUNCHPAD.md`, `.env`, local tool output (`.gitignore`). The Safety Law and the three design laws are public in `docs/SAFETY.md`.

## D17. Echo-backs earn no credit; the pack checklist stays unscored (Dec 14, 2026)
- **Problem:** a trainee repeating the caller ("okay, so he has a knife") ticked checklist asks such as `asked_weapons`.
- **Fix, deterministic, in `domain/detector.py`:** `detect()` takes the caller's line just before the turn (the session passes what the caller said, or was heard saying). A clause with no question or command form that restates it (60% of its content words) earns no ask or pack credit. Pack asks also need a question, wh-, command or ask frame ("tell me", "check if"). A clause that starts "don't", an "if" clause (through the next comma), "in a minute/sec", "wouldn't/shouldn't/won't" and "you're doing ..." acknowledgements earn no instruction or recognition credit.
- **Metric change:** `pack_false_credits` now counts only events on the call's own card (an off-card event ticks nothing the trainee sees); off-card extras print as `pack_extra_off_card`. Old-detector rows below are re-run with the new metric. The seed set passes partly because of this: `pack-cross@8` ("Where is he, on the bed or the floor?" on a cardiac call) credits `asked_suspect_location`, which is off the cardiac card.
- **Blind sets** (Sonnet writers given card lines and scenario names only, never the rules; files kept outside the repo). A and B were then fitted; C was run once as the final check.

| Set | Labels | Old rules: recall / scored FC / pack FC | New rules: recall / scored FC / pack FC |
|---|---|---|---|
| A, 24 calls, 216 turns | raw | 0.891 / 2 / 19 | 0.978 / 1 / 4 (first fix) |
| B, 25 calls, 251 turns, first run | raw | 0.818 / 5 / 15 | 0.835 / 5 / 4 (first fix) |
| B after round 2 | independent adjudication | 0.818 / 2 / 13 | 0.973 / 0 / 1 |
| **C, 36 calls, 309 turns, first run** | raw | **0.752 / 5 / 15** | **0.846 / 8 / 7** |

- **Decision: pack checklists stay unscored** ("Practice review, not scored"). The bar is 0 scored and 0 pack false credits and recall >= 0.95 on a fresh blind set; set C missed it. After C, more classes were fixed: an "if" clause through the next comma, "in a sec", acknowledgements, and echo/acknowledgement gates on the scored floor, hands and push steps. C's scored false credits went from 8 to 3. Two are label disputes ("keep pushing", which five other blind labels count as a push; "is there a unit number", which the label policy counts as an apartment ask). One is real: "Where are you now?" asked inside a burning house credits the scored address ask. C's fixed turns were folded in as `blindC-*`, so C is no longer blind. Reopen with a fresh blind set D and an independent adjudicator.
- **Follow-up (Dec 14):** the real one is fixed: "where are you" followed by "now", "right now", "in the", "inside" or "standing" asks where the caller stands, not the address (seed case `fire-where-now`). The two disputes were re-read against the label policy by the fixing session (not an independent adjudicator) (`policy.md` rules 1 and 5) and both go to the detector: C-4@94 "Keep pushing, don't stop till they arrive" gives the push instruction now (rule 1; C-3@76 labels the same words a push), and C-10@13 "Is there a unit number or a floor?" explicitly asks for the unit (rule 5 makes that `asked_apartment`). So set C, re-scored with those two labels fixed, has 0 scored false credits left (recall 0.847, pack false credits 7, interval mismatches 2: still below the bar); it is still fitted, so this does not reopen pack scoring.
- **Also worth knowing:** set C found scored false credits on the cardiac core, which is timed and scored today ("we'll get him on the floor in a sec", "if he stops breathing completely, we start CPR", "you're doing compressions, good"). Those classes are fixed; recall on clipped speech ("Floor. Flat. On her back.", "Number?", "Where exactly?") is the main gap left.

- **Reopen attempt, Dec 15, 2026 (sets E and F): the bar was not reached; packs stay unscored.**
  - **Sets:** two fresh blind sets of pack calls only (choking, domestic violence, overdose, stroke, fire; 30 calls each, every pack scenario), written by two separate Sonnet writers given the five pack cards, the scenario names and the label policy, never the rules. Each set was then labelled by an independent adjudicator from the unlabelled turns, plus a second blind pass for the cardiac-card instructions (floor, hands, push, count, continue), because the first brief left the cardiac card out. Unit-only asks ("Which unit?", "house or apartment?") were mapped from `asked_address` to `asked_apartment` by script on both sets, as rule 5 reads. Files: `evals/blind_packs_E.jsonl`, `evals/blind_packs_F.jsonl`.
  - **Protocol, written before any F row was read:** fit on E only, then run F once; bar 0 scored and 0 pack false credits and recall >= 0.95; no label disputes settled after the run; if F misses, packs stay unscored.

| Set | Run | Recall | Scored FC | Pack FC | Interval mismatches |
|---|---|---|---|---|---|
| E, 30 calls, 255 turns | first (blind) | 0.803 | 0 | 8 | 0 |
| E | after one fitting round (fitted) | 0.960 | 0 | 0 | 0 |
| **F, 30 calls, 242 turns** | **once (blind)** | **0.826** | **2** | **9** | **1** |

  - **Command:** `uv run python scripts/run_evals.py --engine src --cases evals/blind_packs_F.jsonl` (FAIL by design until a later fitting round; set E PASSes the same command).
  - **Why F missed** (from the 32 miss rows and 11 false-credit rows of that run):
    - Misses: informal openers ("911, hi, where at?", "where's it at?"); lists broken by commas ("back, belly, back, belly, five each", "arms up, both of em, either one drop?"); paraphrases the rules lack ("how can I reach you? What's the best number?", "your cell number", "Number you're calling on?", "use it like the box says", "When was he last, you know, normal", "you're safe over there, door locked?", "Do you know where the person ... is"); floor without the word ("lay her down", "down on the floor, CPR time" in one clause list). A few labels credit conditional or acknowledging lines that the policy would not ("if you can safe, close doors", "You shut the door behind you? Next time, close it").
    - False credits: deferral shapes E did not have ("I wouldn't do thrusts yet, let's see what the back blows do", "Next would be five thrusts, but wait", "I'm not going to have him raise his arms yet"); a question about a step ("Should we check if he's breathing normally? Is that something we do?", scored on cardiac calls); "Can you get out the door?" read as the get-out instruction; an acknowledgement ("You're in your bedroom with the door shut, good"); "anyone else outside with you" read as asking who is inside (a false credit the E fit added); "And you said he's gasping?" (a confirming question labelled as nothing). Two are inconsistent between adjudicators ("close the door, towel at the bottom" on a trapped call: close-doors in E, nothing in F), left as labelled.
    - After the run, two engine fixes, red first as `blindF-*` seed rows (so F is fitted from here): the inside ask skips "outside", and the conscious and breathing asks skip "should we check ..." like the pack rules. Neither changes the verdict.
  - **Unit rule:** 7 turns on E and 6 on F had `asked_address` replaced by `asked_apartment` by script (a relabel that favours the detector, which counts unit-only asks as apartment asks). A unit ask in a turn that also names the street ("402 Pell Street. What's the apartment number?") kept the adjudicator's `asked_address`.
  - **Weaknesses:** writers and adjudicators are one model family; E and F's adjudicators saw the writer's call category (textbook, messy, trap); the cardiac pass on F named four of its rows in its report before F was run.
  - **Next:** F is now a fitted set. A reopen needs a fitting round on F and a fresh set G run once, ideally with a human adjudicator.

## D18. Offline harness: 30 scripted calls through the simulator engine (Dec 14, 2026)
- **What:** `scripts/harness/run_harness.py` sends each script in `evals/harness_scripts.jsonl` through `/api/sim/start`, `/turn`, `/end` and `/api/report` in process (temp database, no LLM key, fixed fallback caller lines), and scores each turn with the `run_evals` definitions. It writes `docs/HARNESS.md`. `--live` (Dec 15) places one real call: `run_harness.py --live --case s1-good` has a second Twilio number (`HARNESS_FROM_NUMBER`) call the line and speak the case with `bot_twiml.py`, waits for the end, finds the line's inbound leg, reads `/api/calls/by-sid` and `/api/report`, and scores the report by event type (speech-to-text changes turn text and boundaries) with the label clock shifted to the call clock at the first shared event. `--dry-run` prints the plan with no credentials; missing settings exit 2 and print names only. Tested against a faked Twilio (`tests/test_harness_live.py`), not yet against the real one. The file name `evals/harness_calls.jsonl` stays reserved for the 30 real phone calls (#19's phone part).
- **Scripts (set D):** 30 calls (10 good, 10 slow, 10 missed; 12 cardiac, 18 across the five packs, every scenario at least once) written by a Sonnet subagent from the card CSVs, scenario JSON and the label policy only, never the detector or the seed set. Labels are the writer's, not adjudicated.
- **First run, raw** (rules as of 12c850f; labels unadjudicated): recall 0.980, precision 0.992, scored false credits 0, pack false credits 0, interval mismatches 1 -> **FAIL**. Misses: "we need him on the floor" (no floor credit, so a patient on a bed never got a first-compression time: the mismatch), "Number you're on?", "And your number?", "Will he answer you?". Extras: "Does he have a phone number?" (H-26, overdose) credited `asked_callback`, a line on the overdose card that neither false-credit metric gates (callback, count and continue were outside both; apartment and conscious are scored), so it was a real wrong tick the bar could not see; "Did he take anything" on a cardiac call credits the off-card `asked_substance` (left).
- **Fix:** three phrasings added (`need/want him on the floor`, a bare "your number" / "number you're on", "will he answer you"), red first as seed case `harnessD-fitted`; and "does he have a phone number" / "his number" no longer credit the callback ask (test in `tests/test_us5_detect_clock.py`). A per-turn diff of `detect()`, main against this branch, over sets A, B, C, the seed and D changes only those turns plus the D17 "where are you now" ones. Second run: recall 1.000, precision 0.992, all false credits 0, mismatches 0 -> PASS, **fitted**.
- **Pack scoring:** on the first run the gated pack lines had 0 false credits and pack-call recall was 0.985, but one shared card line was ticked wrongly (H-26) and the labels are the writer's own, but set D was not independently adjudicated and was written with the label policy, so it is easier than C. D17 still holds; this is evidence for reopening, not the reopen.
- **Metric change (Dec 14, after D18):** `pack_false_credits` (run_evals and the harness) now counts every line on the call's own card outside the scored core, so `asked_callback`, `instructed_count` and `instructed_continue` are gated too. Seed and set D stay at 0; sets A and C gain one each (A 1, B 1, C 8 with this metric). Numbers above this line used the old metric.

## D19. A break-character end says the break line twice rather than risk it unheard (Dec 14, 2026)
- **Problem:** on a real-emergency phrase the socket sends `BREAK_CHARACTER` as `text` and then `end` at once. If Twilio ends the session before the line has played, the caller never hears "hang up and dial 9 1 1" (Safety Law). Unverified until a live call.
- **Decision:** keep speaking it on the socket, and `/twiml/after` also `<Say>`s `BREAK_CHARACTER` then hangs up, with no debrief and no scorecard. Hearing it twice is acceptable; not hearing it is not.
- **#9 criterion, reworded:** "`/twiml/after` speaks the debrief; a `break_character` end says `BREAK_CHARACTER` and hangs up, with no debrief." Test: `tests/test_twiml_after.py::test_break_character_says_the_break_line_then_hangs_up`.

## D20. Browser call: stdlib token, SDK from a CDN, Ring me's gate (Dec 14, 2026)
- **Token:** `adapters/twilio/access_token.py` signs the Twilio access token (HS256 JWT, header `cty: twilio-fpa;v=1`, outgoing voice grant to the TwiML App) with the standard library. The `twilio` package is not a dependency and is not added for twenty lines. TTL 10 minutes: the 6-minute call cap plus the debrief, on the assumption that a call stops when its token expires. If a live call shows it does not, the TTL can drop to a minute.
- **Gate:** the PRD puts US12 behind Ring me's access code and rate limit, so `/api/voice-token` shares `_rate_limited` with `/api/ring-me`. One token is one call: `/twiml/voice?kind=browser` refuses a second call from the same `client:` identity for 10 minutes, so the limit on tokens is a limit on calls. One click after the code, not zero: an open token endpoint on a public URL lets anyone spend the credit.
- **SDK:** `web/call.js` loads `@twilio/voice-sdk@2.19.1` `dist/twilio.min.js` from jsDelivr on click, with an SRI `integrity` hash (pinned Dec 14). No build step, nothing vendored. A wrong hash makes the browser refuse the file and the page says the calling library did not load.
- **Break character:** `/api/calls/by-sid` gives no report id for a break-character end, and the page says to dial 911 instead (D19).
- **Not verified offline:** that Twilio accepts the token, that the CDN path serves the bundle, and that the browser leg reaches the relay. The live check is in `docs/FIRST_CALL.md`.

## D21. Drill the miss: replay the stored turns, restart after the cue (Dec 14, 2026)
- **What:** a scored call's report offers its earliest missed or late step. The drill replays the stored trainee lines through a fresh `CallSession.on_prompt` (same detector, `step`, hedges, quiet turns) and appends the stored caller lines, up to the turn whose caller reply is the cue for the step (`domain/drill.py: CUE`). Replaying stored events through `step` alone was rejected: it loses quiet turns and hedges, so panic would differ.
- **Which step:** recognition late (past 90 s, or more than 15 s after the breathing answer, the agonal trap rule), the instruction that completed the set late (past 150 s), or any required step never heard; the one with the earliest cue wins. A missed step whose own cue never came (thrusts with no back blows) defers to the earlier miss. A step with no cue entry restarts from the top.
- **Clock:** the browser clock starts at zero when the cue shows; the server adds `cue_t_ms`, so before and after share one clock and "seconds after the cue" is a fair comparison.
- **Scoring:** the drill is its own stored call (`kind = "drill"`, table `drills`) with one cited item for the step (`drill_feedback`), met with its moment or missed again. Drills are never drilled again and are left out of trainer rates.
- **Not done:** drills on the phone line (a drill runs in the browser simulator only). (Fixed Dec 14: the card id is stored per call in a `call_cards` table, so a drill cites the card the first call was scored on.)

## D22. Caller curveballs: state-machine paths, simulator only (Dec 14, 2026)
- **What:** three cardiac variants with an optional `curveball` field. `s4_hard_to_calm`: panic drops only after two clear, confident commands in a row; any other turn breaks the streak. `s5_dropped_call`: the turn after the caller says he's not waking up, the line drops (fixed system copy, nothing heard or scored); the line stays dead until the trainee calls back (says so: "I'm calling you back"), which works only with the callback number they took; without it they hear a fixed "no callback number" line, and the caller redials 20 s after the drop. The reconnect turn is heard and scored, after the caller's fixed hello. `s6_bystander`: the turn after the address, a neighbor takes the phone, calmer, and knows everything but the caller's own number.
- **Deterministic:** triggered by turns, released facts and the clock passed in, never by rng or the LLM. The speaker switch and the streak live in `scenario.step`, and the dead line in `CallSession.on_prompt`, so `reveal_times` and the drill replay rebuild them. Fixed lines pass the advice, leak, jargon and banned-word checks; break character and star win in every curveball state (`tests/test_curveballs.py`, cases in `evals/curveball_cases.jsonl`).
- **Not new traps:** debrief lines must cite the card (Law 1), and no card line covers "stay with a hard caller" or "take the callback number before the drop", so the variants reuse the existing traps. The drop does teach the callback number: skipping it costs 20 s of dead line.
- **Simulator only:** on the phone the dropped line would be TTS reading a sentence, not a drop, and the neighbor would speak in the caller's voice. `PHONE_IDS` keeps curveballs off the relay. The simulator's caller card still shows the first caller's name after the handover; the log shows the neighbor's.

## D23. Spanish-speaking caller: not built, and why (Dec 14, 2026)
- **Twilio can do the voice side** (ConversationRelay docs, checked Dec 14, 2026): a `<Language>` noun per language with its own TTS and STT provider and voice, a switch-language message mid-session, and a per-token `lang` on text tokens. So a Spanish caller voice and Spanish transcription are not the blocker.
- **The Safety Law is:** `safety.needs_break_character` and the advice, role and jargon guards match English only. A trainee asking "¿es una emergencia real?" would not break character, and an LLM caller giving advice in Spanish would pass the advice guard. Closing that needs Spanish patterns checked by a native speaker, not by us.
- **The scoring can't be honest yet:** the protocol card has no interpreter or language-line step, so under Law 1 the main skill (getting an interpreter on fast) can't be cited. Spanish detector rules plus eval cases we label ourselves would only check our own guesses (circular).
- **Narrow version for later:** a scripted-only Spanish caller (fixed lines, no LLM, each line reviewed), an English-speaking trainee, and "reached the interpreter line" as an unscored checklist item until a center supplies a card line. That needs a native-speaker review of the lines and the Spanish break-character phrases first.

## D24. Trainer gate: per-client backoff plus a global cap (Dec 14, 2026)
- **Problem:** the first gate locked a client IP for 10 minutes after 10 wrong codes. Behind a shared tunnel every visitor has one IP, so one guesser locked the trainer out too.
- **Now:** each client gets 3 free wrong codes per 10 minutes, then waits 1, 2, 4... seconds between tries, at most 30. Across all clients, 100 wrong codes in 10 minutes closes the gate until the window passes. A try made while waiting or capped is refused before the code is compared (constant-time), so waiting never yields a guess. Behind a shared tunnel, a casual guesser costs the trainer up to 30 s; a script that retries the moment each wait ends can take every slot and keep the trainer out for as long as it runs (it is still held to 100 guesses per 10 minutes). Worst case under a spread-out attack: 100 guesses per 10 minutes, then everyone waits.
- **Not done:** honoring `X-Forwarded-For`. Without a trusted proxy anyone can set it, which would hand each guess a fresh address. Marked `shortcut:` in `app.py`.
- **Update (Dec 15):** the counts behind this gate, Ring me's 3 calls per code, the browser token's one call and the card-upload limit now live in SQLite (`rate_hits` in `store/repo.py`), with wall-clock times. The stored key is an HMAC of the access code or client IP under `SERVER_SALT`, never the raw value. Before this they were in process memory, so every restart or redeploy handed out fresh tries. Uses older than 10 minutes are deleted on each new one. Test: `tests/test_rate_persist.py` (red before the change).

## D25. Re-score audit: every stored call replays to the same score (Dec 14, 2026)
- **What:** `uv run python -m under150.store.rescore [--db PATH]` replays each scored call's stored transcript through a fresh engine (`drill.replay`: detector, `step`, hedges, curveballs) and compares the rule events (type, time, rule id) and the clock with what was stored. Output: `calls`, `identical`, and a `drift` list naming what moved (`stored_only`, `replayed_only`, `clock` as [stored, replayed]).
- **Why:** it checks Law 2 on stored data, not just in tests: the score is a function of the words said, with no LLM and no randomness in it. After a detector change, the same command lists exactly which past calls would now score differently, so a rule change is reviewed against real calls before it ships.
- **Measured (Dec 14):** 101 of 101 calls identical. These were the 67 seed eval cases, the 30 harness scripts and the 4 curveball cases, all placed through the simulator API. The test suite adds a dropped call, a bystander, a pack call and a drill.
- **Left out:** failed, silent and break-character calls (nothing is scored or kept), plus `llm` and `manual` events (not the engine's). The audit uses the default card; citations don't change events or the clock.
- **Update (Dec 15, audit):** the gate now covers all three routes that take the access code: `/api/ring-me`, `/api/voice-token` and `/api/trainer`. Before this, wrong codes on Ring me or the token route were never counted, which made them an unlimited guessing oracle for the code that also opens the trainer view. A wrong code on any route now counts against the client and the global cap on all of them (`api/app.py: _gate`).

## D26. Default host: Render, one Docker web service with a disk (Dec 15, 2026). Reversible.
- **Choice:** `render.yaml` (a Render Blueprint) plus a plain `Dockerfile`. This is a default, not Vivek's pick. The Dockerfile has nothing Render-specific (it binds `$PORT`, reads `/healthz`, writes the db under `DATABASE_PATH`), so moving to Fly.io means writing one `fly.toml` (a `[mounts]` volume, `[http_service]` with machines never stopped) and copying the env values over. Nothing is signed up for or deployed.
- **Why Render for the default:** one file creates the service, the disk and the env prompts from the Dashboard; its docs say web services accept inbound WebSockets; a paid plan never sleeps (a free one spins down after 15 idle minutes and loses local files, which would wipe the db and add a cold start to a judge's first ring, see D10).
- **What the docs said (read Dec 15, render.com/docs: blueprint-spec, disks, free, websocket, deploys):** `runtime: docker`, `healthCheckPath`, and `disk: {name, mountPath, sizeGB}` are Blueprint fields; a disk needs a paid instance and turns off zero-downtime deploys; the smallest paid web plan id is `0.5c-512mb`; `PORT` defaults to 10000; `sync: false` prompts for a secret at creation; `generateValue: true` makes a random value once.
- **Cost:** a paid plan plus a 1 GB disk, billed monthly while it runs; check Render's pricing page before creating it. Not measured.
- **Known limits:** one instance, one worker (relay sessions live in the process, the db is one SQLite file). Each deploy restarts the line, so an in-progress call drops: deploy outside judging hours. Behind Render's proxy every visitor reaches the app from the proxy's address, so the access-code backoff (D24) is shared by all visitors; that shortcut is unchanged.
- **Checked offline:** the image could not be built here (no Docker on this machine). Its steps were run by hand on a clean `git archive` copy: `uv sync --locked --no-dev`, then the image's start command with `PORT` and `DATABASE_PATH` set. `/healthz` returned 200, `/practice.html` returned 200, an unsigned WebSocket handshake to `/ws/relay` reached the route and was refused with 403 as designed (so the WebSocket library is in the image), and a wrong-code count written before a server restart was still counted after it.


## D27. Retention purge and one shared LLM client (Dec 15, 2026)
- **Retention:** `store/repo.py` `purge(conn, days, now)` deletes calls started more than `RETENTION_DAYS` days ago (default **0**, which keeps everything; it keys on `calls.started_at`, UTC), with their transcript, events, feedback, contests, card link and recording id; a drill call goes with the call it drills. Trainees left with no call and rate-limit rows older than a day go too. Uploaded cards and their lines stay: they are a trainer's, not call data. One transaction. It runs at every server start (a failed purge is logged, the line still starts) and from `scripts/purge_old_calls.py`. Tests: `tests/test_retention.py`, red first.
- **Why off by default (changed Dec 15 from 60):** with 60 days and a purge at every start, a call made on Dec 16 turns 60 days old on Feb 14, inside judging (Feb 4 to 16), so a restart would delete the first live calls and the reports cited when the live issues were closed. Retention stays off until after winners are announced on Feb 19; then set `RETENTION_DAYS`. `tests/test_retention.py` restarts the server every hour from Dec 15, 2026 to Feb 20, 2027 with the default and asserts a Dec 15 call survives, and that a purged report answers 404 on every route (the page shows "No report with that link").
- **Not deleted:** the recordings themselves live in Twilio; the purge drops only our `recording_sid`. How long Twilio keeps them, and how to delete them there, was not checked.
- **Shared LLM client:** `adapters/llm/caller.py` keeps one `AsyncOpenAI` per endpoint, key and event loop, with the same 6 s timeout and no retries, so a turn reuses an open connection. The app's lifespan closes it on shutdown (`await client.close()`, as the SDK README says: garbage collection cannot await the cleanup). Test: three turns, one TCP connection (`tests/test_llm_client_reuse.py`, red first: it saw 3).
- **Measured:** `scripts/bench/llm_client_reuse.py`, 50 turns per arm against a local TLS fake endpoint, three runs: time to first token median 2.31, 2.33, 2.37 ms with a new client per turn; 0.66, 0.67, 0.67 ms with the shared client (p95 2.75 to 4.12 ms vs 0.77 to 0.85 ms). Loopback has no network round trip, so this is the handshake's local cost only; against a real provider each new connection also pays TCP and TLS round trips, which were not measured. The "before" arm builds its client outside the timer, so it understates the old cost.

## D28. Calming: points per turn, pace set per scenario (Dec 15, 2026)
- **What:** `domain/scenario.py` `step` gives each confident trainee turn calming points: a clear command 2, a protocol question or a reassurance ("help is on the way", "you're doing great", `session.REASSURE`) 1. Panic drops by 1 when points in a row reach `2 * calm_needs`; a hedged turn or a turn with neither resets the run. `Scenario.calm_needs` is set in scenario data: 2 for fi1, fi2, od1 and od2, 1 elsewhere. The s4 hard-to-calm curveball keeps its own `calm_needs` and counts commands only, as before (D22).
- **Why:** dv1 and st1 are mostly questions, so their callers never calmed under a good call; fire and overdose callers went from full panic to none in three commands.
- **Scoring untouched:** panic changes only what the caller says. `rescore_evals.py`: 126 calls identical, no drift; evals and the harness unchanged.

## Known limits before freeze
Found by a pre-freeze audit on Dec 15, 2026 of `api/`, `store/`, `config.py`, the LLM and Twilio adapters (except `twiml.py` and `access_token.py`), the deploy files and the failure-mode docs; `domain/` and `scripts/` were not reread this round, and web/ was out of scope. Expected load: one process, a handful of judges at once. Each is left as is on purpose. Fixed in the same pass: an unreachable branch in `/api/sim/end`, an unbuilt LLM fallback classifier (stub and its unused `DETECTOR_MODEL_ID` removed), and three wrong entries in ARCHITECTURE's failure table (now checked by `tests/test_docs_match_code.py`).
1. **One call budget for all judges.** Ring me and the browser call count against the access code, and judges share one published code (D10, D20). So the fourth call in any 10 minutes is refused with 429 for everyone. Raising `RING_LIMIT` in `api/app.py` is Vivek's call: it trades judge access for Twilio spend.
2. **Ring me dials any full number.** With no `RING_ME_ALLOWLIST`, anyone holding the published code can make the line ring a stranger, 3 times per 10 minutes (D10 item 3). Emergency and short codes are always refused. Setting the allowlist closes it.
3. **The simulator has no gate.** `/api/sim/*` needs no code, so each turn can spend LLM credit, and a script that opens 200 practice calls fills the cap: every real visitor then gets 503 until the calls go idle for 15 minutes. A per-visitor cap would not help behind Render's proxy, where every visitor has one address (D24, D26).
4. **Fixed Dec 15:** `/healthz` runs `SELECT 1` (an `async` route) and answers 503 when the database cannot be read. It does not test a write, so a full disk still shows green.
5. **Fixed Dec 15 (D27):** caller turns share one LLM client per process, so a turn reuses an open connection. On a loopback TLS fake the first token came in about 0.7 ms instead of 2.3 ms; the gain over a real network was not measured.
6. **Fixed Dec 15:** contests are limited to 20 per 10 minutes per client address. Behind Render's proxy all visitors share that address, so it is 20 for everyone together.
7. **Fixed Dec 15 (D27):** with `RETENTION_DAYS` set (default 0, off until after Feb 19), calls older than it are purged with everything tied to them at each start and by `scripts/purge_old_calls.py`. Between starts the db still grows.
8. **Fixed Dec 15:** `/api/sim/end` writes the call in one transaction and drops the live session only after it commits; on a database error it answers 503 and the same `/end` can be retried. The phone path rewrites transcript, events and score in one transaction, so a failure keeps what the last save stored. Tests: `tests/test_save_survives_db_error.py`.
9. **An empty `SERVER_SALT` weakens two things.** Run without one (a local run with no `.env`), trainee memory is off and rate-limit keys are hashed with an empty key, so anyone who reads the db file can recover client addresses by trying all of them. `render.yaml` generates the salt.
