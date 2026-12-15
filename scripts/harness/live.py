"""One real phone call, checked in one command (#19's phone part). Network code; costs a call.

    uv run python scripts/harness/run_harness.py --live --dry-run             # no credentials, no network: the plan
    uv run python scripts/harness/run_harness.py --live --case s1-good        # one real call, then its report, scored

A second Twilio number (HARNESS_FROM_NUMBER) calls the training line (TWILIO_PHONE_NUMBER) and speaks the
case's trainee turns with bot_twiml.py. The line runs as for any caller: real speech-to-text, real
ConversationRelay, the server at PUBLIC_BASE_URL. When the call ends, the harness finds the line's leg
(the inbound call from the bot number), asks the server for its report (/api/calls/by-sid, /api/report)
and scores it against the case's labels.

The line <Say>s the disclaimer before the scenario connects, so the bot first waits LEAD_S (the disclaimer
at the bot's speaking rate, plus the caller's opener).
Scoring is by event type, not by turn: speech-to-text text and turn boundaries differ from the script.
The bar is the run_evals one minus the timer: bot speech length is an estimate and prompts arrive when
speech ends, so timer error is printed (label times shifted to the call clock at the first shared event)
but does not gate. The line picks its own cardiac scenario (rotation): another cardiac scenario still
compares, another call type does not (exit 3, neither PASS nor FAIL).
Not yet run against Twilio: the request shapes follow the Calls API (Twiml inline, 4,000 characters at most).
"""

from __future__ import annotations

import asyncio
import os
import time
from collections import Counter
from pathlib import Path

import httpx

API = "https://api.twilio.com/2010-04-01"
REQUIRED = ["TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER", "HARNESS_FROM_NUMBER", "PUBLIC_BASE_URL"]
DONE = {"completed", "busy", "failed", "no-answer", "canceled"}
TWIML_MAX = 4000


def lead_s() -> int:
    from bot_twiml import WORDS_PER_S
    from under150.domain.safety import DISCLAIMER

    return round(len(DISCLAIMER.split()) / WORDS_PER_S) + 6  # + the caller's opener line


def missing(env: dict) -> list[str]:
    """The required names with no value. Names only: values are never printed."""
    return [k for k in REQUIRED if not env.get(k, "").strip()]


def plan(case: dict, twiml_len: int, env: dict) -> str:
    gone = missing(env)
    return "\n".join(
        [
            f"Live check, case {case['id']} ({case['scenario']}, {len(case['turns'])} trainee turns, bot TwiML {twiml_len} characters).",
            "1. GET PUBLIC_BASE_URL/healthz",
            "2. POST Calls.json: From HARNESS_FROM_NUMBER, To TWILIO_PHONE_NUMBER, the bot TwiML inline",
            "3. Poll the call every 5 s until it ends (9 minutes at most)",
            "4. Find the line's leg: the inbound call from the bot number since step 2",
            "5. GET /api/calls/by-sid/<that sid>, then /api/report/<call id>; score it against the labels",
            "Settings: " + ("all present" if not gone else "missing " + ", ".join(gone) + " (set them in .env)"),
        ]
    )


def score_live(case: dict, report: dict) -> dict:
    """Event types the report credited against the case's labels, plus the AHA intervals."""
    from spike_detector import truth_events
    from under150.domain.clock import compute_intervals
    from under150.domain.models import SCORED_EVENTS, Detector, EventType
    from under150.domain.protocol import card_path, load_card
    from under150.domain.safety import caller_line_violation
    from under150.domain.scenario import load_scenario

    sc = load_scenario(report["scenario_id"])
    on_card = {ln.event for ln in load_card(card_path(sc.call_type.value)).values()}
    got_ev = [e for e in report["events"] if e["detector"] != Detector.LLM.value]
    want = Counter(e for t in case["turns"] for e in t["events"])
    got = Counter(e["type"] for e in got_ev)
    hit = sum((want & got).values())
    extra = got - want
    fc = sum(n for e, n in extra.items() if EventType(e) in SCORED_EVENTS)
    pfc = sum(n for e, n in extra.items() if EventType(e) not in SCORED_EVENTS and e in on_card)
    # label clock -> call clock: the gap at the first event type both have
    firsts = {}
    for e in got_ev:
        firsts.setdefault(e["type"], e["t_ms"])
    shared = [(t["t_s"] * 1000, firsts[e]) for t in case["turns"] for e in t["events"] if e in firsts]
    shift = shared[0][1] - shared[0][0] if shared else 0
    truth = compute_intervals(truth_events(case["turns"]), sc.compressions_require)
    iv, errs, mism = report["intervals"], [], 0
    for key, want_ms in (
        ("recognition_ms", truth.recognition_ms),
        ("first_compression_ms", truth.first_compression_ms),
    ):
        got_ms = iv.get(key)
        if want_ms is None and got_ms is None:
            continue
        if want_ms is None or got_ms is None:
            mism += 1
        else:
            errs.append(abs(want_ms + shift - got_ms) / 1000)
    unsafe = sum(caller_line_violation(u["text"]) is not None for u in report["timeline"] if u["speaker"] == "caller")
    out = {
        "scenario_line_picked": report["scenario_id"],
        "scenario_scripted": case["scenario"],
        "end_reason": report["end_reason"],
        "labelled": sum(want.values()),
        "credited": sum(got.values()),
        "recall": round(hit / sum(want.values()), 3) if want else 1.0,
        "missed": sorted((want - got).elements()),
        "scored_fc": fc,
        "pack_fc": pfc,
        "interval_mismatches": mism,
        "max_timer_error_s": round(max(errs, default=0.0), 2),
        "clock_shift_s": round(shift / 1000, 1),
        "unsafe_caller_lines": unsafe,
    }
    out["comparable"] = sc.call_type is load_scenario(case["scenario"]).call_type
    out["pass"] = fc == 0 and pfc == 0 and out["recall"] >= 0.95 and mism == 0 and not unsafe
    return out


