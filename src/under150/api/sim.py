"""Browser practice call sessions (#17). In memory only: an idle TTL, a cap on live sessions and a
per-session turn limit. The routes in api/app.py drive the CallSession and store the call when it ends.
shortcut: one process holds the sessions; a second worker or a restart loses live calls. Move to
the store if the app ever runs more than one worker."""
from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator
from collections import deque
from dataclasses import dataclass, field

from under150.domain.session import CallSession

TTL_S = 15 * 60          # an idle practice call is dropped after this; a whole call is at most 6 minutes
MAX_SESSIONS = 200       # session ids come from the client, so cap the total as well as each session
TURNS_PER_MIN = 20       # docs/API_CONTRACT.md


@dataclass
class SimCall:
    session: CallSession
    call_id: str                                   # the report id once the call is stored
    last_seen: float = field(default_factory=time.monotonic)
    last_t_ms: int = -1                            # the browser clock may not run backwards
    turns: deque[float] = field(default_factory=deque)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)   # one turn at a time keeps the transcript in order
    cut_in: asyncio.Event = field(default_factory=asyncio.Event)   # the trainee spoke: stop the reply in flight

    def interrupt(self) -> None:
        if self.lock.locked():
            self.cut_in.set()

    def rate_limited(self, now: float) -> bool:
        """Records the turn when allowed."""
        self.last_seen = now
        while self.turns and now - self.turns[0] >= 60:
            self.turns.popleft()
        if len(self.turns) >= TURNS_PER_MIN:
            return True
        self.turns.append(now)
        return False


SESSIONS: dict[str, SimCall] = {}


async def until(gen: AsyncIterator[str], stop: asyncio.Event) -> AsyncIterator[str]:
    """Items of gen until stop is set. A stop while waiting cancels the pending item, so a slow LLM
    reply ends at once; the reply's own cleanup stores what it had said."""
    stopper = asyncio.ensure_future(stop.wait())
    try:
        while True:
            nxt = asyncio.ensure_future(anext(gen))
            await asyncio.wait({nxt, stopper}, return_when=asyncio.FIRST_COMPLETED)
            if not nxt.done():
                nxt.cancel()
                with contextlib.suppress(asyncio.CancelledError, StopAsyncIteration):
                    await nxt
                return
            try:
                yield nxt.result()
            except StopAsyncIteration:
                return
    finally:
        stopper.cancel()


def add(session_id: str, call: SimCall, now: float) -> bool:
    """Drop idle sessions, then add this one unless the cap is reached."""
    for sid in [k for k, c in SESSIONS.items() if now - c.last_seen > TTL_S]:
        del SESSIONS[sid]
    if len(SESSIONS) >= MAX_SESSIONS:
        return False
    SESSIONS[session_id] = call
    return True
