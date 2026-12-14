"""Transport for synthetic practice calls; the domain remains the scoring authority."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import sqlite3
import time
from collections.abc import Callable

from fastapi import WebSocket, WebSocketDisconnect

from under150.adapters.llm.caller import caller_reply
from under150.adapters.twilio import relay, signature
from under150.config import Settings
from under150.domain.clock import compute_intervals
from under150.domain.protocol import card_path, load_card
from under150.domain.scenario import initial_state, load_scenario
from under150.domain.session import Action, CallSession
from under150.store import repo

log = logging.getLogger(__name__)
SETUP_TIMEOUT_S = 10
MAX_FRAME_CHARS = 32_768
MAX_PROMPT_CHARS = 4_000
_active_calls: set[str] = set()  # app currently runs one worker


class BadFrame(ValueError):
    pass


async def _receive(ws: WebSocket, timeout: float):
    message = await asyncio.wait_for(ws.receive(), timeout)
    if message["type"] == "websocket.disconnect":
        raise WebSocketDisconnect(message["code"])
    raw = message.get("text")
    if raw is None:
        raise BadFrame("expected a text frame")
    if len(raw) > MAX_FRAME_CHARS:
        raise BadFrame("oversized frame")
    try:
        return relay.parse_inbound(raw)
    except ValueError as exc:
        raise BadFrame("invalid frame") from exc


async def _speak(ws: WebSocket, session: CallSession, action: Action, stamp: int,
                 settings: Settings) -> None:
    async with contextlib.aclosing(caller_reply(session, action, stamp, settings)) as reply:
        async for chunk in reply:
            await ws.send_text(relay.text_token(chunk + " ", last=False))
    # last closes the talk cycle; earlier chunks can be played without waiting for model completion.
    await ws.send_text(relay.text_token("", last=True))


def _persist(conn: sqlite3.Connection, call_id: str, session: CallSession, reason: str) -> None:
    """Commit before returning control to TwiML; never retain a real-emergency transcript."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        if reason != "break_character":
            for u in session.transcript:
                repo.save_utterance(conn, call_id, u.speaker.value, u.t_ms, u.text, u.heard_text)
            repo.save_events(conn, call_id, session.events)
        intervals = compute_intervals(
            session.events if reason != "break_character" else [], session.scenario.compressions_require
        )
        repo.finish_call(conn, call_id, intervals, reason)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


async def run(ws: WebSocket, settings: Settings, signed_url: str,
              open_db: Callable[[], sqlite3.Connection]) -> None:
    if not signed_url.startswith("wss://") or not signature.validate(
        settings.twilio_auth_token, signed_url, None, ws.headers.get("X-Twilio-Signature")
    ):
        await ws.close(code=1008)
        return
    await ws.accept()
    session: CallSession | None = None
    call_id: str | None = None
    reply_task: asyncio.Task[None] | None = None
    reason = "hangup"
    close_code = 1000
    handoff = False
    disconnected = False

    async def stop_reply() -> None:
        nonlocal reply_task
        if reply_task is not None:
            reply_task.cancel()
            try:
                await reply_task
            except asyncio.CancelledError:
                pass
            except Exception:
                log.warning("relay reply stopped on transport error")
            finally:
                reply_task = None

    try:
        setup = await _receive(ws, SETUP_TIMEOUT_S)
        if not isinstance(setup, relay.Setup):
            raise BadFrame("expected setup")
        started = time.monotonic()
        conn = open_db()
        row = repo.call_by_sid(conn, setup.callSid)
        if row is None or row["end_reason"] or row["id"] in _active_calls:
            raise BadFrame("no available call")
        for key, expected in (("scenario_id", row["scenario_id"]), ("call_kind", row["kind"])):
            if key in setup.customParameters and setup.customParameters[key] != expected:
                raise BadFrame("call binding mismatch")
        scenario = load_scenario(row["scenario_id"])
        session = CallSession(scenario=scenario, card=load_card(card_path(scenario.call_type.value)),
                              state=initial_state(scenario), seed=row["id"])
        call_id = row["id"]
        _active_calls.add(call_id)
        last_prompt_ms = -1

        while True:
            elapsed = time.monotonic() - started
            remaining = session.max_duration_ms / 1000 - elapsed
            try:
                frame = await _receive(ws, max(remaining, .001))
            except TimeoutError:
                frame = None
            stamp = max(last_prompt_ms, int((time.monotonic() - started) * 1000))
            if frame is None or stamp >= session.max_duration_ms:
                reason, handoff = "max_duration", True
                break
            if isinstance(frame, relay.Setup):
                raise BadFrame("repeated setup")
            if isinstance(frame, relay.Error):
                reason, handoff = "failed", True
                break
            if isinstance(frame, relay.Interrupt):
                await stop_reply()
                session.on_interrupt(frame.utteranceUntilInterrupt, stamp)
                continue
            if isinstance(frame, relay.Dtmf):
                action = session.on_dtmf(frame.digit, stamp)
                if action is not None:
                    reason, handoff = action.reason, True
                    break
            if not isinstance(frame, relay.Prompt) or not frame.last or frame.turnState in {"interim", "start"}:
                continue
            text = frame.voicePrompt.strip()
            if not text:
                continue
            if len(text) > MAX_PROMPT_CHARS:
                raise BadFrame("oversized prompt")
            await stop_reply()
            stamp = last_prompt_ms = max(stamp, last_prompt_ms + 1)
            action = session.on_prompt(text, stamp)
            if action.kind == "end":
                reason, handoff = action.reason, True
                break
            reply_task = asyncio.create_task(_speak(ws, session, action, stamp, settings))
    except WebSocketDisconnect:
        disconnected = True
    except (BadFrame, TimeoutError):
        close_code, reason = 1008, "failed"
    finally:
        await stop_reply()
        if call_id is not None and session is not None:
            try:
                _persist(conn, call_id, session, reason)
            finally:
                _active_calls.discard(call_id)

    if not disconnected:
        if handoff:
            await ws.send_text(relay.end(reason))
        await ws.close(code=close_code)
