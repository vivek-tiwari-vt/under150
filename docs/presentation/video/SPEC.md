# Under150 submission film: spec

```text
GOAL:    A judge who never dials understands, in one viewing, that a trainee took a real phone
         call from an AI caller, was timed against 1:30 and 2:30, and got a debrief that quotes
         a card line. Hackathon rules: public YouTube video under 3:00, live call in the first
         10 to 15 s, running on a phone (docs/HACKATHON_GUIDE.md sections 7 and 8).
OUTPUT:  HyperFrames, 1920 x 1080, 30 fps
TIME:    150 s x 30 = 4500 frames. The film is exactly as long as the benchmark it is about.
         The call footage carries its own sound; the rest is narrated over a generated music bed.
LOOK:    The site's light theme. Ground #F7F9FC flat, ink #141B2D, muted #5B6478.
         One accent, blue #2F56D6, on the one thing to look at per shot.
         Amber #C77D0A only for 1:30, red #D6402F only for 2:30 and time past it.
         Display: Oswald 700, 150 px hero, 88 px titles. Body: Inter 400/700, 40 px, floor 28 px.
         Medium: the product's own interface. Panels are white, 1 px ink line at 14%, radius 28 px,
         shadow 0 24 px 48 px at 10%. No grain, no vignette, no glow.
OBJECTS: The film clock: a 96 px strip across the bottom of every frame, readout left, ruler
         0:00 to 3:00 with a tick every 10 s and marks at 1:30 and 2:30. It runs on film time.
         The phone call: Vivek's footage, full frame above the strip.
         The report: the site's two time panels and one note with its quoted card line.
MOTION:  enter expo.out 0.5 s; words blur 8 px to 0 over 0.16 s, 0.07 s apart; bars and fills
         power2.inOut; exits 0.2 s. A landed title does not move. One hero move per shot.
SHOTS:   open     0:00-0:06  "A heart stops at home." / "The clock starts." / a red 150 counts up. Wipe.
         call     0:06-1:00  Live phone call, full frame. Seven short plates name what is happening.
                             Two stamps carry the real times from that call's report.
         report   1:00-1:12  The sample report: two times and one note quoting card line L1.
         analysis 1:12-1:21  The report's charts: each step on the clock, gaps, words by each side.
         library  1:21-1:30  Six kinds of call, 16 practice callers.
         why      1:30-1:55  The clock crosses 1:30. Three sourced figures: 350,000 a year,
                             6 to 10 in 100 survive, real calls at 3:33 against 2:30.
         how      1:55-2:19  The scoring flow, the Twilio features used, the harness numbers.
         end      2:19-2:30  The mark, where to try it, "Training line. Not 911." Clock lands on 2:30.
         Narration: one line per scene, Caramel-2 voice made on this machine, text in assets/voice/script.json.
         Look: dark ground, white type, amber and red only for the 1:30 and 2:30 lines. A colour wipe on each cut.
         Music: synthesized bed (assets/bgm/make_bed.py), tense until 1:30 on the film clock, brighter after; low under the call.
BANNED:  dark void, glow, gradients, glass, three cards in a row, a title over a dimmed screenshot,
         an invented dashboard, text that moves while read, any number not from the harness,
         the database or a cited source, the words certified, approved, endorsed, guarantee, lifesaving.
QA:      0:03 hero line readable at 360 px. 0:10 footage (or its placeholder) fills the frame.
         1:20 both times and the quoted line readable. 1:31 clock readout amber. 1:45 gap bar drawn.
         2:15 table readable. 2:28 end card complete, readout 2:28.
```

## Sources for every number on screen
- 150 s and 90 s: AHA telecommunicator CPR performance measures (benchmarks under 90 s and under 150 s).
- About 350,000 a year, 6% to 10% survival: AHA scientific statement, Circulation 2024, doi 10.1161/CIR.0000000000001199.
- 3:33 (213 s) median, 0.8% per second: Resuscitation 2022, PMC10013180, Singapore, 2,574 arrests.
- 0:13, 0:21, card line L1: `web/sample-report.json`, replayed by `uv run pytest -q tests/test_sample_report.py`.
- 30 calls, recall 1.0, precision 0.977, false credits 0, max timer error 0.0 s: `docs/HARNESS.md`, row "all",
  from `uv run python scripts/harness/run_harness.py`. Scripted calls, not phone calls.
- 16 practice calls, six call types: `ls data/scenarios/*.json | wc -l`, `data/cards/` plus the cardiac card.
- Analysis scene (7 steps and their times, gaps of about 4 s, 58 and 55 words): `web/analysis.js` `stats()` run on
  `web/sample-report.json`.
