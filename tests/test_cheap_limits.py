"""Two cheap limits from the pre-freeze list: /healthz reads the database, and contests are rate-limited."""

import sqlite3

import httpx

from under150.api import app as appmod
from under150.store import repo


def _client():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test")


async def test_healthz_goes_red_when_the_database_cannot_be_read(monkeypatch):
    async with _client() as c:
        assert (await c.get("/healthz")).status_code == 200
        broken = sqlite3.connect(":memory:")
        broken.close()
        monkeypatch.setattr(appmod, "db", lambda: broken)
        r = await c.get("/healthz")
    assert r.status_code == 503 and r.json()["ok"] is False


async def test_contests_are_rate_limited_per_client(make_event):
    cid = repo.create_call(appmod.db(), "s1_gasping_bed", "simulator")
    repo.save_events(appmod.db(), cid, [make_event("asked_address", 2)])
    repo.finish_call(appmod.db(), cid, appmod.Intervals(), "trainee_ended")
    async with _client() as c:
        codes = [
            (await c.post(f"/api/report/{cid}/contest", json={"event_index": 0})).status_code
            for _ in range(appmod.CONTESTS_PER_WINDOW + 1)
        ]
    assert codes[:-1] == [200] * appmod.CONTESTS_PER_WINDOW and codes[-1] == 429


async def test_an_empty_salt_with_an_access_code_is_loud_at_start_and_on_healthz(monkeypatch, tmp_path, caplog):
    """The gate stores the access code hashed under SERVER_SALT: with no salt a leaked db gives the code away to
    an offline guess. Still starts (tests and local runs have no salt), but says so."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "salt.db"))
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "some-code")
    monkeypatch.setenv("SERVER_SALT", "")
    async with appmod._lifespan(appmod.app):
        pass
    assert any("SERVER_SALT" in r.getMessage() and r.levelname == "WARNING" for r in caplog.records)
    async with _client() as c:
        r = await c.get("/healthz")
    assert r.status_code == 200 and any("SERVER_SALT" in w for w in r.json()["warnings"])
    monkeypatch.setenv("SERVER_SALT", "salted")
    async with _client() as c:
        assert "warnings" not in (await c.get("/healthz")).json()
