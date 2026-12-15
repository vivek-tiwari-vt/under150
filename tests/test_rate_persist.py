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
        assert [(await c.post("/api/trainer", json={"access_code": "x"})).status_code for _ in range(3)] == [403] * 3
    _restart()
    async with _client() as c:
        assert (await c.post("/api/trainer", json={"access_code": CODE})).status_code == 429
