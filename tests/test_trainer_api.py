"""Trainer view: every number comes from the database, next to the query that produced it."""
import httpx
import pytest

from under150.api import app as appmod
from under150.domain.models import FeedbackItem, Intervals
from under150.store import repo

CODE = "trainer-code-123"


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "trainer.db"))
    monkeypatch.setenv("RING_ME_ACCESS_CODE", CODE)
    appmod._ring_log.clear()


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test")


def _call(conn, kind, rec, comp, end="hangup", tid=None, scenario="s1_gasping_bed", missed=()):
    cid = repo.create_call(conn, scenario, kind, tid)
    repo.save_feedback(conn, cid, [(FeedbackItem(kind="missed", message="m", protocol_line_id=lid, quoted_line=f"line {lid}"),
                                    trap) for lid, trap in missed])
    repo.finish_call(conn, cid, Intervals(recognition_ms=rec, first_compression_ms=comp), end)
    return cid


def _seed():
    conn = appmod.db()
    a, b = "t_" + "a" * 16, "t_" + "b" * 16
    _call(conn, "dial_in", 60_000, 140_000, tid=a, missed=[("L1", "missing_apartment")])
    _call(conn, "dial_in", 100_000, None, tid=a, missed=[("L5", "agonal_breathing"), ("L1", "missing_apartment")])
    _call(conn, "ring_me", 80_000, 160_000, tid=b, missed=[("L5", "agonal_breathing")])
    _call(conn, "simulator", 30_000, 90_000, missed=[("L5", None)])
    _call(conn, "drill", 10_000, None, missed=[("L5", None)] * 5)               # never counted
    _call(conn, "dial_in", None, None, end="break_character", tid=b)           # safety exit: never listed
    _call(conn, "dial_in", None, None, end="no_speech", tid=b)                 # unscored
    _call(conn, "simulator", 20_000, 50_000, scenario="ch1_cant_speak_diner")  # pack: not timed
    return conn, a, b


async def test_needs_the_access_code():
    async with _client() as c:
        assert (await c.post("/api/trainer", json={})).status_code == 403
        assert (await c.post("/api/trainer", json={"access_code": "nope"})).status_code == 403


async def test_wrong_codes_are_rate_limited():
    async with _client() as c:
        codes = [(await c.post("/api/trainer", json={"access_code": "x"})).status_code for _ in range(12)]
        right = (await c.post("/api/trainer", json={"access_code": CODE})).status_code
    assert codes[0] == 403 and codes[-1] == 429 and right == 429   # no more guesses, even a right one


async def test_every_number_matches_its_shown_query():
    conn, a, b = _seed()
    async with _client() as c:
        d = (await c.post("/api/trainer", json={"access_code": CODE})).json()
    rates = {r["kind"]: r for r in d["rates"]["rows"]}
    assert rates["dial_in"] == {"kind": "dial_in", "calls": 2, "recognized_by_90s": 1, "compressions_by_150s": 1}
    assert rates["ring_me"]["recognized_by_90s"] == 1 and rates["ring_me"]["compressions_by_150s"] == 0
    assert rates["simulator"]["calls"] == 1 and "drill" not in rates   # the pack call and the drill are left out
    top = d["missed_lines"]["rows"][0]
    assert (top["protocol_line_id"], top["quoted_line"], top["times"]) == ("L5", "line L5", 3)
    for stat in ("rates", "missed_lines", "recent"):
        rows = [dict(r) for r in conn.execute(d[stat]["sql"], d[stat]["params"])]
        assert rows == d[stat]["rows"], stat
    assert {r["end_reason"] for r in d["recent"]["rows"]} >= {"hangup"} and "break_character" not in {
        r["end_reason"] for r in d["recent"]["rows"]}
    weak = {r["trainee_id"]: r["weakest_trap"] for r in d["weakest"]["rows"]}
    assert weak == {a: repo.weakest_cue(conn, a), b: repo.weakest_cue(conn, b)} and weak[a] == "missing_apartment"
    assert "weakest_cue" in d["weakest"]["source"]


async def test_trainer_page_is_served():
    async with _client() as c:
        r = await c.get("/trainer")
    assert r.status_code == 200 and "Trainer view" in r.text
