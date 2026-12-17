"""The caller request sends only parameters every OpenAI-compatible provider accepts.

First real call (Dec 17, 2026): Anthropic answered 400 "`temperature` is deprecated for this model" on
every turn, so the caller fell back to scripted lines for the whole call.
"""

import asyncio
from types import SimpleNamespace

from under150.adapters.llm import caller


class _Stream:
    def __aiter__(self):
        return self

    async def __anext__(self):
        raise StopAsyncIteration


def test_caller_request_omits_temperature(monkeypatch):
    sent: dict = {}

    async def create(**kw):
        sent.update(kw)
        return _Stream()

    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(caller, "_client", lambda settings: fake)
    settings = SimpleNamespace(caller_model_id="m")

    async def run():
        return [t async for t in caller.caller_tokens(settings, [{"role": "user", "content": "hi"}])]

    assert asyncio.run(run()) == []
    assert "temperature" not in sent and "top_p" not in sent
    assert sent["stream"] is True and sent["model"] == "m"
