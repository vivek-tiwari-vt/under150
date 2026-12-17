"""Scripted caller lines: the filler (D3), and the whole line when there is no LLM key or it times out. Pure.

She sounds like a real frightened relative: high panic is fragments and pleading and she repeats
herself; low panic is short and she follows directions. Pack callers (a choking coworker, a stroke spouse, a
caller hiding in a bathroom) plead in their own way. While compressing she counts out loud,
breathless and uneven, and tires. Lines are picked with a seeded Random, so two calls differ but a
test is repeatable. Built only from facts released this turn plus fixed copy, so a scripted line
never carries an unreleased fact. Every line passes the caller guards (tests/test_caller_prompt.py).
"""

from __future__ import annotations

import re
from random import Random

# Dispatcher words a frightened relative would not use unless the call-taker said them first.
JARGON = re.compile(
    r"\b(agonal|cardiac arrest|cardiopulmonary|cpr|unresponsive|respiratory|apneic|cyanotic"
    r"|naloxone|narcan|heimlich|abdominal thrusts?|back blows?|last known well|opioids?)\b",
    re.I,
)


def has_jargon(text: str, allowed: str = "") -> bool:
    """True when the text holds a dispatcher word that `allowed` (what the trainee said) does not."""
    low = allowed.lower()
    return any(m.group(0).lower() not in low for m in JARGON.finditer(text))


# Fillers are short noises, never "Okay" or "Got it": the line after them often starts with "Okay", and an
# assistant's "Got it. What next?" is what the first real call sounded like (D38). Spoken only when the LLM is
# slow (caller.FILLER_WAIT_S), or now and then on a scripted turn, more often the more scared she is.
_FILLER = {
    3: ["Oh God...", "Oh God, oh God.", "Please...", "Wait, wait..."],
    2: ["Oh God.", "Um...", "Oh no..."],
    1: ["Um...", "Uh..."],
    0: ["Um..."],
}
SCRIPTED_FILLER_ODDS = {3: 0.5, 2: 0.35, 1: 0.15, 0: 0.0}
# "{p}" is what she calls the patient ("Dad"); lines holding it are used only when she has a name for them.
_NOTHING_NEW = {
    3: [
        "Please, you have to hurry, please!",
        "I don't, I can't... please just hurry!",
        "Oh God, oh God, please!",
        "Are they coming? Please, are they coming?",
        "{p}? {p}! Oh God, {p}, wake up!",
    ],
    2: [
        "I'm here, I'm here!",
        "What do I do? What do I do?",
        "I don't know! I don't know!",
        "{p}? Can you hear me? {p}!",
    ],
    1: ["What do I do now?", "Tell me what to do.", "I'm here. What do I do?", "{p}, hang on... hang on."],
    0: ["What do I do now?", "I'm here. Tell me what to do.", "What now?"],
}
# After a clear command or "this is cardiac arrest": scared, but with the call-taker, never "I don't know!".
_FOLLOWING = {
    3: [
        "Oh God. Oh God... tell me what to do!",
        "No, no, no... tell me what to do!",
        "Please, just tell me what to do!",
    ],
    2: ["Oh God... what do I do?", "Tell me what to do. Please.", "Oh no... what do I do?"],
    1: ["Tell me what to do.", "What do I do? Tell me.", "Please... tell me."],
    0: ["Tell me what to do.", "I'm ready. Tell me.", "Just tell me."],
}
# After an instruction with nothing new to report: she is doing it, so she never asks what to do (od1 answered
# "spray it in one nostril" with "What do I do?"). Fits "get out", "close the door" and "stay on the line" alike.
_ACTING = {
    3: ["I'm trying, I'm trying! Please hurry!", "Oh God... I'm doing it, I'm doing it!", "I'm trying, please hurry!"],
    2: ["I'm trying, I'm trying.", "I'm doing it... please hurry.", "I'm doing it, I'm doing it..."],
    1: ["I'm doing it.", "Doing it... doing it now.", "Doing it... doing it."],
    0: ["Doing it now.", "Doing it.", "I'm doing it."],
}
# On a cardiac call she says what she is doing, as it happens, never that it is done (the state decides that).
# {o} him/her, {s} he/she, {s_} He/She, {d} his/her.
_DOING = {
    "instructed_floor": [
        "I'm pulling {o} down... {s}'s so heavy...",
        "I've got {o}... I've got {o}, I'm getting {o} down...",
        "{s_}'s heavy... I'm trying... I'm pulling...",
    ],
    "instructed_hands": [
        "My hands are on {d} chest... like this?",
        "Okay... middle of {d} chest... okay, okay...",
        "I've got my hands on {o}... okay...",
    ],
}
_PRONOUNS = {"him": ("him", "he", "his"), "her": ("her", "she", "her")}
# What a frightened relative calls the patient, and the patient's pronoun, by the patient's relation to her.
PATIENT = {
    "father": ("Dad", "him"),
    "mother": ("Mom", "her"),
    "grandfather": ("Grandpa", "him"),
    "grandmother": ("Grandma", "her"),
    "husband": ("Honey", "him"),
    "wife": ("Honey", "her"),
    "father-in-law": ("", "him"),
    "brother": ("", "him"),
}
# A frightened lay person on each kind of call, at high panic. State-free on purpose: a line keyed by call
# type must not assert anything a scenario hides or contradicts ("I can't talk loud" would answer the
# safe-to-talk question unasked; "it's still stuck" is wrong for a caller whose mother can still cough).
_PACK_NOTHING_NEW = {
    "choking": ["Please hurry, please!", "What do I do? Please!", "Are they coming? Please, are they coming?"],
    "stroke": ["I'm scared. Are they on the way?", "Please, are they coming?", "What do I do? Please hurry."],
    "overdose": ["Please hurry, I don't know what to do!", "Are they coming? Please!", "Please, please hurry."],
    "structure_fire": ["Please hurry! Are they coming?", "Are they on the way? Please!", "Please, please hurry!"],
    "domestic_violence": ["Please... are they coming?", "Please hurry.", "Are they on the way?"],
}
_NUMBERS = (
    "one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen"
    " eighteen nineteen twenty twenty-one twenty-two twenty-three twenty-four twenty-five twenty-six twenty-seven"
    " twenty-eight twenty-nine thirty"
).split()
PER_TURN = 6  # numbers she gets out in one turn
_GASPS = ["I'm getting tired...", "my arms...", "I'm trying..."]


