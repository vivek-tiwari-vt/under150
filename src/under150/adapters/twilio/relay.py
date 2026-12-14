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
    turnState: str | None = None   # only with includeInPrompt="turn-state" (turn detection docs)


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
    value: str | None = None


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


def play(source: str, interruptible: bool = True) -> str:
    return json.dumps({"type": "play", "source": source, "loop": 1, "interruptible": interruptible})


def end(reason: str, **data: str) -> str:
    """End the session. handoffData is posted to the <Connect action> URL as HandoffData (JSON string)."""
    return json.dumps({"type": "end", "handoffData": json.dumps({"reason": reason, **data})})
