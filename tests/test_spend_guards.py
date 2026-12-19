"""D44: the open doors that spend money (dial-in minutes, LLM replies) are capped, and the usage report
turns a Twilio usage response into a pass or fail against a daily limit."""

import httpx

from under150.adapters.llm import caller
from under150.adapters.twilio.signature import compute_signature
from under150.api import app as appmod


async def test_simulator_llm_use_has_one_ceiling_for_everyone(monkeypatch):
    """Past the cap a turn still answers, from the scripted lines, and the LLM is not called."""
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setenv("CALLER_MODEL_ID", "m")
    monkeypatch.setenv("SERVER_SALT", "pepper")
    monkeypatch.setenv("SIM_LLM_TURNS_PER_10_MIN", "2")
    calls = []

    async def fake_tokens(settings, msgs):
        calls.append(1)
        yield "I don't know, please hurry."

    monkeypatch.setattr(caller, "caller_tokens", fake_tokens)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://test") as c:
        for i in range(4):
            r = await c.post(
                "/api/sim/turn",
                json={
                    "session_id": f"cap{i}",  # a new visitor each time: the cap is shared
                    "scenario_id": "s1_gasping_bed",
                    "text": "911, what is the address of your emergency?",
                    "t_ms": 2000,
                },
            )
            assert r.status_code == 200 and r.json()["caller"]
            assert len(calls) == min(i, 2)  # the withheld street uses no model turn
            r = await c.post(
                "/api/sim/turn",
                json={"session_id": f"cap{i}", "text": "What happened?", "t_ms": 4000},
            )
            assert r.status_code == 200 and r.json()["caller"]
    assert len(calls) == 2


async def _dial(frm: str, sid: str) -> str:
    params = {"CallSid": sid, "From": frm, "To": "+13125550199"}
    url = "https://line.example/twiml/voice"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="https://line.example") as c:
        r = await c.post(
            "/twiml/voice", data=params, headers={"X-Twilio-Signature": compute_signature("tok", url, params)}
        )
    assert r.status_code == 200
    return r.text


async def test_one_caller_cannot_redial_without_limit(monkeypatch):
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    monkeypatch.setenv("PUBLIC_WS_URL", "wss://line.example/ws/relay")
    monkeypatch.setenv("SERVER_SALT", "pepper")
    for i in range(appmod.DIAL_IN_PER_CALLER):
        assert "ConversationRelay" in await _dial("+13125550100", f"CA{i:04d}")
    refused = await _dial("+13125550100", "CA9999")
    assert "ConversationRelay" not in refused and "<Reject" in refused  # not answered, so not billed
    assert "ConversationRelay" in await _dial("+13125550101", "CA7777")  # another caller still gets through


def test_usage_report_reads_total_and_judges_the_limit():
    from scripts.usage_report import over_limit, total_price

    body = {"usage_records": [{"category": "totalprice", "price": "4.2075", "price_unit": "usd"}]}
    assert total_price(body) == (4.2075, "usd")
    assert total_price({"usage_records": []}) == (0.0, "usd")
    assert over_limit(4.2075, 4.0) and not over_limit(4.2075, 5.0) and not over_limit(99.0, None)
