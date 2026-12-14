"""Scripted caller lines: used when there is no LLM key, the LLM times out, and for the filler (D3). Pure.

Built only from facts the state machine released and fixed in-character copy, so a scripted line can
never carry an unreleased fact. Every line here passes the caller guards (tests/test_caller_prompt.py).
"""
from __future__ import annotations

COUNT = "One, two, three, four, five, six, seven, eight..."
_FILLER = {3: "Okay, okay,", 2: "Okay, okay,", 1: "Okay,", 0: "Okay,"}
_OPENER = {3: "Please, please hurry!", 2: "Okay, okay.", 1: "Okay.", 0: "Alright."}
_NOTHING_NEW = {3: "Please hurry, I'm so scared!", 2: "I'm here, I'm listening!", 1: "Okay, I'm listening.", 0: "Okay. What next?"}


def filler(panic: int) -> str:
    """Spoken at once while the real line is generated (DECISIONS D3)."""
    return _FILLER[panic]


def _sentence(text: str) -> str:
    text = text.strip()
    text = text[:1].upper() + text[1:]
    return text if text.endswith((".", "!", "?", "...")) else text + "."


def scripted_line(released: list[str], panic: int, compressing: bool) -> str:
    """The caller's line from the facts released THIS turn. While compressing she counts out loud."""
    parts = [_OPENER[panic], *(_sentence(f) for f in released)] if released else [_NOTHING_NEW[panic]]
    if compressing:
        parts.append(COUNT)
    return " ".join(parts)
