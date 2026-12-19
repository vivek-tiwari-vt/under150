# Under150

**Take the call before it’s real.** Practice answering a 911 call with a fictional AI caller, see which questions you missed and replay the moment that mattered.

[**▶ Watch the 2-minute demo on YouTube**](https://youtu.be/mZYPTExe5AY) · [Take a practice call](https://under150.vercel.app/practice.html?scenario=s1_gasping_bed) · [Sample report](https://under150.vercel.app/report.html?id=sample) · [Run locally](#run-locally)

[![CI](https://github.com/vivek-tiwari-vt/under150/actions/workflows/ci.yml/badge.svg)](https://github.com/vivek-tiwari-vt/under150/actions/workflows/ci.yml)
[![MIT license](https://img.shields.io/badge/license-MIT-2563eb)](LICENSE)
[![Python 3.11 or newer](https://img.shields.io/badge/python-3.11%2B-3776AB)](pyproject.toml)

[![Watch Under150 on YouTube. Which door? A dispatcher listens as an apartment window lights up.](docs/media/under150-demo.jpg)](https://youtu.be/mZYPTExe5AY)

[Hear the call](https://youtu.be/mZYPTExe5AY) · [0:49 Review the report](https://youtu.be/mZYPTExe5AY?t=49) · [1:04 Retry the missed question](https://youtu.be/mZYPTExe5AY?t=64) · [1:24 See how it works](https://youtu.be/mZYPTExe5AY?t=84)

Built with **Twilio ConversationRelay** for the Twilio Voice AI Hackathon · Track 2 · Voice-First NPC

> [!IMPORTANT]
> **Training only.** All scenarios, callers and addresses are fictional. Under150 cannot dispatch help. The practice cards are for training and carry no clinical certification. Use fictional details in practice sessions. In a real emergency, contact local emergency services.

## Which door?

Teresa’s dad just collapsed. She gives you the street address. You recognize cardiac arrest in **39 seconds** and finish the required instructions in **60 seconds**. Both practice targets are green.

**Which apartment should the crew go to?**

In a live Twilio browser test, the synthetic trainee missed that question. Under150 flagged the omission and quoted the location rule. With **Retry this moment**, the trainee returned to the opening exchange and asked for the unit two seconds after the cue.

> **Teresa** — “Apartment 3B.”

[Try Teresa’s scenario](https://under150.vercel.app/practice.html?scenario=s1_gasping_bed) · [See the scoring rules](https://under150.vercel.app/how.html) · [Why these targets?](https://under150.vercel.app/why.html)

## Take your first call

1. **Answer.** Choose a scenario, select **Continue** and acknowledge the training notice. Type a reply or hold the microphone button to speak. The simulator works without a Twilio access code.
2. **Listen.** If the caller dodges a question, ask again. The timeline distinguishes asking for a fact from receiving it.
3. **Review.** Select **End call** or press <kbd>*</kbd>. Read the transcript alongside the timeline and the practice card behind each feedback note.
4. **Retry.** When the report offers a drill, replay that exchange in the simulator and compare both attempts.

<details>
<summary><strong>See a practice call and its report</strong></summary>

These simulator examples have their own call times.

[![Under150 practice line with the 90-second and 150-second targets](docs/media/landing-v2.jpg)](https://under150.vercel.app/)

![A simulated call progressing from the opening question to the debrief](docs/media/practice-call.webp)

[![A sample report with the two practice targets, a timeline of questions and a breakdown of speaking time](docs/media/report-v2.jpg)](https://under150.vercel.app/report.html?id=sample)

</details>

## Practice library

The [16 scenarios](data/scenarios/) cover six call types. Cardiac arrest calls have two timed targets. The other five call types use unscored review checklists.

| Call type | What to listen for |
| --- | --- |
| Cardiac arrest | A caller describes gasping as breathing or leaves out the apartment number. |
| Choking | A coworker who was coughing suddenly goes quiet. |
| Stroke | The caller knows when symptoms were noticed. When was the person last known to be well? |
| Overdose | A roommate mentions unusual breathing but leaves out the naloxone kit. |
| Structure fire | The caller made it outside. Who is still in the building? |
| Domestic violence | The caller is whispering. Can they speak safely? |

Three simulator scenarios add a dropped call, a caller who struggles to calm down or a bystander taking the phone. Trainers can upload a practice card using the [sample CSV](web/example-card.csv), map it to the cardiac checks and review common misses across sessions.

## How scoring works

**The AI plays the caller. The rules keep score.** The session tracks what the trainee has asked, what the caller can reveal and when each step occurred. For example, Teresa’s apartment number stays out of the model prompt until the trainee asks for it.

| Practice target | What the clock measures |
| --- | --- |
| **90 seconds** | When the trainee recognizes cardiac arrest, by naming it or giving instructions for hand placement or pushing. |
| **150 seconds** | When the trainee finishes the required spoken instructions. The app cannot observe physical compressions. |

Twilio ConversationRelay streams speech transcripts and interruption events to FastAPI over a WebSocket. When the trainee interrupts, the session records how much of the reply they heard. The [scoring code](src/under150/domain/) uses the same rules for browser and phone calls. Each feedback note links back to the relevant practice card.

[Architecture](docs/ARCHITECTURE.md) · [API and WebSocket events](docs/API_CONTRACT.md) · [Scenario authoring](docs/AUTHORING.md) · [Safety rules](docs/SAFETY.md)

## Run locally

Install [uv](https://docs.astral.sh/uv/) and use Python 3.11 or newer. The simulator runs with scripted replies and a local SQLite database when you leave the provider keys unset.

```bash
git clone https://github.com/vivek-tiwari-vt/under150.git
cd under150
uv sync --locked
uv run uvicorn under150.api.app:app --port 8000
```

Open [the local simulator](http://127.0.0.1:8000/practice.html) or [the sample report](http://127.0.0.1:8000/report.html?id=sample).

### Connect live voice

For dial-in, **Ring me** or **Call from browser**, follow the [Twilio setup guide](docs/FIRST_CALL.md). Use [the environment template](.env.example) for local configuration. Keep credentials on the server. Browser calling and Ring me require a session access code and share a rate limit. Live calls can incur provider charges.

The [hosted app](https://under150.vercel.app/) runs on Vercel with Turso. All three voice paths have produced saved reports in [live testing](https://github.com/vivek-tiwari-vt/under150/blob/e55eee59e434af66dbb7da3413e21eaf01508398/docs/DECISIONS.md#L396-L410). See [security and spending controls](SECURITY.md) before hosting your own line.

## Evaluation

**231 of 231 scripted calls** produced identical events, rule IDs and timestamps on replay (196 seed, 30 harness, 5 curveball). This measures reproducibility. To check accuracy, we also compared the scorer against labels on unseen calls.

The latest blind set of 20 cardiac calls exposed **two incorrect credits and one timing mismatch**. The [evaluation notes](docs/EVALS.md) explain the acceptance criteria. These are offline checks of the training software. They do not establish clinical effectiveness or speech recognition accuracy.

<details>
<summary><strong>Reproduce the results</strong> · Tests, datasets and commands</summary>

Run these from the repository root. The fitted sets include examples used to refine the rules. The blind set was held out during that work.

| Command | Result |
| --- | --- |
| `uv run pytest -q` | 755 tests passed on [e55eee5](https://github.com/vivek-tiwari-vt/under150/commit/e55eee59e434af66dbb7da3413e21eaf01508398). |
| `uv run python scripts/run_evals.py --engine src` | **PASS** · Fitted set · 196 calls, 1252 trainee turns, recall 0.996, precision 0.992, false credits 0, pack false credits 0, interval mismatches 0, max timer error 0.0 s |
| `uv run python scripts/run_evals.py --engine src --cases evals/blind_packs_L.jsonl` | **FAIL** · Blind set L · 20 cardiac calls, 236 turns, recall 0.966, precision 0.962, false credits 2, pack false credits 0, interval mismatches 1, max timer error 0.0 s |
| `uv run python scripts/harness/run_harness.py` | **PASS** · [Offline simulator](docs/HARNESS.md) · 30 scripted calls, 318 turns, recall 1.0, precision 0.977, false credits 0, pack false credits 0, interval mismatches 0 |
| `uv run python scripts/rescore_evals.py` | 231 identical replays, zero differences |
| `uv run python scripts/run_evals.py --engine spike` | **PASS** · Early prototype · 19 calls, 155 turns, recall 0.966, precision 1.0 |

</details>

## License

[MIT](LICENSE) · Vivek Tiwari
