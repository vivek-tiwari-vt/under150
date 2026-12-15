"""US9: the browser simulator runs the same engine with no Twilio credentials (judges may not call)."""

import httpx

from under150.api.app import app


async def test_sim_turn_without_twilio(monkeypatch):
    for k in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER"):
        monkeypatch.delenv(k, raising=False)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        r = await c.post(
            "/api/sim/turn",
            json={
                "session_id": "t1",
                "scenario_id": "s1_gasping_bed",
                "text": "911, what is the address of your emergency?",
                "t_ms": 2000,
            },
        )
    body = r.json()
    assert r.status_code == 200 and body["badge"] == "Simulator, not a phone call"
    assert [e["type"] for e in body["events"]] == ["asked_address"]