_HOLDING = {  # "stay on the line with me": nothing to do, she just stays
    3: ["Okay. Okay, I'm here. Please hurry!", "I'm here, I'm here. Please!", "I'm not going anywhere. Please!"],
    2: ["Okay. Okay, I'm here.", "I'm here. I'm not hanging up.", "I'm still here."],
    1: ["Okay. I'm here.", "I'm here.", "Yeah... I'm here."],
    0: ["Okay. I'm here.", "I'm here.", "Yeah, I'm here."],
}


def _pick(rng: Random, pool: list[str], avoid: str, patient: str = "") -> str:
    """A line from the pool that is not in what she said last turn (pleas never come twice in a row). Lines
    that name the patient fill in what she calls them, and are left out when she has no name for them."""
    name, pron = PATIENT.get(patient, ("", ""))
    o, s, d = _PRONOUNS.get(pron, ("", "", ""))
    usable = [
        x for x in pool if ("{p}" not in x or name) and ("{o}" not in x and "{s" not in x and "{d}" not in x or o)
    ]
    filled = [x.format(p=name, o=o, s=s, s_=s.capitalize(), d=d) for x in usable]
    fresh = [x for x in filled if x not in avoid]
    return rng.choice(fresh or filled)


# A known trainee calling back (US10): her first line knows the voice and nothing else. No fact, no detail of
# an earlier call: the scenario is new each time.
REPEAT_OPENERS = ("You again? Okay, okay.", "Oh, it's you again. Okay.", "You again. Okay, I'm here.")


def filler(panic: int, rng: Random) -> str:
    """Spoken while the real line is still being generated (DECISIONS D3, D38)."""
    return rng.choice(_FILLER[panic])


def scripted_filler(panic: int, rng: Random) -> str:
    """Now and then before a scripted line, more often the more scared she is; else nothing (D38)."""
    return filler(panic, rng) if rng.random() < SCRIPTED_FILLER_ODDS[panic] else ""


def count_line(rng: Random, tired: bool, start: int = 1) -> str:
    """Six numbers out loud from `start`, breathless and uneven, carrying on from the last turn and wrapping
    after thirty. Tired, she gasps in the middle."""
    nums = [_NUMBERS[(start - 1 + i) % 30] for i in range(PER_TURN)]
    out = nums[0].capitalize()
    for i, n in enumerate(nums[1:], 1):
        out += rng.choice(("... ", ", ", "... ")) + (rng.choice(_GASPS) + " " if tired and i == 3 else "") + n
    return out + "..."


def count_start(compress_turns: int) -> int:
    """Where this turn's count starts: `compress_turns` already includes this turn."""
    return (PER_TURN * max(compress_turns - 1, 0)) % 30 + 1


def _sentence(text: str) -> str:
    text = text.strip()
    text = text[:1].upper() + text[1:]
    return text if text.endswith((".", "!", "?", "...")) else text + "."


def _say(fact: str, panic: int, hiding: bool = False) -> str:
    """At high panic she says the last fragment again, the way scared callers repeat themselves. A caller
    hiding from someone (domestic violence) never shouts it."""
    last = fact.rsplit(",", 1)[-1].strip()
    if panic < 3 or hiding or last == fact.strip():
        return _sentence(fact)
    return f"{_sentence(fact)} {last[:1].upper() + last[1:]}!"


def scripted_line(
    released: list[str],
    panic: int,
    compressing: bool,
    rng: Random,
    tired: bool = False,
    commanded: bool = False,
    call_type: str = "cardiac_arrest",
    instructed: bool = False,
    count_from: int = 1,
    holding: bool = False,
    avoid: str = "",
    patient: str = "",
    doing: tuple[str, ...] = (),
) -> str:
    """The caller's line after the filler, from the facts released THIS turn. While compressing she counts
    out loud. `commanded`: the trainee just gave a clear command or called the arrest, so she follows instead of
    floundering. `instructed`: it was an instruction, so she is doing it rather than asking what to do.
    `holding`: the only instruction was to stay on the line, so she says she is there. `avoid`: her last turn.
    `patient`: the patient's relation, for what she calls them; `doing`: this turn's instruction events."""
    if released:
        parts = [_say(f, panic, call_type == "domestic_violence") for f in released]
    elif compressing:
        parts = []  # nothing new to say: she just keeps counting
    elif holding:
        parts = [_pick(rng, _HOLDING[panic], avoid)]
    elif instructed:
        acts = [line for d in doing for line in _DOING.get(d, [])] if call_type == "cardiac_arrest" else []
        parts = [_pick(rng, acts, avoid, patient) if acts and patient in PATIENT else _pick(rng, _ACTING[panic], avoid)]
    elif commanded:
        parts = [_pick(rng, _FOLLOWING[panic], avoid, patient)]
    else:
        lines = _PACK_NOTHING_NEW.get(call_type) if panic >= 2 else None
        parts = [_pick(rng, lines or _NOTHING_NEW[panic], avoid, patient)]
    if compressing:
        parts.append(count_line(rng, tired, count_from))
    return " ".join(parts)
