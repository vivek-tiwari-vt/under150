"""Known limit 7: calls older than RETENTION_DAYS are purged with everything that hangs off them, at startup and
from scripts/purge_old_calls.py. Newer calls, uploaded cards and their lines stay."""

import calendar
import os
import subprocess
import sys
import time
from pathlib import Path

from fastapi.testclient import TestClient

from under150.api import app as appmod
from under150.domain.models import Detector, EventType, ProtocolEvent, ProtocolLine
from under150.store import repo

NOW = calendar.timegm((2027, 2, 19, 12, 0, 0))
DAY = 86_400


def _age(conn, call_id: str, days: float) -> None:
    stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(NOW - days * DAY))
    conn.execute("UPDATE calls SET started_at = ? WHERE id = ?", (stamp, call_id))


def _full_call(conn, days: float, trainee: str | None = None) -> str:
    cid = repo.create_call(conn, "s1_gasping_bed", "dial_in", trainee, call_sid="CA" + os.urandom(4).hex())
    conn.execute("UPDATE calls SET recording_sid = 'RE123' WHERE id = ?", (cid,))
    repo.save_utterance(conn, cid, "trainee", 1000, "What's the address?")
    repo.save_events(
        conn, cid, [ProtocolEvent(type=EventType.ASKED_ADDRESS, t_ms=1000, utterance="x", detector=Detector.MANUAL)]
    )
    repo.save_contest(conn, cid, 0, "misheard")
    conn.execute("INSERT INTO feedback(call_id, kind, message) VALUES (?, 'missed', 'm')", (cid,))
    _age(conn, cid, days)
    return cid


def _count(conn, table: str, where: str = "1", args=()) -> int:
    return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {where}", args).fetchone()[0]


def _seed(conn):
    old = _full_call(conn, 90, "t_old")
    conn.execute("UPDATE trainees SET first_seen = '2026-11-01 00:00:00' WHERE id = 't_old'")
    drill = repo.create_call(conn, "s1_gasping_bed", "browser")  # a recent drill of an old call goes with it
    repo.save_drill(conn, drill, old, "asked_apartment", 1000, 900)
    card = repo.save_card(
        conn,
        "My card",
        "line_id,step,text",
        [ProtocolLine(line_id="L1", step="Address", text="Get it.", event="", source="test")],
    )
    repo.save_call_card(conn, old, card)
    new = _full_call(conn, 5, "t_new")
    conn.execute("INSERT INTO rate_hits(key, t) VALUES ('k_old', ?), ('k_new', ?)", (NOW - 2 * DAY, NOW - 60))
    return old, drill, new, card


def test_purge_drops_old_calls_and_everything_tied_to_them():
    conn = repo.connect(":memory:")
    old, drill, new, card = _seed(conn)
    gone = repo.purge(conn, 60, NOW)
    assert repo.get_call(conn, old) is None and repo.get_call(conn, drill) is None
    for table in ("utterances", "events", "feedback", "contests", "call_cards"):
        assert _count(conn, table, "call_id IN (?, ?)", (old, drill)) == 0, table
    assert _count(conn, "drills") == 0
    assert _count(conn, "trainees", "id = 't_old'") == 0 and _count(conn, "trainees", "id = 't_new'") == 1
    assert _count(conn, "rate_hits", "key = 'k_old'") == 0 and _count(conn, "rate_hits", "key = 'k_new'") == 1
    assert repo.get_call(conn, new) is not None and _count(conn, "utterances", "call_id = ?", (new,)) == 1
    assert repo.get_card(conn, card) is not None  # a trainer's card is not call data
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert gone["calls"] == 2 and gone["rate_hits"] == 1


def test_zero_days_keeps_everything():
    conn = repo.connect(":memory:")
    _seed(conn)
    before = _count(conn, "calls")
    assert repo.purge(conn, 0, NOW) == {} and _count(conn, "calls") == before


def test_startup_purges_with_the_retention_setting(monkeypatch, tmp_path):
    path = str(tmp_path / "start.db")
    monkeypatch.setenv("DATABASE_PATH", path)
    monkeypatch.setenv("RETENTION_DAYS", "30")
    conn = repo.connect(path)
    old = repo.create_call(conn, "s1_gasping_bed")
    conn.execute("UPDATE calls SET started_at = datetime('now', '-31 days') WHERE id = ?", (old,))
    keep = repo.create_call(conn, "s1_gasping_bed")
    conn.close()
    with TestClient(appmod.app) as c:
        assert c.get("/healthz").status_code == 200
        assert repo.get_call(appmod.db(), old) is None and repo.get_call(appmod.db(), keep) is not None


def test_purge_script_uses_the_setting(tmp_path):
    path = str(tmp_path / "script.db")
    conn = repo.connect(path)
    old = repo.create_call(conn, "s1_gasping_bed")
    conn.execute("UPDATE calls SET started_at = datetime('now', '-61 days') WHERE id = ?", (old,))
    conn.close()
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "DATABASE_PATH": path, "RETENTION_DAYS": "60"}
    out = subprocess.run(
        [sys.executable, str(root / "scripts" / "purge_old_calls.py")], env=env, capture_output=True, text=True
    )
    assert out.returncode == 0, out.stderr
    assert "calls: 1" in out.stdout
    assert repo.get_call(repo.connect(path), old) is None


def test_the_default_never_purges_a_call_from_dec_15_before_feb_20(monkeypatch):
    """Judging runs Feb 4 to 16 and winners are named Feb 19: with the default setting, no start of the server
    in that time may delete a call made on or after Dec 15, 2026 (the first live calls and the reports cited
    when the live issues were closed). The purge keys on calls.started_at, UTC."""
    from under150 import config

    monkeypatch.delenv("RETENTION_DAYS", raising=False)
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)  # the default, not a local .env
    days = config.load().retention_days
    conn = repo.connect(":memory:")
    cid = repo.create_call(conn, "s1_gasping_bed")
    conn.execute("UPDATE calls SET started_at = '2026-12-15 00:00:00' WHERE id = ?", (cid,))
    start, end = calendar.timegm((2026, 12, 15, 0, 0, 0)), calendar.timegm((2027, 2, 20, 0, 0, 0))
    for now in range(start, end, 3600):  # a restart every hour of the window
        repo.purge(conn, days, now)
        assert repo.get_call(conn, cid) is not None, time.strftime("%Y-%m-%d %H:%M", time.gmtime(now))


async def test_a_purged_report_is_a_clean_404_and_the_page_still_loads():
    import httpx

    conn = appmod.db()
    cid = repo.create_call(conn, "s1_gasping_bed")
    conn.execute("UPDATE calls SET started_at = '2026-01-01 00:00:00' WHERE id = ?", (cid,))
    repo.purge(conn, 30, NOW)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test") as c:
        r = await c.get(f"/api/report/{cid}")
        assert r.status_code == 404 and r.json() == {"error": "no such report"}
        assert (await c.get(f"/api/report/{cid}/audio")).status_code == 404
        assert (await c.post(f"/api/report/{cid}/contest", json={"event_index": 0, "note": "x"})).status_code == 404
        assert (await c.post("/api/sim/start", json={"drill_of": cid})).status_code == 404
        assert (await c.get(f"/report.html?id={cid}")).status_code == 200
