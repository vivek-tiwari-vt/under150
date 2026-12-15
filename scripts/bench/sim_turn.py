"""Median /api/sim/turn latency with the scripted caller (no LLM key), in process over ASGI.

    uv run python scripts/bench/sim_turn.py [calls]

Each call plays the s1 lines a good trainee says; turns are timed from request to the last byte.
"""

from __future__ import annotations

import asyncio
import os
import statistics
import sys
import tempfile
import time

os.environ.update(LLM_API_KEY="", DATABASE_PATH=os.path.join(tempfile.mkdtemp(), "bench.db"))
os.chdir(tempfile.mkdtemp())  # guard.log goes to a throwaway tmp/

import httpx  # noqa: E402

from under150.api.app import app  # noqa: E402

LINES = [
    "911, what is the address of your emergency?",
    "What is the address?",
    "What apartment?",
    "Is he awake?",
    "Is he breathing normally?",
    "This is cardiac arrest. We start CPR now.",
    "Get him off the bed onto the floor.",
    "Put the heel of your hand in the center of his chest.",
    "Push hard and fast.",
    "Keep going, don't stop.",
]


async def main(calls: int) -> None:
    ms: list[float] = []
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://bench") as c:
        for _ in range(calls):
            sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).json()["session_id"]
            for i, line in enumerate(LINES):
                t = time.perf_counter()
                r = await c.post("/api/sim/turn", json={"session_id": sid, "text": line, "t_ms": 5000 * (i + 1)})
                ms.append((time.perf_counter() - t) * 1000)
                assert r.status_code == 200, r.text
            await c.post("/api/sim/end", json={"session_id": sid, "t_ms": 60_000})
    ms.sort()
    print(
        f"turns={len(ms)} median_ms={statistics.median(ms):.2f} p95_ms={ms[int(len(ms) * 0.95) - 1]:.2f} "
        f"max_ms={ms[-1]:.2f}"
    )


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 20))
