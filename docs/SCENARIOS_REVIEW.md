# Scenario review: the scripted caller, as a 911 trainer hears it (Dec 15, 2026)

**What was run.** All 16 scenarios in `data/scenarios/`, through `/api/sim` with no LLM key, so every caller line is the scripted one (`domain/caller_script.py`). Per scenario: one good and one weak trainee script per call type, plus every harness and curveball case for it (67 calls), plus re-asked questions on fi1, s1, st1 and od1. One seed per call. **Not covered:** the LLM caller (its lines pass the same guards but were not exercised here), real phone audio, and every seed.

**Checked:** lines sound like a frightened lay caller; hidden facts come out only when asked; no contradiction across turns; addresses; patients' ages; gore.

- **Addresses:** none has a city, state or ZIP, and none is a real landmark we know of. They were not checked against a map.
- **Patients:** all adults, 27 to 80. dv2's caller says "A little kid lives there, I think": a child next door, not a patient, and the call is about the adults. Kept on purpose: it changes what officers need to know.
- **Gore:** none. dv1 has "He picked up a kitchen knife" and "My arm hurts, I'm not bleeding". No death on the line in any scenario.

## Fixed (each has a test in `tests/test_scenario_lines.py` that failed first)

| Line heard | Problem | Fix |
|---|---|---|
| od1, after "Get the naloxone and spray it in one nostril": "Oh God. What do I do?" (also s1, s4 after the hands instruction, st2 "Tell me what to do" after an instruction) | She asks for orders she was just given | After an `instructed_*` event she acts: "I'm trying, I'm trying." Recognition alone ("This is cardiac arrest") still gets "Tell me what to do" |
| ch2: "Got it. Okay, I've got my arms around her" | Two acknowledgements in a row; the filler already says it | Fact text no longer starts with "Okay"; a test checks every fact in every scenario |
| ch1, after "It came out!": "I'm doing it. What else?" | Claims an action nobody ordered | Calm nothing-new line is "I'm here. What else?" |
| dv1 (whispering in a locked bathroom): "He's right out there. He's right out there!" | A caller hiding from someone shouts | A domestic-violence caller never repeats a fact with "!" |
| s2, s3, s4, od2, dv1, st2: "What's your callback number?" got "What do I do? What do I do?" | A direct, simple question gets a plea, every time | Each now has a callback fact ("this is my cell") |

## Closed after the review (Dec 15)

| Item | Finding | Change |
|---|---|---|
| Web QA: no report link on two "s4_panicked_recliner" runs | No such scenario id exists: `/api/sim/start` answers 400, so no call was made. The recliner scenario is `s4_hard_to_calm`; it ends in a report through the API (JSON and streaming) and through `practice.html` in a browser | Not a code bug. `tests/test_sim_api.py` now checks that every listed scenario ends in a report and that an unknown id is refused at start |
| Web QA: a strong trainee's weakest trap read "address withheld first ask" | Correct. s1's street is `repeat_needed`: the first ask gets a plea, and that script asked for the address once, then the apartment. The caller gave "Apartment 3B" and never the street, so the trap was hit | None |
| s1 one address ask, st1 one last-known-normal ask | The report page already had the note ("They dodged the address…", "You asked once… took the first answer"); the spoken debrief, which reads out only misses, sounded clean. The review above misread that as a clean debrief | The spoken debrief reads misses, then notes, two at most within 70 words (`voice_debrief`; test in `tests/test_sim_api.py`, red first) |
| No opening complaint: "What's going on?" got only a plea on every call; st2's downplay was never said; fi1's fire detail came on a second address ask | New event `asked_what_happened` (detector rule `what_happened`, on no card, never scored). Every scenario has a `complaint` fact it releases: "It's my dad, he just collapsed, please", st2 "she's just tired I think, she's acting a little off". fi1's stove detail now answers "what's burning?" | Tests in `tests/test_scenario_lines.py` (red first, including "what's the emergency address?" as a non-ask). 15 eval turns that ask it relabelled, 3 calls added; numbers in DECISIONS D2 |
| The compression count restarted at "One" every turn; tired counts jumped from 10-12 back to 7-9 | The scripted count carries on six numbers a turn from `compress_turns` and wraps after thirty; tired, she gasps mid-count. The LLM prompt says which number to carry on from | `tests/test_sim_api.py` and `tests/test_scenario_lines.py`, red first |
| dv1, st1 never calmed under good questioning; fi1, fi2, od2 fell from panic 3 to 0 in three commands | Calm, specific questions and reassurance ("help is on the way, you're doing great") calm too, at half a command's weight; fire and overdose callers (fi1, fi2, od1, od2) take twice as long, set by `calm_needs` in their scenario files (D28). Scoring untouched: 126 rescored calls identical | `tests/test_scenario_lines.py`, red first |
| The same plea came back to back ("Are they coming? Please, are they coming?" four turns running) | A scripted line never repeats a line from her previous turn | `tests/test_scenario_lines.py`, red first |
| Web sweep: "Okay, stay on the line with me." got "I'm doing it" with nothing to do | A stay-on-the-line instruction alone gets "Okay. Okay, I'm here." and similar | `tests/test_scenario_lines.py`, red first |
| ch2's choking got worse only if the trainee asked again | A fact can be time-driven (`volunteer_at_ms` in scenario data): at 40 s ch2's son says "Now she can't cough, she's just pointing at her throat" unasked, unless the obstruction is already out. It releases a fact, never an event, so scoring is unchanged | `tests/test_scenario_lines.py`, red first |
| dv2 "Is anyone hurt?", od2 "Did he take anything?", st1 "What unit?" got a plea | Each has a fact now: "she was crying and then it went quiet", "There's a needle on the seat next to him", "It's a house, there's no unit" | Same file, red first |
| On a cardiac call "Where is he right now?" fired the DV suspect question and released nothing | On a cardiac call it is a position question (`asked_position`, unscored) and gets "He's on the bed"; on a violence call it is still the suspect question. Eval rows for both; numbers in DECISIONS D2 | Same file, red first |

## Not fixed (listed for after the freeze)

None open from the review.
