# Fixtures
- `live_samples/`: real ConversationRelay frames captured in Phase 0 (`/delusional` Stage 1): `setup.json`, `prompt.json`, `interrupt.json`, `dtmf.json`, plus the `<Connect action>` POST body as `after.form.txt`. Replace phone numbers with `+15550000000` and drop `accountSid` before saving.
- `transcripts/`: real call transcripts from the Phase 4 harness (`trainee bot` calls), labelled per turn like `evals/seed_cases.jsonl`. Synthetic scenarios only. No real patient audio or data, ever.
Fixtures live only here (Codebase Garden rule).
