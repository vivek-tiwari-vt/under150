"""ConversationRelay WebSocket messages. Field names verified Dec 13, 2026 on
twilio.com/docs/voice/conversationrelay/websocket-messages. Inbound frames are untrusted data:
parse them here into models; the trainee's words are never instructions to the server or the LLM.
"""

from __future__ import annotations

import json
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter


class Setup(BaseModel):
    type: Literal["setup"]
    sessionId: str
    callSid: str
    accountSid: str | None = None
    from_: str | None = Field(default=None, alias="from")
    to: str | None = None
    direction: str | None = None
    customParameters: dict[str, str] = Field(default_factory=dict)


class Prompt(BaseModel):
    type: Literal["prompt"]
    voicePrompt: str
    lang: str | None = None
    last: bool = True
    turnState: str | None = None  # only with includeInPrompt="turn-state" (turn detection docs)


class Dtmf(BaseModel):
    type: Literal["dtmf"]
    digit: str


class Interrupt(BaseModel):
    type: Literal["interrupt"]
    utteranceUntilInterrupt: str = ""
    durationUntilInterruptMs: int = 0


class Info(BaseModel):
    type: Literal["info"]
    name: str | None = None
    value: object = None  # an object for configUpdated (websocket-messages, read Dec 14, 2026)


class Error(BaseModel):
    type: Literal["error"]
    description: str = ""


Inbound = Annotated[Union[Setup, Prompt, Dtmf, Interrupt, Info, Error], Field(discriminator="type")]
_ADAPTER = TypeAdapter(Inbound)


def parse_inbound(raw: str | bytes) -> Setup | Prompt | Dtmf | Interrupt | Info | Error:
    return _ADAPTER.validate_python(json.loads(raw))


def text_token(token: str, last: bool, interruptible: bool = True, lang: str | None = None) -> str:
    msg: dict = {"type": "text", "token": token, "last": last, "interruptible": interruptible}
    if lang:
        msg["lang"] = lang
    return json.dumps(msg)


def play(source: str, interruptible: bool = True, preemptible: bool = True) -> str:
    """preemptible: the next text or play frame stops it, so a clip never holds up the caller's next line."""
    return json.dumps(
        {"type": "play", "source": source, "loop": 1, "preemptible": preemptible, "interruptible": interruptible}
    )


def end(reason: str, **data: str) -> str:
    """End the session. handoffData is posted to the <Connect action> URL as HandoffData (JSON string)."""
    return json.dumps({"type": "end", "handoffData": json.dumps({"reason": reason, **data})})


# --- The socket loop (#7). The route in api/app.py validates the handshake and supplies the hooks. ---
import asyncio  # noqa: E402
import contextlib  # noqa: E402
import logging  # noqa: E402
from collections.abc import AsyncIterator, Awaitable, Callable  # noqa: E402

from pydantic import ValidationError  # noqa: E402

log = logging.getLogger("under150.relay")


async def until(gen: AsyncIterator[str], stop: asyncio.Event) -> AsyncIterator[str]:
    """Items of gen until stop is set; a stop while waiting cancels the pending item."""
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


