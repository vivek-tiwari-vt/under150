# Judging runbook: keep the line up, Feb 4 to Feb 19, 2027

For Vivek. Judging runs Thu Feb 4, 9:00 AM PT to Tue Feb 16, 5:00 PM PT; winners are announced Fri Feb 19, 2:00 PM PT (`docs/HACKATHON_GUIDE.md`, rules re-checked Dec 13). The number and the server stay up until then. Setup is in `docs/FIRST_CALL.md` (step 2b for Render).

Platform facts below were read in the vendor docs on Dec 15, 2026; each one cites its page. Anything not cited is about this repo's own code.

## Every day (5 minutes)
1. **Smoke check, no call, no Twilio spend:**
   ```bash
   uv run python scripts/smoke_live.py https://HOST
   ```
   All six lines must say PASS (exit 0). Each run leaves one unfinished `harness` call row and spends 2 wrong-code tries, so run it once a day, not in a loop.
2. **Render logs.** Service > **Logs**, last 24 hours, text search with no level filter ([render.com/docs/logging](https://render.com/docs/logging)): `caller llm failed` (LLM errors, see below), `refused unsigned relay handshake` and `Traceback`. The app sets up no logging, so these warnings reach stderr through Python's fallback handler as bare messages, and a `level: error` filter may hide them (how Render assigns a level to them is not verified). A Hobby workspace keeps logs 7 days, so a daily look misses nothing.
3. **Twilio debugger.** Console > **Monitor** > **Debugger** lists errors and warnings with the webhook request and response ([twilio.com/docs/usage/troubleshooting/debugging-your-application](https://www.twilio.com/docs/usage/troubleshooting/debugging-your-application)). Any new error on `/twiml/voice`, `/twiml/after` or the relay is worth a look the same day.
4. **Balance.** Console > **Billing and Usage** > **Usage and Spend** shows voice spend ([twilio.com/docs/voice/guides/track-usage-costs-health](https://www.twilio.com/docs/voice/guides/track-usage-costs-health)). Top up before it nears zero (next section).

## Cap the spend
- **The balance is the hard cap, and hitting it takes the line down.** At zero balance Twilio suspends the account and blocks all calls; after adding funds, reactivation takes 5 to 10 minutes ([help.twilio.com/articles/223183248](https://help.twilio.com/articles/223183248-What-happens-if-my-Twilio-balance-reaches-zero-)). The same page recommends an automatic recharge trigger. Pick one: auto-recharge on (the line stays up, spend is open) or off with a watched balance (spend is capped, the line can go dark mid-judging). The budget in `HACKATHON_GUIDE.md` section 5 is $20 to $30 for judging (60 judge calls of 4 minutes is about $19.44, LLM not included).
- **Usage triggers warn, they do not stop.** Console > **Billing and Usage** > **Usage and Spend** > **Usage Triggers** > **Create Usage Trigger**: set a threshold and email or webhook ([track-usage-costs-health](https://www.twilio.com/docs/voice/guides/track-usage-costs-health)). A trigger can recur `daily`, can trigger by `price`, is checked about once a minute with some lag, and fires at most once per interval ([twilio.com/docs/usage/api/usage-trigger](https://www.twilio.com/docs/usage/api/usage-trigger)). Suggested: a daily trigger at $5 and a one-off at $20. Nothing in this repo acts on the webhook.
- **The code's own budget (D10, D20):** Ring me and browser calls share a limit of three attempts per ten minutes per code. All judges share one window. Keep the separate owner code private (`api/app.py`). Dialing in is not limited by the code. Raising the limit trades judge access for spend (Known limits 1 in `DECISIONS.md`). With no `RING_ME_ALLOWLIST`, Ring me dials any full number (Known limits 2).
- **LLM spend:** the browser simulator has no gate (Known limits 3), and each caller turn is one LLM request. Set a spend limit in the LLM provider's console if it has one (not checked here). To stop LLM spend at once, clear `LLM_API_KEY` (next section): the caller falls back to scripted lines and calls still work.

## If something breaks
Render applies an env change only after a deploy: **Environment** > save with **Save and deploy** (reuses the current build) ([render.com/docs/configure-environment-variables](https://render.com/docs/configure-environment-variables)). With a disk attached, Render stops the old instance before it starts the new one on every redeploy, and the service is down for a few seconds, so an in-progress call drops ([render.com/docs/disks](https://render.com/docs/disks)). Do it outside judging hours when you can.

| Piece | What you see | Do this |
|---|---|---|
| **Relay socket** | Calls end after the disclaimer, or the report says "This call did not complete, so nothing was scored"; log `refused unsigned relay handshake` | Run the smoke check. A FAIL on the signed TwiML check means `PUBLIC_BASE_URL` or `TWILIO_AUTH_TOKEN` on Render differs from what Twilio signs; `PUBLIC_WS_URL` must be exactly `wss://HOST/ws/relay`. Fix in **Environment**, **Save and deploy**. More causes: `FIRST_CALL.md` step 7. |
| **Whole service down** | `/healthz` not 200, smoke check fails everything | Service **Events** and **Logs** first. Render restarts an instance after repeated health-check failures by itself ([troubleshooting](https://render.com/docs/troubleshooting-deploys)). If it began with a deploy, roll back (below). **Manual Deploy > Restart service** reruns the same commit and config ([deploys](https://render.com/docs/deploys)). |
| **LLM provider errors** | Log `caller llm failed: error:<Type>`; the caller sounds scripted | Nothing breaks: on an error or a 6 s timeout (`TURN_TIMEOUT_S`) the turn uses a scripted line and the call goes on. If it persists, check the provider's status page and key, or point `LLM_BASE_URL`/`CALLER_MODEL_ID` at another provider, or clear `LLM_API_KEY` for a fully scripted caller. |
| **Disk full** | Browser practice calls end with 503 "the call could not be saved: end it again"; phone calls log database write errors. `/healthz` stays green: it only reads (Known limits 5) | Raise the disk size on the service's disk settings: increasing is possible without downtime, decreasing never is ([render.com/docs/disks](https://render.com/docs/disks)). Before Feb 20, raise the disk; do not purge: it would delete the first live calls (from Dec 15) and the reports cited when the live issues were closed (D27). |
| **Database lost or corrupted** | Reports gone, errors reading the db | Last resort, not tested: Render snapshots the disk every 24 hours, keeps each 7 days, and restores from the service's **Disk** page, losing every change after the snapshot. The same page says not to restore a disk that backs a database (it names MySQL and MongoDB) and to use the database's own backups ([disks](https://render.com/docs/disks)). For SQLite that means a copy taken as in the turn-off section. |
| **Number suspended** | Calls to the number fail, Console shows the account suspended | The cause Twilio documents is a zero balance: add funds, wait 5 to 10 minutes, sign out and back in if it persists ([help.twilio.com/articles/223183248](https://help.twilio.com/articles/223183248-What-happens-if-my-Twilio-balance-reaches-zero-)). Then rerun the smoke check and make one real call. |

## Roll back a bad deploy (Render)
1. Service > **Deploys**, find the last good deploy, click **Rollback**, then **Rollback to this deploy** ([render.com/docs/rollbacks](https://render.com/docs/rollbacks)).
2. Render starts a new deploy from that deploy's build artifact, which is faster than a rebuild. It works only while that artifact is still kept.
3. The rollback runs with the target deploy's env values, start command and health check path, but keeps the current disk: the db is not rolled back. Saved settings are not overwritten, so the **next** normal deploy uses the current env values again: if the bad change was an env edit, fix it in **Environment** too. A Dashboard rollback turns autodeploys off (ours is already off: `autoDeployTrigger: "off"` in `render.yaml`).
4. Rerun the smoke check. Turn autodeploys back on only after the fix, from **Settings**; ours stays off through Feb 19.

## Retention (D27)
**Off until after Feb 19.** `RETENTION_DAYS` defaults to `0`, which keeps every call; leave it unset or `0` on Render through judging. After winners are announced (or when turning off, Feb 20), set `RETENTION_DAYS` to N: each server start then deletes calls started more than N days before (UTC) with their transcript, events, feedback, contests and recording id; uploaded cards stay. A purged report link gets the report page with "No report with that link" (the API answers 404). `python scripts/purge_old_calls.py` runs the same purge by hand and prints the rows deleted. The purge does not touch recordings stored in Twilio (not checked how long Twilio keeps them).

## Turn things off: Sat Feb 20, 2027
Keep everything up through Fri Feb 19 (winners at 2:00 PM PT). On **Sat Feb 20, 2027**:
1. **Keep a copy** of the db before suspending, if you want the calls (Render's snapshots last only 7 days). The db runs in WAL mode, so copying the file alone can miss recent writes. In the service's **Shell** page run `python -c "import sqlite3; sqlite3.connect('/var/data/under150.db').backup(sqlite3.connect('/var/data/copy.db'))"`, then download `copy.db` (the disks page describes `scp` and Magic-Wormhole for this).
2. **Render:** suspend the service from the Dashboard, or with the API's `POST /v1/services/{serviceId}/suspend` ([api-docs.render.com/reference/suspend-service-1](https://api-docs.render.com/reference/suspend-service-1)). Delete it, disk included, once the copy is safe. Check the Render billing page to confirm charges stopped (not verified here).
3. **Twilio:** release the number. Releasing it means Twilio stops answering calls and stops the monthly fee, and the number can go to another customer ([twilio.com/docs/phone-numbers/api/incomingphonenumber-resource](https://www.twilio.com/docs/phone-numbers/api/incomingphonenumber-resource)). A suspended account still pays for its numbers ([help.twilio.com/articles/223183248](https://help.twilio.com/articles/223183248-What-happens-if-my-Twilio-balance-reaches-zero-)), so letting the balance run out does not stop the charge. Delete the usage triggers and turn auto-recharge off.
4. **LLM:** revoke the `LLM_API_KEY` in the provider's console.

## Not verified
- Twilio's Console steps for auto-recharge: the help article would not load here; only the recommendation to use one is cited.
- That Render charges stop at suspend: the docs read here do not say. Confirm on the billing page.
- Any LLM provider's spend-limit feature.
- Causes of a Twilio suspension other than a zero balance.
- How Render assigns a log level to the app's plain stderr lines.
- The Shell backup command and a snapshot restore of a SQLite disk: neither was run on Render.
