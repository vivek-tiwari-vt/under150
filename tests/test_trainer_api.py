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


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test")


def _call(conn, kind, rec, comp, end="hangup", tid=None, scenario="s1_gasping_bed", missed=()):
    cid = repo.create_call(conn, scenario, kind, tid)
    repo.save_feedback(
        conn,
        cid,
        [
            (FeedbackItem(kind="missed", message="m", protocol_line_id=lid, quoted_line=f"line {lid}"), trap)
            for lid, trap in missed
        ],
    )
    repo.finish_call(conn, cid, Intervals(recognition_ms=rec, first_compression_ms=comp), end)
    return cid


def _seed():
    conn = appmod.db()
    a, b = "t_" + "a" * 16, "t_" + "b" * 16
    _call(conn, "dial_in", 60_000, 140_000, tid=a, missed=[("L1", "missing_apartment")])
    _call(conn, "dial_in", 100_000, None, tid=a, missed=[("L5", "agonal_breathing"), ("L1", "missing_apartment")])
    _call(conn, "ring_me", 80_000, 160_000, tid=b, missed=[("L5", "agonal_breathing")])
    _call(conn, "simulator", 30_000, 90_000, missed=[("L5", None)])
    _call(conn, "drill", 10_000, None, missed=[("L5", None)] * 5)  # never counted
    _call(conn, "dial_in", None, None, end="break_character", tid=b)  # safety exit: never listed
    _call(conn, "dial_in", None, None, end="no_speech", tid=b)  # unscored
    _call(conn, "simulator", 20_000, 50_000, scenario="ch1_cant_speak_diner")  # pack: not timed
    return conn, a, b


async def test_needs_the_access_code():
    async with _client() as c:
        assert (await c.post("/api/trainer", json={})).status_code == 403
        assert (await c.post("/api/trainer", json={"access_code": "nope"})).status_code == 403


def _from(ip):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app, client=(ip, 1234)), base_url="http://test")


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(appmod, "_now", lambda: now[0])
    return now


async def _try(c, code):
    return (await c.post("/api/trainer", json={"access_code": code})).status_code


async def test_wrong_codes_back_off_per_client_and_never_check_a_code_while_waiting(clock):
    async with _from("10.0.0.1") as c:
        assert [await _try(c, "x") for _ in range(4)] == [403] * 4  # three free wrong codes, and the try after them
        assert await _try(c, CODE) == 429  # waiting: not even the right code is checked
        clock[0] += 1.1
        assert await _try(c, "x") == 403 and await _try(c, "x") == 429  # the wait doubles
        clock[0] += 2.1
        assert await _try(c, CODE) == 200
    async with _from("10.0.0.2") as other:
        assert await _try(other, CODE) == 200  # another client is not held up


async def test_a_judge_who_mistypes_once_or_twice_gets_in_at_once(clock):
    """D24: the first 3 wrong codes cost nothing, so a mistype never makes the right code wait."""
    for wrong in (1, 2, 3):
        async with _from(f"10.5.0.{wrong}") as c:
            assert [await _try(c, "x") for _ in range(wrong)] == [403] * wrong
            assert await _try(c, CODE) == 200


async def test_a_shared_tunnel_waits_seconds_not_ten_minutes(clock):
    async with _from("10.0.0.9") as c:
        for _ in range(40):  # a guesser behind the same tunnel
            await _try(c, "x")
            clock[0] += 0.5
        clock[0] += appmod.CODE_MAX_WAIT_S
        assert await _try(c, CODE) == 200  # the trainer gets in after at most 30 s


async def test_a_global_cap_stops_guessing_from_many_addresses(clock):
    for i in range(appmod.CODE_GLOBAL_CAP):
        async with _from(f"10.1.{i // 250}.{i % 250}") as c:
            assert await _try(c, "x") == 403
    async with _from("10.2.0.1") as c:
        assert await _try(c, CODE) == 429
    clock[0] += appmod.RING_WINDOW_S
    async with _from("10.2.0.1") as c:
        assert await _try(c, CODE) == 200


async def test_every_number_matches_its_shown_query():
    conn, a, b = _seed()
    async with _client() as c:
        d = (await c.post("/api/trainer", json={"access_code": CODE})).json()
    rates = {r["kind"]: r for r in d["rates"]["rows"]}
    assert rates["dial_in"] == {"kind": "dial_in", "calls": 2, "recognized_by_90s": 1, "compressions_by_150s": 1}
    assert rates["ring_me"]["recognized_by_90s"] == 1 and rates["ring_me"]["compressions_by_150s"] == 0
    assert rates["simulator"]["calls"] == 1 and "drill" not in rates  # the pack call and the drill are left out
    top = d["missed_lines"]["rows"][0]
    assert (top["protocol_line_id"], top["quoted_line"], top["times"]) == ("L5", "line L5", 3)
    for stat in ("rates", "missed_lines", "recent"):
        rows = [dict(r) for r in conn.execute(d[stat]["sql"], d[stat]["params"])]
        assert rows == d[stat]["rows"], stat
    assert {r["end_reason"] for r in d["recent"]["rows"]} >= {"hangup"} and "break_character" not in {
        r["end_reason"] for r in d["recent"]["rows"]
    }
    weak = {r["trainee_id"]: r["weakest_trap"] for r in d["weakest"]["rows"]}
    assert weak == {a: repo.weakest_cue(conn, a), b: repo.weakest_cue(conn, b)} and weak[a] == "missing_apartment"
    assert "weakest_cue" in d["weakest"]["source"]


async def test_trainer_page_is_served():
    async with _client() as c:
        r = await c.get("/trainer")
    assert r.status_code == 200 and "Trainer view" in r.text


async def test_wrong_codes_on_ring_me_and_the_voice_token_count_against_the_same_gate(clock):
    """One access code guards three routes: guessing through any of them must slow the guesser on all."""
    async with _from("10.0.0.7") as c:
        for route in ("/api/voice-token", "/api/ring-me", "/api/voice-token", "/api/trainer"):
            assert (await c.post(route, json={"access_code": "x", "to": "+15550001111"})).status_code == 403
        assert (await c.post("/api/voice-token", json={"access_code": "y"})).status_code == 429
        assert await _try(c, CODE) == 429  # the trainer view waits too


async def test_wrong_codes_on_any_route_reach_the_global_cap(clock):
    for i in range(appmod.CODE_GLOBAL_CAP):
        async with _from(f"10.3.{i // 250}.{i % 250}") as c:
            assert (await c.post("/api/ring-me", json={"access_code": "x", "to": "+15550001111"})).status_code == 403
    async with _from("10.4.0.1") as c:
        assert await _try(c, CODE) == 429
