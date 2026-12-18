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
- Phone numbers are stored as a salted hash (`domain/identity.py`), never raw.

## What stops someone running up a bill
| Door | Who can open it | Limit | Where |
|---|---|---|---|
| Ring me (outbound call) | Access code, optional number allowlist | 3 calls per 10 minutes per code; never an emergency or short number | `api/app.py`, `safety.validate_ring_target` |
| Browser voice call | Access code | Same budget as Ring me; one call per token | `api/app.py` |
| Wrong access codes | Anyone | 3 free tries, then a growing wait; 100 wrong codes in 10 minutes closes the gate | `_gate` (D24) |
| Dial-in | Anyone with the number | 6 calls per caller and 40 in total per 10 minutes; each call ends at `MAX_CALL_S` | `twiml_voice` (D44) |
| Twilio webhooks and the relay socket | Twilio only | `X-Twilio-Signature` checked on every request | `adapters/twilio/signature.py` |
| Browser simulator (no code needed) | Anyone | 20 turns a minute per call, 200 live calls, 80 tokens a reply | `api/sim.py` |
| LLM replies, all paths | n/a | `LLM_TURNS_PER_HOUR` (default 600); past it the caller speaks scripted lines, so nothing breaks and nothing more is spent | `adapters/llm/caller.py` (D44) |
| Card uploads, contests | Anyone | 10 and a fixed number per 10 minutes per client | `api/app.py` |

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
- The LLM cap and the simulator limits are counted per server process. On Vercel several instances can run,
  and each gets its own count.
- Limits keyed on a client address trust the address the host passes on. That was not checked on Vercel.
- The page has no script or connect Content-Security-Policy yet (framing and plugins only).
