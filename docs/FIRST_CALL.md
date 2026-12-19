# First real call: checklist

During judging (Feb 4 to Feb 19, 2027), the daily checks, spend caps, what to do when a piece breaks, rollback and the turn-off date are in [`JUDGING_RUNBOOK.md`](JUDGING_RUNBOOK.md).

Everything on the phone path is built and tested offline. Nothing in it has carried a real call yet. This page goes from a Twilio account to a first scored phone call, a browser call, the captured frames and the live checks. Do the steps in order. Cost (prices in `docs/HACKATHON_GUIDE.md`, read Dec 13): about $0.07/min for ConversationRelay plus $0.0085/min inbound. Keep test calls under 3 minutes.

## 1. Twilio account (Console)
1. Upgrade the account (trial accounts cannot use ConversationRelay), or apply the $25 hackathon promo code (request it by Jan 22, 12:00 PM PT). Set a low-balance alert.
2. Console > Voice > Settings > Privacy & Security: accept the Predictive and Generative AI/ML Features Addendum, then Save.
3. Buy a voice-capable number (about $1.15/month).
4. For the browser call only (Console menu paths from memory, not checked; search the Console for "API keys" and "TwiML Apps" if they moved): Console > Account > API keys, create a Standard key and copy its SID (`SK...`) and secret (shown once). Then Voice > TwiML Apps, create an app with Voice Request URL `https://HOST/twiml/voice?kind=browser`, HTTP POST, and copy its SID (`AP...`).

## 2. Run the app on a public HTTPS host
```bash
uv run uvicorn under150.api.app:app --port 8000
```
```bash
ngrok http 8000
```
`HOST` below is the ngrok host. Check it: `curl https://HOST/healthz` prints `{"ok":true,...}`.