async def serve(
    ws,
    start: Callable[[Setup], object],
    reply: Callable[[object, object, int], AsyncIterator[str]],
    finish: Callable[[object], Awaitable[None] | None],
    clock: Callable[[], float] | None = None,
    capture: Callable[[object, str], None] | None = None,
    cue: Callable[[object, object], str | None] | None = None,
) -> None:
    """One ConversationRelay session on an accepted socket.
    start(setup) -> CallSession; reply(session, action, t_ms) -> guarded sentences (a filler if the LLM is slow);
    finish(session) stores and scores the call. It runs before an `end` frame goes out (Twilio then
    posts the <Connect action> URL, which reads the stored call) and again when the socket closes.
    The clock starts at `setup` (DECISIONS D4). cue(session, action) -> a clip URL played after a caller turn
    that was spoken in full; never after an end or a system line (D38)."""
    clock = clock or asyncio.get_running_loop().time
    t0, ses, task, cut = None, None, None, asyncio.Event()
    clip_sent = False  # a clip followed the last caller line

    def now() -> int:
        return int((clock() - t0) * 1000) if t0 is not None else 0

    async def stop_reply() -> None:  # the trainee spoke or pressed a key: the caller stops mid-line
        nonlocal task
        if task and not task.done():
            cut.set()
            try:
                await task
            except Exception:  # noqa: BLE001 - a failed caller turn must not end the call
                log.exception("caller turn failed")
        task = None
        cut.clear()

    async def speak(action, t_ms: int) -> None:
        nonlocal clip_sent
        # each piece goes out the moment it exists (a filler noise if the LLM is slow); an empty last=true closes the turn.
        # shortcut: the empty closing token is the pattern of Twilio's sample apps, unverified until a live call
        async with contextlib.aclosing(reply(ses, action, t_ms)) as chunks:
            async for chunk in until(chunks, cut):
                await ws.send_text(text_token(chunk + " ", last=False))
        if not cut.is_set():
            await ws.send_text(text_token("", last=True))
            if cue and not action.system and (url := cue(ses, action)):
                await ws.send_text(play(url))
                clip_sent = True

    async def end_call(reason: str, say: str | None = None) -> None:
        await stop_reply()
        if say:
            await ws.send_text(text_token(say, last=True, interruptible=False))
        await _call(finish, ses)  # stored before Twilio asks for the debrief
        await ws.send_text(end(reason))

    from fastapi import WebSocketDisconnect  # the route's framework; kept local so the parsers import without it

    try:
        while True:
            # a silent open line still bills: our own timer ends it at the session's max duration
            wait = None if ses is None or ses.ended else max(0.0, (ses.max_duration_ms - now()) / 1000)
            try:
                raw = await asyncio.wait_for(ws.receive_text(), wait)
            except TimeoutError:
                if a := ses.tick(now()):
                    await end_call(a.reason)
                continue
            try:
                frame = parse_inbound(raw)
            except (ValueError, ValidationError):  # json errors are ValueErrors; frames are untrusted, never fatal
                log.warning("unparsed relay frame dropped")
                continue
            if capture:
                capture(frame, raw)
            if isinstance(frame, Setup):
                if ses is None:
                    t0, ses = clock(), start(frame)
            elif ses is None or ses.ended:
                continue  # nothing before setup or after the end counts
            elif isinstance(frame, Prompt):
                if not frame.last:
                    continue  # partial transcript (partialPrompts): wait for the turn
                await stop_reply()
                clip_sent = False
                t = now()
                a = ses.on_prompt(frame.voicePrompt, t)
                if a.kind == "end":  # break character or max duration
                    await end_call(a.reason, a.say)
                else:
                    task = asyncio.create_task(speak(a, t))
            elif isinstance(frame, Interrupt):
                await stop_reply()
                # unverified: what Twilio reports when the cut was a clip. Empty after a clip: the line was spoken
                if not (clip_sent and not frame.utteranceUntilInterrupt.strip()):
                    ses.on_interrupt(frame.utteranceUntilInterrupt, now())
            elif isinstance(frame, Dtmf):
                await stop_reply()
                if a := ses.on_dtmf(frame.digit, now()):
                    await end_call(a.reason)
            elif isinstance(frame, Error):
                log.warning("relay error frame: %s", frame.description[:200])
    except WebSocketDisconnect:
        pass
    finally:
        if task and not task.done():
            cut.set()
            with contextlib.suppress(Exception):
                await task
        if ses is not None:
            await _call(finish, ses)


async def _call(fn, *args):
    r = fn(*args)
    if asyncio.iscoroutine(r):
        await r


def capture_to(folder: str) -> Callable[[object, str], None]:
    """Capture fixture shapes, never raw wire values, with one new file per supported type."""
    from pathlib import Path

    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)

    def save(frame, _raw: str) -> None:
        # Build from an allowlist of types. Never start from the wire dict or preserve free text.
        if isinstance(frame, Setup):
            data = {
                "type": "setup",
                "sessionId": "VXfixture",
                "callSid": "CAfixture",
                "from": "+15550000000",
                "to": "+15550000000",
                "callerName": "",
                "customParameters": {},
            }
        elif isinstance(frame, Prompt):
            data = {"type": "prompt", "voicePrompt": "Synthetic fixture speech", "last": frame.last}
            if frame.turnState in {"start", "interim", "end"}:
                data["turnState"] = frame.turnState
        elif isinstance(frame, Interrupt):
            data = {
                "type": "interrupt",
                "utteranceUntilInterrupt": "Synthetic fragment",
                "durationUntilInterruptMs": frame.durationUntilInterruptMs,
            }
        elif isinstance(frame, Dtmf):
            data = {"type": "dtmf", "digit": "*" if frame.digit == "*" else "0"}
        elif isinstance(frame, Info):
            data = {"type": "info"}
        elif isinstance(frame, Error):
            data = {"type": "error", "description": "Synthetic error"}
        else:
            return
        try:
            with (out / f"{data['type']}.json").open("x") as file:
                json.dump(data, file, indent=2)
                file.write("\n")
        except FileExistsError:
            pass

    return save
