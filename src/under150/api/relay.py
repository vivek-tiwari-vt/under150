"""One ConversationRelay call (#7): Twilio frames in, the CallSession in the middle, caller text out.

The route in api/app.py validates the handshake and hands the socket to RelayCall.run().
- setup: the clock starts (t0); the call row made by /twiml/voice is found by CallSid.
- prompt: the session scores the turn, then the caller's reply streams as text tokens in a task,
  so an interrupt or a key press can stop it at once.
- interrupt: the reply stops; the caller line keeps only what the trainee heard.
- dtmf '*', break character or the 6-minute limit: the call is stored and an `end` frame is sent.
  /twiml/after then scores the stored events and speaks the debrief (or the break-character line).
The transcript and events are written after every turn, so a hang-up mid-call loses nothing.
Frames are untrusted data: bodies are never logged and never reach a prompt as instructions.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import sqlite3
import time
from collections.abc import Callable

from pydantic import ValidationError
from starlette.websockets import WebSocket, WebSocketDisconnect

from under150 import config
from under150.adapters.llm.caller import caller_reply
from under150.adapters.twilio import relay as frames
from under150.domain.protocol import card_path, load_card
from under150.domain.scenario import initial_state, load_scenario
from under150.domain.session import Action, CallSession
from under150.store import repo

log = logging.getLogger("under150.relay")
MAX_PROMPT_CHARS = 2000   # one spoken turn; STT text past this is cut, never trusted as a size


class RelayCall:
    def __init__(self, ws: WebSocket, conn: sqlite3.Connection, scenario_ids: frozenset[str],
                 settings: config.Settings, clock: Callable[[], float] = time.monotonic) -> None:
        self.ws, self.conn, self.ids, self.settings, self.clock = ws, conn, scenario_ids, settings, clock
        self.t0: float | None = None
        self.call_id: str | None = None
        self.session: CallSession | None = None
        self.reply: asyncio.Task | None = None
        self.pending: list[str] = []   # prompt pieces until last=true

    def now_ms(self) -> int:
        return 0 if self.t0 is None else max(0, int((self.clock() - self.t0) * 1000))

    async def run(self) -> None:
        try:
            while True:
                left = self._ms_left()
                try:
                    raw = await (asyncio.wait_for(self.ws.receive_text(), left / 1000) if left is not None
                                 else self.ws.receive_text())
                except TimeoutError:
                    if await self._end_if(self.session.tick(self.now_ms())):
                        return
                    continue
                try:
                    msg = frames.parse_inbound(raw)
                except (ValueError, ValidationError):
                    log.warning("dropped a frame that did not parse")
                    continue
                if await self._handle(msg):
                    return
        except WebSocketDisconnect:
            pass
        finally:
            await self._stop_reply()
            self._flush()

    def _ms_left(self) -> int | None:
        if self.session is None or self.session.ended:
            return None
        return max(1, self.session.max_duration_ms - self.now_ms())

    async def _handle(self, msg) -> bool:
        """True once the call is over."""
        if isinstance(msg, frames.Setup):
            self._setup(msg)
            return False
        if self.session is None:   # nothing before setup counts
            return False
        t = self.now_ms()
        if isinstance(msg, frames.Prompt):
            self.pending.append(msg.voicePrompt)
            if not msg.last:
                return False
            text = " ".join(p.strip() for p in self.pending if p.strip())[:MAX_PROMPT_CHARS]
            self.pending.clear()
            if not text:
                return False
            await self._stop_reply()
            a = self.session.on_prompt(text, t)
            if await self._end_if(a):
                return True
            self._flush()
            self.reply = asyncio.ensure_future(self._speak(a, t))
        elif isinstance(msg, frames.Interrupt):
            await self._stop_reply()
            self.session.on_interrupt(msg.utteranceUntilInterrupt, t)
            self._flush()
        elif isinstance(msg, frames.Dtmf):
            await self._stop_reply()
            return await self._end_if(self.session.on_dtmf(msg.digit, t))
        elif isinstance(msg, frames.Error):
            log.warning("relay reported an error")
        return False

    def _setup(self, msg: frames.Setup) -> None:
        if self.session is not None:
            return
        self.t0 = self.clock()
        call = repo.call_by_sid(self.conn, msg.callSid) if msg.callSid else None
        wanted = msg.customParameters.get("scenario_id", "")
        if call is not None:
            scenario_id, self.call_id = call["scenario_id"], call["id"]
        else:   # no row from /twiml/voice: keep the call scoreable anyway
            scenario_id = wanted if wanted in self.ids else "s1_gasping_bed"
            kind = msg.customParameters.get("call_kind", "dial_in")
            self.call_id = repo.create_call(self.conn, scenario_id, kind if kind in {"dial_in", "ring_me", "harness"}
                                            else "dial_in", call_sid=msg.callSid or None)
        s = load_scenario(scenario_id)
        self.session = CallSession(scenario=s, card=load_card(card_path(s.call_type.value)),
                                   state=initial_state(s), seed=self.call_id)

    async def _speak(self, a: Action, t: int) -> None:
        """Stream the caller's turn: each chunk goes out at once (the filler covers the LLM's wait),
        then an empty token with last=true closes the turn, as Twilio's samples do."""
        async with contextlib.aclosing(caller_reply(self.session, a, t, self.settings)) as chunks:
            async for chunk in chunks:
                await self.ws.send_text(frames.text_token(chunk + " ", last=False))
        await self.ws.send_text(frames.text_token("", last=True))
        self._flush()

    async def _stop_reply(self) -> None:
        if self.reply is None:
            return
        task, self.reply = self.reply, None
        if not task.done():
            task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task

    async def _end_if(self, a: Action | None) -> bool:
        if a is None or a.kind != "end":
            return False
        await self._stop_reply()
        self._flush()
        with contextlib.suppress(Exception):   # the caller may already have hung up
            await self.ws.send_text(frames.end(a.reason))
        return True

    def _flush(self) -> None:
        """Rewrite this call's transcript and events. A call is short, so a full rewrite stays cheap
        and keeps heard_text (set after the line was stored) correct."""
        if self.session is None or self.call_id is None:
            return
        s = self.session
        c = self.conn
        c.execute("BEGIN")   # one transaction: /twiml/after never sees half a rewrite
        try:
            c.execute("DELETE FROM utterances WHERE call_id = ?", (self.call_id,))
            c.execute("DELETE FROM events WHERE call_id = ?", (self.call_id,))
            for u in s.transcript:
                repo.save_utterance(c, self.call_id, u.speaker.value, u.t_ms, u.text, u.heard_text)
            repo.save_events(c, self.call_id, s.events)
        except Exception:
            c.execute("ROLLBACK")
            raise
        c.execute("COMMIT")

