"""US12: a browser call with the Voice JavaScript SDK (D12). Offline: the token, the gate and the TwiML.
NEEDS A LIVE CHECK: a real Device.connect() through a TwiML App (docs/FIRST_CALL.md)."""

import base64
import hashlib
import hmac
import json
from pathlib import Path

import httpx

from under150.adapters.twilio.access_token import voice_token
from under150.adapters.twilio.signature import compute_signature
from under150.api.app import app

WEB = Path(__file__).resolve().parents[1] / "web"


def _part(seg: str) -> dict:
    return json.loads(base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4)))


def test_token_is_a_signed_twilio_jwt():
    tok = voice_token("AC1", "SK1", "secret", "AP1", "browser-ab12", ttl=600, now=1_000)
    head, body, sig = tok.split(".")
    assert _part(head) == {"alg": "HS256", "typ": "JWT", "cty": "twilio-fpa;v=1"}
    claims = _part(body)
    assert claims["iss"] == "SK1" and claims["sub"] == "AC1" and claims["jti"] == "SK1-1000"
    assert claims["exp"] - claims["iat"] == 600
    assert claims["grants"] == {"identity": "browser-ab12", "voice": {"outgoing": {"application_sid": "AP1"}}}
    want = hmac.new(b"secret", f"{head}.{body}".encode(), hashlib.sha256).digest()
    assert base64.urlsafe_b64decode(sig + "=" * (-len(sig) % 4)) == want


def _env(mp):
    for k, v in {
        "RING_ME_ACCESS_CODE": "judge-2027",
        "TWILIO_ACCOUNT_SID": "AC1",
        "TWILIO_API_KEY_SID": "SK1",
        "TWILIO_API_KEY_SECRET": "sk-secret-value",
        "TWILIO_TWIML_APP_SID": "AP1",
    }.items():
        mp.setenv(k, v)


async def _token(payload):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        return await c.post("/api/voice-token", json=payload)


async def test_token_endpoint_keeps_the_secret_server_side(monkeypatch):
    _env(monkeypatch)
    r = await _token({"access_code": "judge-2027"})
    assert r.status_code == 200
    assert "sk-secret-value" not in r.text
    claims = _part(r.json()["token"].split(".")[1])
    assert claims["exp"] - claims["iat"] <= 600  # short TTL: one call plus the debrief
    assert claims["grants"]["voice"]["outgoing"]["application_sid"] == "AP1"
    assert claims["grants"]["identity"].startswith("browser-")


async def test_token_needs_the_code_and_shares_the_ring_me_limit(monkeypatch):
    _env(monkeypatch)
    assert (await _token({"access_code": "nope"})).status_code == 403
    assert [(await _token({"access_code": "judge-2027"})).status_code for _ in range(4)] == [200, 200, 200, 429]


async def test_token_endpoint_unconfigured(monkeypatch):
    _env(monkeypatch)
    monkeypatch.setenv("TWILIO_TWIML_APP_SID", "")
    assert (await _token({"access_code": "judge-2027"})).status_code == 503


