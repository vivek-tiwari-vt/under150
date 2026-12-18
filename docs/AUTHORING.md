# Writing your own scenario

A scenario is one JSON file in `data/scenarios/`. The app reads that folder when it starts, so a new file
appears in the browser practice list after a restart. On the phone, Ring me and the browser call can name it
(`scenario_id`), and a plain dial-in rotates through `PHONE_ROTATION` (a comma list in `.env`; default the
three cardiac calls). Scenarios with a curveball stay simulator only. There is no upload page: you write the
file, run the check, and restart.

```bash
uv run python scripts/check_scenario.py data/scenarios/my_scenario.json
```

The check prints PASS or FAIL for each rule and exits 1 if any rule fails. The 16 shipped scenarios pass the
same check in `tests/test_check_scenario.py`.

## What the check enforces

| Check | Rule |
|---|---|
| `schema` | The file matches the `Scenario` model in `src/under150/domain/models.py` |
| `synthetic` | `"synthetic": true`. Fictional people and places only, never a real call or patient |
| `adult_patient` | Patient age 18 or over. No child patients in practice calls |
| `no_real_places_or_numbers` | No 10-digit phone numbers, ZIP codes, state abbreviations, or a city after the street ("Maple Street, Springfield"). A street and house number alone is fine |
| `no_banned_words` | None of the words in `safety.BANNED_WORDS` (the banned list in `docs/GLOSSARY.md`) anywhere in the file |
| `caller_lines_safe` | Every fact passes `safety.caller_line_violation`: the caller never gives medical advice or a dose, and never claims to be a nurse or dispatcher |
| `facts_reachable` | Every fact can come out: the detector hears a question for one of its `revealed_by` events on this call type, or the fact has `volunteer_at_ms` |
| `fact_references` | `after`, `volunteer_unless` and curveball fact names are ids of facts in the file |
| `card_lines_exist` | Every event in `required_events` and `compressions_require` has a line on the card for this call type (`data/cards/<call_type>.csv`; cardiac arrest uses `data/protocol_card.csv`) |

The check does not judge whether the call is realistic or fair to a trainee. A trainer should still run it
in the simulator (`/practice`) before using it with a class.

## Worked example: `st1_woke_up_this_way.json`

A wife calls about her husband, who woke up with slurred speech. The trap: she gives the time she noticed,
not the time he was last known normal.

```json
{
  "id": "st1_woke_up_this_way",
  "title": "Husband woke up with slurred speech; caller gives the time she noticed, not the last normal time",
  "call_type": "stroke",
  "caller": {"name": "Gloria", "relation": "wife", "voice_env": "CALLER_VOICE_ID", "start_panic": 2},
  "patient": {"relation": "husband", "age": 68, "conscious": true, "breathing": "normal", "position": "chair"},
```

- `id` matches the file name. `call_type` picks the card and the checklist: `cardiac_arrest`, `choking`,
  `stroke`, `overdose`, `domestic_violence` or `structure_fire`.
- `"ambience"` (optional, phone only): background clips after the caller's line, e.g.
  `[{"clip": "smoke_alarm", "on": "turn", "at": 1, "every": 3}]`; `on` is `turn` (caller turns) or
  `compressions` (compressing turns). Clips: `smoke_alarm`, `siren_far`, `siren_near`, `car_road` in `web/audio/`,
  made by `scripts/make_ambience.py`. They play between lines, never under the voice (D38).
- `"whisper": true` on the caller (dv1) makes a v3/v4 phone voice whisper every line (D38). Other emotion
  tags come from state: panic, compressing, a bystander. You never write tags in a scenario.
- `start_panic` runs from 0 (calm) to 3 (terrified). Questions and commands calm the caller; two turns in a
  row with neither raise panic again (DECISIONS D28). Add `"calm_needs": 2` for a caller who calms half as fast.
- `voice_env` picks the phone voice by the caller's gender: `CALLER_VOICE_ID` for a woman, `CALLER_VOICE_ID_2`
  for a man (D38; add the caller's name to `GENDER` in `tests/test_phone_scenarios.py`). Their values in `.env` are
  voice ids for your `TTS_PROVIDER`. Only those two names are allowed: a free name could point at a secret.

```json
  "facts": [
    {"id": "complaint", "text": "My husband, something's wrong with him since he got up", "revealed_by": ["asked_what_happened"]},
    {"id": "street", "text": "2716 Oriel Avenue", "revealed_by": ["asked_address"]},
    {"id": "face", "text": "His mouth is lower on the left side", "revealed_by": ["asked_face"]},
    {"id": "noticed", "text": "I noticed when he got up, maybe twenty minutes ago", "revealed_by": ["asked_last_known_well"]},
    {"id": "lkw", "text": "He was fine when we went to bed, around ten thirty", "revealed_by": ["asked_last_known_well"], "repeat_needed": true}
  ],
```

(Shortened; the file also has the unit, callback number, arm and speech.)

- A fact is something the caller knows and says only when asked. The caller cannot say a fact before one of
  its `revealed_by` events is heard (Law 2). Write it the way a scared relative would say it.
- `complaint` answers "what's going on?". Give every scenario one.
- `repeat_needed: true` holds a fact back until the question is asked a second time. Here the first "when
  was he last normal?" gets the time she noticed; only a second ask gets the real time. If the event is in
  `required_events`, the debrief notes a trainee who asked once and took the first answer.
- Other optional fact fields: `after` (other facts that must be out first), and `volunteer_at_ms` with
  `volunteer_unless` (the caller says it unasked at that point in the call, unless one of those facts is
  already out; ch2's choking gets worse this way).

```json
  "traps": ["wake_up_symptoms", "noticed_time_is_not_last_known_well"],
  "required_events": ["asked_address", "asked_face", "asked_arm", "asked_speech", "asked_last_known_well"],
  "synthetic": true,
  "content_note": "Fictional people and address. No real patient data."
}
```

- `required_events` is the checklist the debrief reviews. Each one must have a line on the card; the debrief
  cites that line (Law 1).
- `traps` names what the call tests. Some names turn on extra debrief notes (the `checks` table in
  `_trap_items` and `TRAP_LINE_TRAPS` in `src/under150/domain/debrief.py`); any other name is kept as a
  label and adds no note.
- A cardiac arrest scenario also needs `compressions_require`, the instructions heard before the caller
  starts compressions (see `s1_gasping_bed.json`).

## Events a fact can use

Each event has one example question the check uses, in `EXAMPLES` in `src/under150/domain/authoring.py`.
`asked_position` ("where is he right now?") is heard only on a cardiac arrest call; on other calls those
words ask where a suspect is.
