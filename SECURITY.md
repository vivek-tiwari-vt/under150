# Security

Under150 is a hackathon project that holds three things worth stealing: a Twilio account, an LLM key and a
database of practice calls. This page says how each is protected, what the limits are, and what is not covered.

## Reporting a problem
Open a private report: the repository's **Security** tab, then **Report a vulnerability**. Please do not put a
key, a phone number or a way to run up call charges in a public issue.

## Where the keys live
- Keys are read from the environment in one file, `src/under150/config.py`. None is in the repository:
  `.env` is ignored by git, Docker and the Vercel upload (`.gitignore`, `.dockerignore`, `.vercelignore`).
- The browser never receives a Twilio or LLM key. A browser call gets a 10-minute Twilio access token, issued
  only after the access code is checked (`/api/voice-token`).
- CI runs with no secrets. The deploy job holds only the Vercel token; the Twilio and LLM keys stay in Vercel.
- Share only `JUDGE_ACCESS_CODE` with judges. It allows browser calls and Ring me. Reserve `RING_ME_ACCESS_CODE` for the owner because it can also open the trainer dashboard. If the two match, the dashboard stays locked.
- Phone numbers are stored as a salted hash (`domain/identity.py`), never raw.

## What stops someone running up a bill
| Door | Who can open it | Limit | Where |
|---|---|---|---|
| Ring me (outbound call) | Access code, optional number allowlist | 3 calls per 10 minutes per code; never an emergency or short number | `api/app.py`, `safety.validate_ring_target` |
| Browser voice call | Access code | Same budget as Ring me; one call per token | `api/app.py` |
| Wrong access codes | Anyone | 3 free tries, then a growing wait; 100 wrong codes in 10 minutes closes the gate | `_gate` (D24) |
| Dial-in | Anyone with the number | 12 calls per caller and 40 in total per 10 minutes, then the call is rejected unanswered, which Twilio does not bill; each call ends at `MAX_CALL_S` | `twiml_voice` (D44) |
| Twilio webhooks and the relay socket | Twilio only | `X-Twilio-Signature` checked on every request | `adapters/twilio/signature.py` |
| Browser simulator (no code needed) | Anyone | `SIM_LLM_TURNS_PER_10_MIN` LLM replies (default 150) for all visitors together, counted in the database so it holds across server instances; past it the caller speaks scripted lines and nothing more is spent. Also 20 turns a minute per call and 80 tokens a reply | `_sim_settings` in `api/app.py` (D44), `api/sim.py` |
| LLM replies on phone calls | Whoever got past the rows above | No separate cap: bounded by the call limits above, call length and 80 tokens a reply | `adapters/llm/caller.py` |
| Card uploads, contested events | Anyone | 10 uploads and 20 contests per 10 minutes per client (`CARDS_PER_WINDOW`, `CONTESTS_PER_WINDOW`) | `api/app.py` |

Each limit has a test: `tests/test_spend_guards.py`, `tests/test_us2_ring_me.py`, `tests/test_rate_persist.py`,
`tests/test_signature.py`.

## Watching the cost
- `uv run python scripts/usage_report.py` prints Twilio's own figure for today and this month.
- `.github/workflows/usage.yml` runs it every 6 hours with `--max-today` and fails above the limit
  (repository variable `TWILIO_MAX_SPEND_TODAY`, default 5), which emails the repository owner.

## Set these at the providers (the code cannot)
1. **LLM provider:** a hard monthly spend limit on the key. This is the real ceiling on LLM cost.
2. **Twilio:** turn auto-recharge off, so the balance is the ceiling. Set Voice geographic permissions to the
   countries you call. Create a separate API key for the usage check, so it can be revoked alone.
3. **Rotate** the Twilio auth token, the API key and the LLM key if any of them was ever pasted in a chat,
   a screenshot or a terminal recording.

## Known gaps
- The simulator's per-call limits (20 turns a minute, 200 live calls) are counted per server process. The
  shared LLM cap above is the one that holds on Vercel. One visitor can use up that cap for everyone for up
  to 10 minutes; the simulator then still works, with scripted caller lines.
- Limits keyed on a client address trust the address the host passes on. That was not checked on Vercel.
- The page has no script or connect Content-Security-Policy yet (framing and plugins only).
