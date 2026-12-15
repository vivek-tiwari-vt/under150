"""Bench: a caller turn with a new LLM client each turn (before) vs one shared client (now, caller._client).

A local fake OpenAI-compatible endpoint over TLS (self-signed cert from openssl, loopback only), so it spends
nothing and reaches no provider. Loopback has no network round trip: this measures the handshake's own cost
only. Over the internet each new connection also pays TCP and TLS round trips, which this bench cannot show.

    uv run python scripts/bench/llm_client_reuse.py [turns]
"""

from __future__ import annotations

import asyncio
import json
import ssl
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from openai import AsyncOpenAI, DefaultAsyncHttpxClient

CHUNK = {"id": "x", "object": "chat.completion.chunk", "created": 0, "model": "m"}
SSE = (
    "".join(
        f"data: {json.dumps({**CHUNK, 'choices': [{'index': 0, 'delta': {'content': w}, 'finish_reason': None}]})}\n\n"
        for w in ("Please ", "hurry.")
    )
    + "data: [DONE]\n\n"
)
MSGS = [{"role": "user", "content": "hi"}]


async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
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
    except (asyncio.IncompleteReadError, ConnectionError, ssl.SSLError):
        pass
    finally:
        writer.close()


def make_client(base: str, ca: str) -> AsyncOpenAI:
    """The app's settings (6 s timeout, no retries); only the CA differs, the same in both arms."""
    return AsyncOpenAI(
        base_url=base,
        api_key="bench",
        timeout=6.0,
        max_retries=0,
        http_client=DefaultAsyncHttpxClient(verify=ssl.create_default_context(cafile=ca)),
    )


async def turn(client: AsyncOpenAI) -> tuple[float, float]:
    t0 = time.perf_counter()
    first = None
    stream = await client.chat.completions.create(model="m", messages=MSGS, stream=True)
    async for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content and first is None:
            first = time.perf_counter() - t0
    return first * 1000, (time.perf_counter() - t0) * 1000


async def main(n: int) -> None:
    tmp = Path(tempfile.mkdtemp(prefix="u150-tls-"))
    key, cert = tmp / "key.pem", tmp / "cert.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", key, "-out", cert, "-days", "1",
         "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1"],
        check=True, capture_output=True,
    )  # fmt: skip
    ctx = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    ctx.load_cert_chain(cert, key)
    server = await asyncio.start_server(handle, "127.0.0.1", 0, ssl=ctx)
    base = f"https://127.0.0.1:{server.sockets[0].getsockname()[1]}/v1"

    before = []
    for _ in range(n):  # before: a client built and dropped every turn, as caller_tokens did
        client = make_client(base, str(cert))
        before.append(await turn(client))
        await client.close()
    shared = make_client(base, str(cert))
    await turn(shared)  # the first turn of a process still pays the handshake: warm once, then measure
    now = [await turn(shared) for _ in range(n)]
    await shared.close()
    server.close()
    await server.wait_closed()

    def row(name: str, xs: list[tuple[float, float]]) -> str:
        ttft = sorted(x[0] for x in xs)
        return (f"{name:<22} first token median {statistics.median(ttft):6.2f} ms  "
                f"p95 {ttft[int(len(ttft) * 0.95) - 1]:6.2f} ms  turn median {statistics.median(x[1] for x in xs):6.2f} ms")  # fmt: skip

    print(f"{n} turns each, loopback TLS fake endpoint, Python {sys.version.split()[0]}")
    print(row("new client per turn", before))
    print(row("one shared client", now))


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 50))
