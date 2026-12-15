"""Spike: how should the server answer a ConversationRelay `prompt` so the caller sounds live?

A frightened caller who pauses 2 seconds before every line sounds fake. We cannot measure Twilio's
speech-to-text or text-to-speech here (no account in this sandbox), so this spike measures only
what our server controls: time from receiving a `prompt` frame to sending the first `text` frame,
over a real in-process WebSocket (FastAPI + Starlette TestClient).

The LLM is SIMULATED with fixed assumptions (not a measurement of any provider):
  time to first token = 450 ms, then 24 tokens at 20 ms each (about 930 ms for a full line).

Designs:
  batch          wait for the whole caller line, send one text frame (last=true)
  stream         send every token as it arrives (last=false ... last=true)
  filler+stream  send a pre-written in-character filler at once ("Okay, okay,"), then stream

Every design also runs the REAL rules detector (spike_detector.detect_hybrid) on the prompt,
so the measured overhead includes event detection.

Produced docs/DECISIONS.md D3.   uv run python scripts/bench/spike_turn_latency.py
"""

from __future__ import annotations

import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

import warnings

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    from starlette.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from spike_detector import detect_hybrid  # noqa: E402

TTFT_S = 0.45
TOKEN_S = 0.02
TOKENS = [
    "He's",
    " not",
    " waking",
    " up,",
    " he's",
    " making",
    " this",
    " sound,",
    " like",
    " snoring,",
    " please",
    " hurry,",
    " please,",
    " I",
    " don't",
    " know",
    " what",
    " to",
    " do,",
    " he",
    " just",
    " fell",
    " over,",
    " please!",
]
FILLERS = ["Okay, okay,", "I, I don't,", "What? What?"]
N = 30

app = FastAPI()


async def fake_llm():
    await asyncio.sleep(TTFT_S)
    for i, tok in enumerate(TOKENS):
        if i:
            await asyncio.sleep(TOKEN_S)
        yield tok


@app.websocket("/ws/{design}")
async def relay(ws: WebSocket, design: str) -> None:
    await ws.accept()
    n = 0
    while True:
        try:
            msg = json.loads(await ws.receive_text())
        except WebSocketDisconnect:
            return
        if msg["type"] != "prompt":
            continue
        detect_hybrid(msg["voicePrompt"])  # real rules work on the hot path
        if design == "batch":
            line = "".join([t async for t in fake_llm()])
            await ws.send_text(json.dumps({"type": "text", "token": line, "last": True}))
        else:
            if design == "filler+stream":
                await ws.send_text(
                    json.dumps({"type": "text", "token": FILLERS[n % len(FILLERS)] + " ", "last": False})
                )
            async for tok in fake_llm():
                await ws.send_text(json.dumps({"type": "text", "token": tok, "last": False}))
            await ws.send_text(json.dumps({"type": "text", "token": "", "last": True}))
        n += 1


def run(design: str) -> dict:
    first, full = [], []
    with TestClient(app) as client, client.websocket_connect(f"/ws/{design}") as ws:
        for i in range(N):
            t0 = time.perf_counter()
            ws.send_text(json.dumps({"type": "prompt", "voicePrompt": "Is he breathing normally?", "last": True}))
            got_first = None
            while True:
                m = json.loads(ws.receive_text())
                if got_first is None:
                    got_first = time.perf_counter()
                if m["last"]:
                    break
            if i:  # drop the warm-up turn
                first.append((got_first - t0) * 1000)
                full.append((time.perf_counter() - t0) * 1000)
    q = lambda xs, p: sorted(xs)[max(0, int(len(xs) * p) - 1)]  # noqa: E731
    return {
        "design": design,
        "n": len(first),
        "first_frame_p50_ms": round(statistics.median(first), 1),
        "first_frame_p95_ms": round(q(first, 0.95), 1),
        "line_done_p50_ms": round(statistics.median(full), 1),
    }


if __name__ == "__main__":
    print(f"simulated LLM: ttft {TTFT_S * 1000:.0f} ms, {len(TOKENS)} tokens x {TOKEN_S * 1000:.0f} ms")
    print(f"{'design':14} {'n':>3} {'first_p50_ms':>12} {'first_p95_ms':>12} {'done_p50_ms':>11}")
    for d in ("batch", "stream", "filler+stream"):
        r = run(d)
        print(
            f"{r['design']:14} {r['n']:>3} {r['first_frame_p50_ms']:>12} {r['first_frame_p95_ms']:>12} {r['line_done_p50_ms']:>11}"
        )
