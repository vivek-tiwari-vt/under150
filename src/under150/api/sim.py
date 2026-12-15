"""Browser practice call sessions (#17). In memory only: an idle TTL, a cap on live sessions and a
per-session turn limit. The routes in api/app.py drive the CallSession and store the call when it ends.
shortcut: one process holds the sessions; a second worker or a restart loses live calls. Move to
the store if the app ever runs more than one worker."""
from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field

from under150.adapters.twilio.relay import until as relay_until
from under150.domain.session import CallSession

TTL_S = 15 * 60          # an idle practice call is dropped after this; a whole call is at most 6 minutes
MAX_SESSIONS = 200       # session ids come from the client, so cap the total as well as each session
TURNS_PER_MIN = 20       # docs/API_CONTRACT.md


@dataclass
class SimCall:
    session: CallSession
    call_id: str                                   # the report id once the call is stored
    card_id: str | None = None                     # an uploaded card to score against (D5), else the default
    drill: dict | None = None                      # Drill the miss: {parent_id, moment}; the clock runs from the cue
    t_offset: int = 0                              # added to the browser clock (a drill starts at the cue time)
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


until = relay_until   # one implementation, shared with the phone socket


def add(session_id: str, call: SimCall, now: float) -> bool:
    """Drop idle sessions, then add this one unless the cap is reached."""
    for sid in [k for k, c in SESSIONS.items() if now - c.last_seen > TTL_S]:
        del SESSIONS[sid]
    if len(SESSIONS) >= MAX_SESSIONS:
        return False
    SESSIONS[session_id] = call
    return True
