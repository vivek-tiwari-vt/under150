"""#19 phone part: run_harness --live places one bot call, waits, and scores the line's report (Twilio faked)."""

import json
import sys
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts" / "harness"), str(ROOT / "scripts" / "bench")]
import live  # noqa: E402
import run_harness  # noqa: E402
from bot_twiml import bot_twiml  # noqa: E402

SEED = {c["id"]: c for c in map(json.loads, (ROOT / "evals" / "seed_cases.jsonl").read_text().splitlines())}
ENV = {
    "TWILIO_ACCOUNT_SID": "AC1",
    "TWILIO_AUTH_TOKEN": "tok",
    "TWILIO_PHONE_NUMBER": "+13125550100",
    "HARNESS_FROM_NUMBER": "+13125550199",
    "PUBLIC_BASE_URL": "https://line.example",
}


async def _sim_report(monkeypatch, tmp_path, case, shift_ms=8000):
    """A real report from the simulator engine, moved later as if the disclaimer played first."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "h.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    rep = (await run_harness.run_all([case]))[0]["report"]
    for e in rep["events"]:
        e["t_ms"] += shift_ms
    rep["intervals"] = {k: v + shift_ms if v is not None else None for k, v in rep["intervals"].items()}
    return rep


def _twilio(report, placed):
    statuses = iter(["ringing", "in-progress", "completed"])

    def handle(req: httpx.Request) -> httpx.Response:
        p = req.url.path
        if req.url.host == "line.example":
            return {
                "/healthz": httpx.Response(200, json={"ok": True}),
                "/api/calls/by-sid/CAline": httpx.Response(200, json={"call_id": "r1", "end_reason": "hangup"}),
                "/api/report/r1": httpx.Response(200, json=report),
            }[p]
        if req.method == "POST" and p.endswith("/Calls.json"):
            placed.append(dict(httpx.QueryParams(req.content.decode())))
            return httpx.Response(201, json={"sid": "CAbot", "status": "queued"})
        if p.endswith("/Calls/CAbot.json"):
            return httpx.Response(200, json={"status": next(statuses)})
        if p.endswith("/Calls.json"):
            return httpx.Response(
                200,
                json={
                    "calls": [{"sid": "CAbot", "direction": "outbound-api"}, {"sid": "CAline", "direction": "inbound"}]
                },
            )
        raise AssertionError(p)

    return httpx.MockTransport(handle)


async def _nap(_):
    return None


async def test_one_live_call_is_placed_found_and_scored(monkeypatch, tmp_path):
    case = SEED["s1-good"]
    report, placed = await _sim_report(monkeypatch, tmp_path, case), []
    got = await live.run_live(case, bot_twiml(case), ENV, transport=_twilio(report, placed), sleep=_nap)
    assert got["line_call"] == "CAline" and placed[0]["To"] == ENV["TWILIO_PHONE_NUMBER"]
    assert placed[0]["From"] == ENV["HARNESS_FROM_NUMBER"] and placed[0]["Twiml"].startswith("<?xml")
    m = live.score_live(case, got["report"])
    assert (m["recall"], m["scored_fc"], m["interval_mismatches"], m["max_timer_error_s"]) == (1.0, 0, 0, 0.0)
    assert m["clock_shift_s"] == 8.0 and m["pass"]


async def test_a_missed_step_fails_the_bar(monkeypatch, tmp_path):
    case = SEED["s1-good"]
    report = await _sim_report(monkeypatch, tmp_path, case)
    report["events"] = [e for e in report["events"] if e["type"] != "asked_callback"]
    m = live.score_live(case, report)
    assert m["missed"] == ["asked_callback"] and not m["pass"]


async def test_the_line_is_never_an_emergency_number():
    with pytest.raises(ValueError):
        await live.run_live(SEED["s1-good"], "<Response/>", {**ENV, "TWILIO_PHONE_NUMBER": "911"})


def test_missing_settings_exit_2_with_names_only(monkeypatch, capsys):
    monkeypatch.setattr(live, "env_from_dotenv", lambda root: {"TWILIO_AUTH_TOKEN": "secret-value"})
    monkeypatch.setattr(sys, "argv", ["run_harness.py", "--live"])
    assert run_harness.main() == 2
    out = capsys.readouterr().out
    assert "TWILIO_ACCOUNT_SID" in out and "HARNESS_FROM_NUMBER" in out and "secret-value" not in out


def test_dry_run_needs_no_credentials(monkeypatch, capsys):
    monkeypatch.setattr(live, "env_from_dotenv", lambda root: {})
    monkeypatch.setattr(sys, "argv", ["run_harness.py", "--live", "--dry-run", "--case", "od-good"])
    assert run_harness.main() == 0
    assert "case od-good" in capsys.readouterr().out


def test_the_bot_waits_out_the_disclaimer():
    assert bot_twiml(SEED["s1-good"], lead_s=live.lead_s()).startswith(
        f'<?xml version="1.0" encoding="UTF-8"?><Response><Pause length="{live.lead_s()}"/>'
    )
    assert live.lead_s() >= 15


async def test_a_pack_script_on_a_cardiac_line_is_not_comparable(monkeypatch, tmp_path):
    report = await _sim_report(monkeypatch, tmp_path, SEED["s1-good"])
    assert live.score_live(SEED["od-good"], report)["comparable"] is False


async def test_a_network_failure_is_one_clear_line(monkeypatch, capsys):
    def boom(*a, **k):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(live, "env_from_dotenv", lambda root: ENV)
    monkeypatch.setattr(run_harness.asyncio, "run", boom)
    monkeypatch.setattr(live, "run_live", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["run_harness.py", "--live"])
    assert run_harness.main() == 1
    assert "FAIL: ConnectError: no route" in capsys.readouterr().out