async def test_judges_can_call_but_cannot_open_trainer_reports(monkeypatch):
    _env(monkeypatch)
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "owner")
    monkeypatch.setenv("JUDGE_ACCESS_CODE", "guest")
    monkeypatch.setenv("RING_ME_ALLOWLIST", "+13125550100")
    calls = []

    async def ring(self, to_e164, twiml_url):
        calls.append(to_e164)
        return "CA_fake1234"

    monkeypatch.setattr("under150.adapters.twilio.voice.TwilioVoice.ring", ring)
    judge = {"access_code": "guest"}
    owner = {"access_code": "owner"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        assert (await c.post("/api/trainer", json=judge)).status_code == 403
        assert (await c.post("/api/trainer", json=owner)).status_code == 200
        assert (await c.post("/api/ring-me", json={**judge, "to": "+13125550101"})).status_code == 400
        assert (await c.post("/api/ring-me", json={**judge, "to": "+13125550100"})).status_code == 200
        assert calls == ["+13125550100"]
        assert [(await _token(judge)).status_code for _ in range(3)] == [200, 200, 429]
        assert (await _token(owner)).status_code == 200
        monkeypatch.setenv("JUDGE_ACCESS_CODE", "owner")
        assert (await c.post("/api/trainer", json=owner)).status_code == 403
        monkeypatch.delenv("JUDGE_ACCESS_CODE")
        assert (await _token(judge)).status_code == 403
        assert (await _token({"access_code": ""})).status_code == 403


async def test_browser_call_gets_the_same_twiml_as_a_phone_call(monkeypatch, tmp_path):
    """The TwiML App's Voice URL is /twiml/voice?kind=browser: same disclaimer, same relay, same report row."""
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    monkeypatch.setenv("SERVER_SALT", "salt")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "t.db"))
    url = "https://line.example/twiml/voice?kind=browser"
    form = {"CallSid": "CAbrowser1", "From": "client:browser-ab12", "To": ""}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post(
            "/twiml/voice?kind=browser", data=form, headers={"X-Twilio-Signature": compute_signature("tok", url, form)}
        )
        assert r.status_code == 200
        assert "<ConversationRelay" in r.text and 'url="wss://line.example/ws/relay"' in r.text
        assert '<Parameter name="call_kind" value="browser"/>' in r.text
        assert "Training line" in r.text  # the disclaimer is said before the relay connects
        from under150.api.app import db

        row = __import__("under150.store.repo", fromlist=["x"]).call_by_sid(db(), "CAbrowser1")
        assert row["kind"] == "browser"
        found = await c.get("/api/calls/by-sid/CAbrowser1")
        assert found.status_code == 200 and found.json()["call_id"] == row["id"]
        assert (await c.get("/api/calls/by-sid/CAnope")).status_code == 404


def test_practice_page_has_the_button_and_no_secrets():
    html = (WEB / "practice.html").read_text()
    js = (WEB / "call.js").read_text()
    assert 'id="browser-call"' in html and "call.js" in html
    assert "/api/voice-token" in js and "Twilio.Device" in js
    assert "API_KEY" not in js and "SECRET" not in js.upper()


async def test_browser_call_stores_no_trainee(monkeypatch, tmp_path):
    """The identity is random per token, so hashing it would add a new trainee every call (memory never applies)."""
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    monkeypatch.setenv("SERVER_SALT", "salt")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "t2.db"))
    url = "https://line.example/twiml/voice?kind=browser"
    form = {"CallSid": "CAbrowser2", "From": "client:browser-cd34"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        await c.post(
            "/twiml/voice?kind=browser", data=form, headers={"X-Twilio-Signature": compute_signature("tok", url, form)}
        )
    from under150.api.app import db
    from under150.store import repo

    assert repo.call_by_sid(db(), "CAbrowser2")["trainee_id"] is None


async def test_break_character_browser_call_offers_no_report_and_a_token_places_one_call(monkeypatch, tmp_path):
    """D19: a break-character end has no report, on the browser too. One token (one identity) is one call,
    so the Ring me limit on tokens is a limit on calls."""
    from under150.api import app as appmod
    from under150.store import repo

    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "t3.db"))
    url = "https://line.example/twiml/voice?kind=browser"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:

        async def place(sid):
            form = {"CallSid": sid, "From": "client:browser-ef56"}
            return await c.post(
                "/twiml/voice?kind=browser",
                data=form,
                headers={"X-Twilio-Signature": compute_signature("tok", url, form)},
            )

        assert "<ConversationRelay" in (await place("CAb1")).text
        again = await place("CAb2")
        assert "<ConversationRelay" not in again.text and "<Hangup/>" in again.text
        conn = appmod.db()
        row = repo.call_by_sid(conn, "CAb1")
        conn.execute("UPDATE calls SET end_reason = 'break_character' WHERE id = ?", (row["id"],))
        r = await c.get("/api/calls/by-sid/CAb1")
        assert r.status_code == 200 and r.json() == {"call_id": None, "end_reason": "break_character"}
