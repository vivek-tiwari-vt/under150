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
