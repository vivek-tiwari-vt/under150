"""D44: the open doors that spend money (dial-in minutes, LLM replies) are capped, and the usage report
turns a Twilio usage response into a pass or fail against a daily limit."""

import httpx

from under150.adapters.llm import caller
from under150.adapters.twilio.signature import compute_signature
from under150.api import app as appmod


def test_llm_budget_caps_replies_per_hour_then_recovers():
    caller._llm_turns.clear()
    assert all(caller.llm_budget_ok(3, t) for t in (0.0, 1.0, 2.0))
    assert not caller.llm_budget_ok(3, 3.0)  # the fourth in the hour: scripted line
    assert caller.llm_budget_ok(3, 3601.0)  # the first has aged out
    caller._llm_turns.clear()
    assert all(caller.llm_budget_ok(0, float(t)) for t in range(50))  # 0: no cap
    caller._llm_turns.clear()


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
    assert "ConversationRelay" not in refused and "busy" in refused
    assert "ConversationRelay" in await _dial("+13125550101", "CA7777")  # another caller still gets through


def test_usage_report_reads_total_and_judges_the_limit():
    from scripts.usage_report import over_limit, total_price

    body = {"usage_records": [{"category": "totalprice", "price": "4.2075", "price_unit": "usd"}]}
    assert total_price(body) == (4.2075, "usd")
    assert total_price({"usage_records": []}) == (0.0, "usd")
    assert over_limit(4.2075, 4.0) and not over_limit(4.2075, 5.0) and not over_limit(99.0, None)
