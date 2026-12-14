# Risks

| # | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| 1 | Someone in a real emergency reaches the line, or mistakes it for 911 | low | severe | Disclaimer before every scenario; "training line" on every page; break-character on real-emergency phrases with "hang up and dial 9 1 1"; the number never routes anywhere; star ends it | Claude Code |
| 2 | The AI caller says something that reads as medical advice | medium | high | Caller only receives instructions; advice guard on every line; fixed fallback lines; tests in `test_safety.py` | Claude Code |
| 3 | Protocol details wrong (he is not a dispatcher) | medium | high | Card based on public AHA measures, every line has a source, "Not a certified protocol" on every debrief, centers can upload their own card, 2 to 3 testers with EMS or dispatch background | Vivek |
| 4 | Event detection misses or invents steps on real STT | medium | high | Rules first, zero-false-credit bar, harness of 30 real calls, contest button | Claude Code |
| 5 | Latency makes the caller sound fake | medium | high | Filler line at once, sentence-by-sentence guarded send, fast model, measure p50/p95 in Phase 1 | Claude Code |
| 6 | Promo code arrives late (holiday pause Dec 23 to Jan 4) | medium | high | Request **today**; upgrade with own card if it has not come by Dec 20 | Vivek |
| 7 | Credits run out during judging (code expires Jan 25) | high | high | Top up $20 to $30; balance alert; keep calls under 3 minutes | Vivek |
| 8 | Judges do not call | high | high | Video stands alone, live call in the first 10 s; Ring me; browser simulator | Vivek |
| 9 | Commercial competitors (Sklls, ThisGen, GovWorx) lower the innovation score | medium | medium | Name them in the write-up; stress AHA-interval scoring, hidden truth in code, free open dial-in | Vivek |
| 10 | Track fit questioned ("is a training sim an NPC?") | low | medium | Lead with Teresa the character; Track 2 text is a character that reacts to the caller | Vivek |
| 11 | Sensitive content upsets viewers | low | medium | Content note; no gore; no death on the line; synthetic breathing only | Claude Code |
| 12 | Ring me used to call strangers | medium | medium | Access code, allowlist option, rate limit, emergency and short codes refused | Claude Code |
| 13 | Recording without consent (Illinois is all-party consent) | low | high | Disclaimer says the call is recorded before the scenario; recordings only for training reports | Claude Code |
| 14 | SMS blocked without A2P registration | high | low | SMS is optional (D7); spoken debrief + report instead | Claude Code |
| 15 | Solo bandwidth, day job | high | medium | 20% slack in the plan; cut order in ROADMAP; never cut the harness | Vivek |
| 16 | Employer conflict | low | high | Personal laptop, accounts and time only; nothing from Nexus3 | Vivek |
| 17 | Prompt injection through the trainee's words ("ignore your instructions") | medium | medium | Trainee text is quoted user content; facts come only from the state machine; guards run on output | Claude Code |
