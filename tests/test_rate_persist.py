"""The access-code and Ring me limits live in SQLite, so a restart does not hand out fresh tries (D10, D24)."""

import httpx

from under150.api import app as appmod

CODE = "persist-code-1"


def _client(ip="10.0.0.9"):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app, client=(ip, 1234)), base_url="http://test")


def _restart():
    """A new process: the same database file, a new connection, nothing in memory."""
    appmod._db.cache_clear()


async def test_ring_me_limit_survives_a_restart(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", CODE)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")

    async def fake_ring(self, to_e164, twiml_url, record=True):
        return "CA_fake1234"

    monkeypatch.setattr("under150.adapters.twilio.voice.TwilioVoice.ring", fake_ring)
    body = {"to": "+13125550100", "access_code": CODE}
    async with _client() as c:
        assert [(await c.post("/api/ring-me", json=body)).status_code for _ in range(3)] == [200] * 3
    _restart()
    async with _client() as c:
        assert (await c.post("/api/ring-me", json=body)).status_code == 429


async def test_wrong_code_backoff_survives_a_restart(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", CODE)
    async with _client() as c:
        assert [(await c.post("/api/trainer", json={"access_code": "x"})).status_code for _ in range(4)] == [403] * 4
    _restart()
    async with _client() as c:
        assert (await c.post("/api/trainer", json={"access_code": CODE})).status_code == 429


async def test_a_call_that_failed_gives_its_slot_back(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", CODE)
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    fail = [True]

    async def ring(self, to_e164, twiml_url, record=True):
        if fail.pop() if fail else False:
            raise RuntimeError("twilio down")
        return "CA_fake1234"

    monkeypatch.setattr("under150.adapters.twilio.voice.TwilioVoice.ring", ring)
    body = {"to": "+13125550100", "access_code": CODE}
    async with _client() as c:
        assert (await c.post("/api/ring-me", json=body)).status_code == 502
        assert [(await c.post("/api/ring-me", json=body)).status_code for _ in range(3)] == [200] * 3


async def test_the_store_never_holds_the_code_or_the_ip(monkeypatch):
    monkeypatch.setenv("RING_ME_ACCESS_CODE", CODE)
    async with _client("10.9.8.7") as c:
        await c.post("/api/trainer", json={"access_code": "wrong-guess-77"})
        await c.post("/api/voice-token", json={"access_code": CODE})
    keys = [r[0] for r in appmod.db().execute("SELECT key FROM rate_hits")]
    assert keys and not any(s in k for k in keys for s in (CODE, "10.9.8.7", "wrong-guess-77"))