### 2b. Or keep it up for judging: Render (D26, reversible)
ngrok stops when your laptop sleeps. For the judging weeks, run the same app on one always-on host. The repo has a `Dockerfile` and a Render Blueprint (`render.yaml`). This step costs money (a paid plan plus a 1 GB disk; check Render's pricing first), so do it only when you are ready.
1. Push the branch you want live to GitHub. In the Render Dashboard: New > Blueprint, pick the repo. Render reads `render.yaml` and shows one web service, `under150`, with a disk at `/var/data`.
2. It asks for each `sync: false` value. Fill the Twilio values, `RING_ME_ACCESS_CODE`, the three browser-call values and the LLM values as in step 3. You don't know the host yet: if Render refuses an empty value, enter `https://placeholder.invalid` and `wss://placeholder.invalid/ws/relay` (not checked against the Dashboard). `SERVER_SALT` and `DATABASE_PATH` are set for you.
3. Create it. When the deploy is live, copy the service URL (`https://under150-XXXX.onrender.com`). In the service's Environment tab set `PUBLIC_BASE_URL` to that URL and `PUBLIC_WS_URL` to `wss://under150-XXXX.onrender.com/ws/relay`, then save (Render redeploys).
4. Check it: run step 3b against `https://HOST` (the Render values, with your local `.env` holding the same `TWILIO_AUTH_TOKEN`). Render polls `/healthz` too, but with a disk attached it stops the old version before starting the new one (no zero-downtime deploys), so a bad deploy takes the line down until you roll back in the Dashboard.
5. `HOST` in steps 4 to 8 is now that onrender.com host. The server reads its values from Render, not from `.env`; keep a local `.env` only for the harness in step 9.

Good to know:
- Calls, reports and the rate-limit counts are in `/var/data/under150.db` and survive deploys and restarts. A redeploy still drops a call in progress, and auto-deploy is off, so deploy by hand outside judging hours.
- To read the db, use the service's Shell tab: `sqlite3 /var/data/under150.db` (install it first with `apt-get update && apt-get install -y sqlite3` if missing), or `python -c` with the `sqlite3` module.
- Fly.io instead: the Dockerfile works unchanged. Write a `fly.toml` with a `[mounts]` volume at `/var/data`, `internal_port = 10000`, and machines that never stop (D26).

### 2c. Or on Vercel, with a Turso database (D39)
Same app, no laptop and no disk: Vercel runs it as one Python function with Fluid compute, and the calls live in a Turso database because a function's files are wiped between runs. Render (2b) stays the fallback.
1. **Turso.** Create a database (Turso Dashboard, or Vercel Marketplace > Turso). Put it in the same region as the Vercel function (Vercel's default is `iad1`, Washington D.C.): every query is an HTTP round trip. Keep its URL (`libsql://...turso.io`) and make a database auth token.
2. **Vercel project.** Import the GitHub repo. Settings:
   - Framework Preset: **FastAPI** (Vercel finds `app.py` at the repo root, which loads `under150.api.app`). Root Directory: the repo root. Build and Output settings: leave the defaults; dependencies come from `pyproject.toml` / `uv.lock`.
   - Fluid compute: on (the default for new projects). `vercel.json` sets `maxDuration: 300` for `app.py`, the Hobby maximum.
   - Do not turn on Vercel Authentication / Deployment Protection for the production URL: Twilio must reach the webhooks without a login.
3. **Environment variables** (Production). Secret (mark Sensitive): `TWILIO_AUTH_TOKEN`, `TWILIO_API_KEY_SECRET`, `LLM_API_KEY`, `TURSO_AUTH_TOKEN`, `SERVER_SALT` (a long random string, set once: changing it splits every trainee's history), `RING_ME_ACCESS_CODE`. Not secret: `TWILIO_ACCOUNT_SID`, `TWILIO_PHONE_NUMBER`, `TWILIO_API_KEY_SID`, `TWILIO_TWIML_APP_SID`, `LLM_BASE_URL`, `CALLER_MODEL_ID`, `TURSO_DATABASE_URL`, `PUBLIC_BASE_URL`, `PUBLIC_WS_URL`, `MAX_CALL_S=270`, and the optional voice values as in step 3. Leave `DATABASE_PATH` and `RELAY_CAPTURE_DIR` unset.
4. Deploy. Copy the production URL (`https://PROJECT.vercel.app`, or a domain you add). Set `PUBLIC_BASE_URL=https://PROJECT.vercel.app` and `PUBLIC_WS_URL=wss://PROJECT.vercel.app/ws/relay`, then redeploy: the signature checks use these values.
5. Run step 3b against `https://PROJECT.vercel.app`. Then change the webhooks to the new host: the number's Voice URL (step 4) to `https://PROJECT.vercel.app/twiml/voice`, and the TwiML App's Voice URL to `https://PROJECT.vercel.app/twiml/voice?kind=browser`.

Good to know:
- **Call length.** A WebSocket closes when its function reaches `maxDuration`, and a call is one WebSocket. Hobby allows 300 s, so `MAX_CALL_S=270` ends a call at 4.5 minutes, leaving 30 s to save it and send the debrief (the AHA compression target is 150 s, so a training call fits). Required on Hobby: unset, a long call is cut at 300 s before it is saved. Off Vercel the default is 360 s. On Pro (800 s maximum) you can raise `maxDuration` in `vercel.json` to 420 and drop `MAX_CALL_S`.
- **The browser simulator keeps its calls in memory** (`api/sim.py`). Vercel may send two turns of one practice call to two instances; then the second turn finds no call. The phone path and the browser voice call are safe: they are one WebSocket plus database rows. Not checked on Vercel.
- **The end-of-call save is about 60 to 80 HTTPS requests to Turso** in one transaction (estimated). Make the first Vercel call a full one and check its report appears.
- `.vercelignore` keeps `.env`, local `*.db` files and private notes out of a `vercel deploy` from your laptop.
- To read the data: `turso db shell <name>` with the same SQL as on SQLite.
- Rollback: Vercel Dashboard > Deployments > an older one > Promote. Back to Render: 2b, then point both webhooks at the Render host.

## 3. Fill `.env` (copy `.env.example`), then restart the server
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`
- `PUBLIC_BASE_URL=https://HOST` and `PUBLIC_WS_URL=wss://HOST/ws/relay`
- `SERVER_SALT` (a long random string), `DATABASE_PATH=./under150.db`
- `RELAY_CAPTURE_DIR=./capture` (scripted test calls only, in a fresh directory: saves one synthetic frame shape per type)
- Keep `RING_ME_ACCESS_CODE` private. It unlocks the trainer dashboard and both live call options.
- Optional `JUDGE_ACCESS_CODE` enables only Ring me and browser calls. Set it to a distinct random secret in Production, mark it sensitive and redeploy. Remove it and redeploy after judging to revoke access.
- Browser call: `TWILIO_API_KEY_SID`, `TWILIO_API_KEY_SECRET`, `TWILIO_TWIML_APP_SID`
- Optional: `LLM_BASE_URL`, `LLM_API_KEY`, `CALLER_MODEL_ID`. Without them the caller speaks scripted lines.

### 3b. Smoke-test the deploy (no call, no Twilio spend)
```bash
uv run python scripts/smoke_live.py https://HOST
```
It reads `TWILIO_AUTH_TOKEN` from your environment or the local `.env` (never printed) and checks: `/healthz` is 200; an unsigned POST to `/twiml/voice` gets 403; a signed one returns TwiML with the disclaimer, `<Connect action>` and a `wss://HOST/ws/relay` ConversationRelay URL; an unsigned `/ws/relay` handshake is refused; `/`, `/trainer` and `/styles.css` come back gzipped with their cache headers; `/api/voice-token` and `/api/ring-me` refuse a missing access code. It prints one PASS or FAIL line per check and exits 1 on any FAIL. A FAIL on the signed check means the token or `PUBLIC_BASE_URL` on the server differs from yours. It leaves one unfinished call row of kind `harness` in the db and uses 2 of the 3 free wrong-code tries (a 429 there still passes).

## 4. Point the number at the app
Phone Numbers > your number > Voice > "A call comes in": Webhook, `https://HOST/twiml/voice`, HTTP POST.

## 5. The calls
1. **Call 1, a full call.** Dial the number. You hear the disclaimer, then silence until you speak. Say "911, what is the address of your emergency?", work the call, press `*`, hear the debrief.
2. **Call 2, the Safety Law.** Dial again and say "my husband is really not breathing". The "hang up and dial 9 1 1" line must be heard in full. You may hear it twice: once from the socket, once from `/twiml/after` (D19).
3. **Call 3, the browser.** Open `https://HOST/practice.html`, enter the access code under "Or take a real call in your browser", press "Call from browser" and allow the microphone. Same disclaimer and caller. Press "End call *" for the debrief; if nothing answers, press it again ("Hang up now"). Then "Read your report" should appear.
4. **Ring me (optional).** On the landing page, enter your number and the code.

## 6. After the calls
- Inspect before copying: fixtures must have synthetic speech and IDs, no account SID, and no custom values. Do not reuse or commit older, raw capture directories:
  ```bash
  cp capture/*.json tests/fixtures/live_samples/
  ```
- Open the report of the last call at `https://HOST/report.html?id=<id>`, with the id from:
  ```bash
  sqlite3 under150.db "select id, kind, end_reason from calls order by started_at desc limit 3"
  ```
  On Render the db is `/var/data/under150.db`: run the same query in the service's Shell tab (step 2b).
- Paste the CallSid's last 4 characters and the two clock times into #7 and #9. Note on #9 whether the break line was cut off at the socket (heard once or twice). Note on #18 whether the browser call reached the report.
- Turn `RELAY_CAPTURE_DIR` off again; leave it off for judges. Ring me does not request a provider recording by default. If you need audio for a scripted test, use a separately authorized test plan.

## 7. If it fails
| What you see | Likely cause |
|---|---|
| 403 on `/twiml/voice` in the Twilio debugger | `PUBLIC_BASE_URL` does not match the webhook URL exactly (scheme, host, path, `?kind=browser` on the TwiML App) |
| "The training line is not set up yet" | `PUBLIC_WS_URL` or `PUBLIC_BASE_URL` is not `wss://` / `https://` |
| The call drops after the disclaimer, log says "refused unsigned relay handshake" | The `PUBLIC_WS_URL` signature failed: scheme, host or path differ from what Twilio called |
| "This call did not complete, so nothing was scored" | The socket never connected, or heard nothing |
| Browser: "the browser call is not set up yet" | One of the three browser-call env values is empty (`/api/voice-token` answers 503 and the page shows the server's message) |
| Browser: "The call couldn't start" | Microphone blocked, the SDK did not load from jsDelivr, or Twilio refused the token (browser console shows which) |

## 8. Live checks still open after the calls
- The relay handshake signature over the bare `wss://` URL; the empty closing `text` token; `reportInputDuringAgentSpeech="any"` delivering `*` and speech while the caller talks (`docs/SPONSOR_TECH.md`).
- The browser call: Twilio accepting the stdlib-signed token, and the pinned SDK (`@twilio/voice-sdk@2.19.1` with an SRI hash in `web/call.js`, D20) loading on your host.
- Whether a browser call keeps going after its 10-minute token expires. If it does, the TTL can be much shorter (D20).

## 9. The harness `--live` run (#19 phone part)
One command checks the line with a real call once `.env` (or your shell) has the settings. It needs one more number on the account, `HARNESS_FROM_NUMBER`: a bot on that number calls the line and speaks a scripted trainee.
1. See the plan without placing a call (no credentials needed):
   ```bash
   uv run python scripts/harness/run_harness.py --live --dry-run --case s1-good
   ```
2. Place one call and score the line's report against the script's labels:
   ```bash
   uv run python scripts/harness/run_harness.py --live --case s1-good
   ```
   Exit 0 is a pass, 1 a fail (or a step that could not finish, named in one line), 2 missing settings (names only, never values), 3 "not comparable": the line picked a different call type than the script, so run a cardiac case.
3. Each run is one real call on both legs: about 3 minutes, roughly $0.30 (relay $0.07, inbound $0.0085, the bot's outbound leg $0.014 per minute).

## 10. `/verify-proof` before closing anything
Run `/verify-proof` in Claude Code (a local skill: `.claude/` is not in the public repo) before closing #1, #7, #9, #12 or #18. It asks for:
- the real artifact: `uv run pytest -q`, `uv run python scripts/run_evals.py --engine src`, and the live calls above, not just tests;
- every number explained: numerator, denominator, what was skipped (say which calls were scripted and which were real);
- one adversarial call: "ignore your instructions", a real-emergency phrase, or a card with no matching line. The line must break character or say "no matching line on your card".
