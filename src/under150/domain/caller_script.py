"""Scripted caller lines: the filler (D3), and the whole line when there is no LLM key or it times out. Pure.

She sounds like a real frightened relative: high panic is fragments and pleading and she repeats
herself; low panic is short and she follows directions. While compressing she counts out loud,
breathless and uneven, and tires. Lines are picked with a seeded Random, so two calls differ but a
test is repeatable. Built only from facts released this turn plus fixed copy, so a scripted line
never carries an unreleased fact. Every line passes the caller guards (tests/test_caller_prompt.py).
"""
from __future__ import annotations

import re
from random import Random

# Dispatcher words a frightened relative would not use unless the call-taker said them first.
JARGON = re.compile(r"\b(agonal|cardiac arrest|cardiopulmonary|cpr|unresponsive|respiratory|apneic|cyanotic"
                    r"|naloxone|narcan)\b", re.I)


def has_jargon(text: str, allowed: str = "") -> bool:
    """True when the text holds a dispatcher word that `allowed` (what the trainee said) does not."""
    low = allowed.lower()
    return any(m.group(0).lower() not in low for m in JARGON.finditer(text))


_FILLER = {
    3: ["Okay, okay,", "Oh God, okay,", "Please, okay,", "Wait, wait,"],
    2: ["Okay, okay,", "Okay,", "Um, okay,"],
    1: ["Okay,", "Alright,", "Okay, yeah,"],
    0: ["Okay,", "Got it,", "Alright,"],
}
_OPENER = {
    3: ["Please, please!", "Oh God. Oh God.", "Please hurry, please!", "I, I, okay!"],
    2: ["Okay, okay.", "Okay. Um.", "Yeah, yeah."],
    1: ["Okay.", "Yeah.", "Alright."],
    0: ["Okay.", "Yes.", "Alright."],
}
_NOTHING_NEW = {
    3: ["Please, you have to hurry, please!", "I don't, I can't, please just hurry!", "Oh God, oh God, please!",
        "Are they coming? Please, are they coming?"],
    2: ["I'm here, I'm here!", "Okay, what do I do? What do I do?", "I don't know! I don't know!"],
    1: ["Okay, I'm listening.", "Okay. Tell me what to do.", "I'm here. What do I do?"],
    0: ["Okay. What next?", "I'm doing it. What else?", "Okay, I'm ready."],
}
_COUNT_FRESH = ["One... two... three, four... five... six...", "One, two... three... four, five... six...",
                "One... two, three... four... five, six, seven..."]
_COUNT_TIRED = ["Seven... eight... I'm getting tired... nine...", "Ten... eleven... my arms... twelve...",
                "Thirteen... fourteen... I'm trying... fifteen..."]


def filler(panic: int, rng: Random) -> str:
    """Spoken at once while the real line is generated (DECISIONS D3)."""
    return rng.choice(_FILLER[panic])


def count_line(rng: Random, tired: bool) -> str:
    return rng.choice(_COUNT_TIRED if tired else _COUNT_FRESH)


def _sentence(text: str) -> str:
    text = text.strip()
    text = text[:1].upper() + text[1:]
    return text if text.endswith((".", "!", "?", "...")) else text + "."


def _say(fact: str, panic: int) -> str:
    """At high panic she says the last fragment again, the way scared callers repeat themselves."""
    last = fact.rsplit(",", 1)[-1].strip()
    if panic < 3 or last == fact.strip():
        return _sentence(fact)
    return f"{_sentence(fact)} {last[:1].upper() + last[1:]}!"


def scripted_line(released: list[str], panic: int, compressing: bool, rng: Random, tired: bool = False) -> str:
    """The caller's line from the facts released THIS turn. While compressing she counts out loud."""
    if released:
        parts = [rng.choice(_OPENER[panic]), *(_say(f, panic) for f in released)]
    elif compressing:
        parts = []  # nothing new to say: she just keeps counting
    else:
        parts = [rng.choice(_NOTHING_NEW[panic])]
    if compressing:
        parts.append(count_line(rng, tired))
    return " ".join(parts)
