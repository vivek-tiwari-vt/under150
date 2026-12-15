"""Known limit 5: caller turns share one LLM client, so a turn reuses an open connection (no new TLS handshake)."""

import asyncio
import json

from under150.adapters.llm import caller
from under150.config import Settings

SSE = (
    "".join(
        f"data: {json.dumps({'id': 'x', 'object': 'chat.completion.chunk', 'created': 0, 'model': 'm', 'choices': [{'index': 0, 'delta': {'content': w}, 'finish_reason': None}]})}\n\n"
        for w in ("Please ", "hurry.")
    )
    + "data: [DONE]\n\n"
)


async def fake_llm(state: dict):
    """A minimal OpenAI-compatible chat endpoint over plain HTTP/1.1 keep-alive that counts TCP connections."""

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        state["connections"] += 1
        try:
            while head := await reader.readuntil(b"\r\n\r\n"):
                n = next(int(h.split(b":")[1]) for h in head.split(b"\r\n") if h.lower().startswith(b"content-length"))
                await reader.readexactly(n)
                body = SSE.encode()
                writer.write(
                    b"HTTP/1.1 200 OK\r\ncontent-type: text/event-stream\r\n"
                    + f"content-length: {len(body)}\r\n\r\n".encode()
                    + body
                )
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    return server, server.sockets[0].getsockname()[1]


def _settings(port: int) -> Settings:
    blank = {f: "" for f in Settings.__dataclass_fields__}
    return Settings(
        **{
            **blank,
            "llm_base_url": f"http://127.0.0.1:{port}/v1",
            "llm_api_key": "test-key",
            "caller_model_id": "test-model",
            "ring_me_allowlist": frozenset(),
            "sms_enabled": False,
        }
    )


async def test_three_turns_use_one_connection_and_shutdown_closes_it():
    state = {"connections": 0}
    server, port = await fake_llm(state)
    s = _settings(port)
    try:
        for _ in range(3):
            words = [w async for w in caller.caller_tokens(s, [{"role": "user", "content": "hi"}])]
            assert words == ["Please ", "hurry."]
        assert state["connections"] == 1
        await caller.aclose_clients()
        words = [w async for w in caller.caller_tokens(s, [{"role": "user", "content": "hi"}])]
        assert words == ["Please ", "hurry."] and state["connections"] == 2  # a fresh client after shutdown
    finally:
        await caller.aclose_clients()
        server.close()
        await server.wait_closed()


async def test_the_shared_client_keeps_the_turn_timeout_and_no_retries():
    state = {"connections": 0}
    server, port = await fake_llm(state)
    try:
        c = caller._client(_settings(port))
        assert c.timeout == caller.TURN_TIMEOUT_S and c.max_retries == 0
    finally:
        await caller.aclose_clients()
        server.close()
        await server.wait_closed()
