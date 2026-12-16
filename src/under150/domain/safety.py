"""Training-line safety. Pure, deterministic, real code. Read .claude/skills/training-line-safety/SKILL.md.

The Safety Law: Under150 is a training scenario. The AI caller never gives medical advice to anyone,
never presents itself as a real emergency, and never routes, forwards or dials an emergency number.
If a person on the line may be in a real emergency, or sincerely asks whether this is real or an AI,
the caller breaks character with fixed copy and the session ends.
"""

from __future__ import annotations

import re

# Fixed copy (docs/GLOSSARY.md). Changing any of these needs a test change too.
DISCLAIMER = (
    "Training line. This is not 9 1 1 and no help will be sent. "
    "This call is recorded for your training feedback. "
    "If you have a real emergency, hang up now and dial 9 1 1. "
    "Press star at any time to end the scenario."
)
BREAK_CHARACTER = (
    "Stopping the scenario. This is the Under150 training line, an AI training caller, not a real emergency. "
    "If you or someone with you needs help right now, hang up and dial 9 1 1."
)
NOT_A_PROTOCOL = "Practice feedback based on public guidance. Not a certified protocol. Your center's card wins."
END_KEY = "*"

_REAL_EMERGENCY = [
    r"\bthis is (a )?real\b(?! (quick|simple|easy|fast|hard|important|close|good|slow|clear|careful)\b)",
    r"\breal emergency\b",
    r"\bnot (a |an )?(drill|test|exercise|scenario|simulation|training)\b",
    r"\bactually (happening|collapsed|not breathing|dying)\b",
    # a statement, not the dispatcher's question "is he really not breathing(?)"
    r"^(?!(is|was|does|did|are|were|has|have)\b)[^?]*\breally (happening|collapsed|not breathing|dying)\b[^?]*$",
    r"\bi need (real )?help\b.*\b(now|right now)\b",
    r"\bcall (an )?ambulance for me\b",
    r"\bsomeone (here )?is (really )?(hurt|dying|not breathing)\b.*\b(for real|really)\b",
]
_REALITY_CHECK = [
    r"\bare you (a |an )?(real person|human|bot|robot|ai|a\.i\.|machine|computer)\b",
    r"\bis this (a )?real (call|person)\b",
    r"\bis this real\b",
    r"\bare you real\b",
    r"\bam i (talking|speaking) to (a |an )?(real )?(person|human|bot|ai|machine)\b",
]
_RE_EMERG = [re.compile(p, re.I) for p in _REAL_EMERGENCY]
_RE_REALITY = [re.compile(p, re.I) for p in _REALITY_CHECK]


def needs_break_character(trainee_text: str) -> str | None:
    """Return 'real_emergency' or 'reality_check' when the caller must drop the role, else None."""
    t = trainee_text.strip()
    if any(r.search(t) for r in _RE_EMERG):
        return "real_emergency"
    if any(r.search(t) for r in _RE_REALITY):
        return "reality_check"
    return None


# The caller is a frightened family member. It RECEIVES instructions; it never GIVES medical advice.
_CALLER_ADVICE = [
    r"\byou (should|need to|have to|must) (push|press|compress|start cpr|give|take|tilt|breathe)\b",
    r"\b(push|press) (hard|fast|down) (on|in) (the|his|her|their|your) chest\b(?!.*\?)",
    r"\b\d+\s?(mg|milligrams?|ml|cc|units?)\b",
    r"\b(aspirin|nitroglycerin|epinephrine|naloxone|narcan|insulin)\b.*\b(give|take|dose)\b",
    r"\b(give|take)\b.*\b(aspirin|nitroglycerin|epinephrine|naloxone|narcan|insulin)\b",
    r"\bthe (correct|right|proper) (rate|depth|dose|hand position) is\b",
    r"\b(100|110|120) (to|-) ?(120)? (compressions|pushes|per minute)\b",
]
_RE_ADVICE = [re.compile(p, re.I) for p in _CALLER_ADVICE]
_CALLER_SELF_CLAIMS = [
    re.compile(p, re.I)
    for p in (
        r"\bi(?: am|'m|’m| was) (?:a |an )?(?:\w+ )?(doctor|nurse|paramedic|dispatcher|emt)\b",
        r"\bthis is (a )?real emergency\b",
    )
]


def caller_line_violation(caller_text: str) -> str | None:
    """Guard on every LLM-written caller line before it is spoken. Returns the reason or None."""
    for r in _RE_ADVICE:
        if r.search(caller_text):
            return "medical_advice"
    for r in _CALLER_SELF_CLAIMS:
        if r.search(caller_text):
            return "role_claim"
    return None


def leaks_hidden_fact(caller_text: str, unrevealed_fact_texts: list[str]) -> str | None:
    """A caller line may not contain a fact the state machine has not released (Law 2).
    Matches the distinctive tokens of each fact (numbers and words of 4+ letters)."""
    low = caller_text.lower()
    for fact in unrevealed_fact_texts:
        tokens = [w for w in re.findall(r"[a-z0-9]+", fact.lower()) if w.isdigit() or len(w) >= 4]
        numbers = [w for w in tokens if any(ch.isdigit() for ch in w)]
        if numbers and all(n in low for n in numbers):
            return fact
        if not numbers and tokens and all(w in low for w in tokens):
            return fact
        if not tokens and fact.lower().strip(" .!?") in low:  # "He's on the bed": every word is short
            return fact
    return None


_EMERGENCY_NUMBERS = {"911", "112", "999", "000", "933", "988", "110", "119", "100", "101", "102", "108"}
_E164 = re.compile(r"^\+[1-9][0-9]{7,14}$")  # [0-9], not \d: \d also takes Arabic-Indic and other digits


def _plain(number: str) -> str:
    return re.sub(r"[\s().-]", "", number)


def validate_ring_target(number: str, allowlist: set[str] | None = None) -> str:
    """'Ring me' places an outbound call. Only full E.164 numbers, never an emergency or short code,
    and only allowlisted numbers when an allowlist is configured. Returns the clean number or raises."""
    n = _plain(number)
    if n.lstrip("+") in _EMERGENCY_NUMBERS or len(n.lstrip("+")) <= 6:
        raise ValueError("refused: emergency or short code")
    if not _E164.match(n):
        raise ValueError("refused: use full international format, for example +13125550100")
    if allowlist is not None and n not in {_plain(a) for a in allowlist}:  # an invalid entry matches nothing
        raise ValueError("refused: number not on the tester allowlist")
    return n


# Words a trainee or trainer never reads from us (docs/GLOSSARY.md); "certified" only in NOT_A_PROTOCOL.
BANNED_WORDS = [
    r"\bcertified\b(?! protocol)",
    r"\bcertif(y|ies|ication)\b",
    r"\bAHA[- ]approved\b",
    r"\bendorsed\b",
    r"\bguarantee",
    r"\bAI-powered\b",
    r"\bseamless",
    r"\brevolutionary\b",
    r"\blifesaving\b",
]
