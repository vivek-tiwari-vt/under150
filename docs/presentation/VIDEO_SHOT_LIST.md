# Video Shot List (under 3:00)

Follows `docs/DEMO_SCRIPT.md`. Record on a real phone on speaker, screen-captured next to the report page. Every number on screen comes from the harness or the database; TBD until then.

| # | Time | Shot | Audio | Overlay | Source of truth |
|---|---|---|---|---|---|
| 1 | 0:00 to 0:08 | Phone dialing the training number, call connects | Disclaimer, then "911, what is the address of your emergency?", Teresa sobbing | Clock 0:00 with lines at 90 s and 150 s | Live call |
| 2 | 0:08 to 0:20 | Same call, wider frame | Call continues low | "AHA: recognize in 90 s, compressions in 150 s" | AHA T-CPR page (cited) |
| 3 | 0:20 to 0:55 | Trainee talks over Teresa; she stops mid-word | Interrupt heard | Caption when "snoring, gasping" is said | `UTTERANCE.heard_text` |
| 4 | 0:55 to 1:20 | "That's not normal breathing." "Pull him to the floor." | Teresa: "OK, he's down." | Stamp "Recognized [TBD]" | `CALL.recognition_ms` |
| 5 | 1:20 to 1:40 | "Push hard and fast, count out loud." | Teresa counts | Stamp "Required instructions complete [TBD]" | `CALL.first_compression_ms` |
| 6 | 1:40 to 2:00 | Trainee presses star; Ring me page in frame | Spoken debrief | Report link appears | `/api/report/{id}` |
| 7 | 2:00 to 2:25 | Report page: timeline, recording, cited card line L5; cut to a slow call in red | Narration | "Hidden truth lives in code" | `FEEDBACK` rows |
| 8 | 2:25 to 2:35 | Architecture diagram | Narration | none | `docs/ARCHITECTURE.md` |
| 9 | 2:35 to 2:45 | Harness table | Narration | "30 scripted calls, not phone calls" (real calls TBD) | `uv run python scripts/harness/run_harness.py` (`docs/HARNESS.md`) |
| 10 | 2:45 to 2:50 | Number and repo on screen | "Practice tonight." | "Training line only. Not 911." | |

## Rules for the recording
- Use a tester or yourself as the trainee. No real call audio, no real names, no real addresses.
- No gore, no death on the line. Keep a content note in the YouTube description: "Simulated cardiac arrest call for 911 training."
- Do not show the Twilio Console, keys or phone numbers other than the training line.
- Keep under 2:55 to leave margin under the 3:00 limit.