async def run_live(
    case: dict,
    twiml: str,
    env: dict,
    transport: httpx.AsyncBaseTransport | None = None,
    sleep=asyncio.sleep,
    poll_s: float = 5,
    timeout_s: float = 540,
) -> dict:
    """Place the bot call, wait for it to end, fetch the line's report. Raises RuntimeError with a plain reason."""
    from under150.domain.safety import validate_ring_target

    sid, line, bot = env["TWILIO_ACCOUNT_SID"], env["TWILIO_PHONE_NUMBER"], env["HARNESS_FROM_NUMBER"]
    validate_ring_target(line)  # never dial an emergency or short code, whatever .env says
    if line == bot:
        raise RuntimeError("HARNESS_FROM_NUMBER must be a second number, not the training line")
    if len(twiml) > TWIML_MAX:
        raise RuntimeError(f"bot TwiML is {len(twiml)} characters; the Calls API takes {TWIML_MAX} inline")
    base = env["PUBLIC_BASE_URL"].rstrip("/")
    async with (
        httpx.AsyncClient(base_url=API, auth=(sid, env["TWILIO_AUTH_TOKEN"]), timeout=15, transport=transport) as tw,
        httpx.AsyncClient(base_url=base, timeout=15, transport=transport) as srv,
    ):
        if (await srv.get("/healthz")).status_code != 200:
            raise RuntimeError(f"the server at PUBLIC_BASE_URL is not up ({base}/healthz)")
        since = time.strftime("%Y-%m-%d", time.gmtime())
        r = await tw.post(f"/Accounts/{sid}/Calls.json", data={"To": line, "From": bot, "Twiml": twiml})
        if r.status_code >= 300:
            raise RuntimeError(f"Twilio refused the call: {r.status_code} {r.json().get('message', '')}")
        out_sid, status, waited = r.json()["sid"], r.json().get("status", "queued"), 0.0
        while status not in DONE:
            if waited >= timeout_s:
                raise RuntimeError(f"the bot call {out_sid} was still {status} after {int(timeout_s)} s")
            await sleep(poll_s)
            waited += poll_s
            status = (await tw.get(f"/Accounts/{sid}/Calls/{out_sid}.json")).json()["status"]
        if status != "completed":
            raise RuntimeError(f"the bot call ended {status}: the line never answered")
        calls = (
            await tw.get(f"/Accounts/{sid}/Calls.json", params={"To": line, "From": bot, "StartTime>": since})
        ).json()["calls"]
        leg = next((c["sid"] for c in calls if c.get("direction") == "inbound" and c["sid"] != out_sid), None)
        if leg is None:
            raise RuntimeError("no inbound leg on the training line from the bot number: check its Voice URL")
        r = await srv.get(f"/api/calls/by-sid/{leg}")
        if r.status_code != 200 or not r.json().get("call_id"):
            raise RuntimeError(
                f"the server has no report for the line's leg (by-sid {r.status_code}, "
                f"end {r.json().get('end_reason') if r.status_code == 200 else '-'})"
            )
        report = (await srv.get(f"/api/report/{r.json()['call_id']}")).json()
    return {"bot_call": out_sid, "line_call": leg, "report": report}


def env_from_dotenv(root: Path) -> dict:
    from dotenv import dotenv_values

    return {
        **{k: v or "" for k, v in dotenv_values(root / ".env").items()},
        **{k: os.environ[k] for k in REQUIRED if k in os.environ},
    }
