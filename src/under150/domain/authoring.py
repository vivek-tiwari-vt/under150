"""Safety Law checks for a scenario file a training center writes (docs/AUTHORING.md).

`check_scenario(data)` returns (check, problem) pairs; problem is None when the check passes. Pure: reads the
protocol cards from disk, no network, no LLM. `scripts/check_scenario.py` is the command line around it."""

from __future__ import annotations

import re

from pydantic import ValidationError

from under150.domain import safety
from under150.domain.detector import detect
from under150.domain.models import EventType as E, Scenario
from under150.domain.protocol import card_path, lines_for_event, load_card

# One call-taker question or command per event, and the call type it is asked on. A fact is reachable when
# the detector hears the example for one of its revealed_by events on the scenario's call type.
EXAMPLES: dict[E, tuple[str, str]] = {
    E.ASKED_ADDRESS: ("cardiac_arrest", "What's the address of your emergency?"),
    E.ASKED_APARTMENT: ("cardiac_arrest", "What apartment are you in?"),
    E.ASKED_CALLBACK: ("cardiac_arrest", "What's your callback number?"),
    E.ASKED_CONSCIOUS: ("cardiac_arrest", "Is he awake?"),
    E.ASKED_BREATHING: ("cardiac_arrest", "Is he breathing?"),
    E.ASKED_BREATHING_NORMALLY: ("cardiac_arrest", "Is he breathing normally?"),
    E.ASKED_POSITION: ("cardiac_arrest", "Where is he right now?"),
    E.ASKED_WHAT_HAPPENED: ("cardiac_arrest", "Tell me exactly what happened."),
    E.RECOGNIZED_ARREST: ("cardiac_arrest", "This is cardiac arrest."),
    E.INSTRUCTED_FLOOR: ("cardiac_arrest", "Get him onto the floor."),
    E.INSTRUCTED_HANDS: ("cardiac_arrest", "Put your hands in the center of his chest."),
    E.INSTRUCTED_PUSH: ("cardiac_arrest", "Push hard and fast."),
    E.INSTRUCTED_COUNT: ("cardiac_arrest", "Count out loud with me."),
    E.INSTRUCTED_CONTINUE: ("cardiac_arrest", "Keep going, don't stop."),
    E.ASKED_CALLER_SAFE: ("domestic_violence", "Are you safe right now?"),
    E.ASKED_SAFE_TO_TALK: ("domestic_violence", "Are you safe to talk?"),
    E.ASKED_SUSPECT_LOCATION: ("domestic_violence", "Where is he right now?"),
    E.ASKED_WEAPONS: ("domestic_violence", "Does he have any weapons?"),
    E.ASKED_INJURIES: ("domestic_violence", "Is anyone hurt?"),
    E.ASKED_OTHERS_PRESENT: ("domestic_violence", "Is anyone else in the house?"),
    E.INSTRUCTED_STAY_ON_LINE: ("domestic_violence", "Stay on the line with me."),
    E.ASKED_CAN_SPEAK: ("choking", "Can she speak or cough?"),
    E.INSTRUCTED_BACK_BLOWS: ("choking", "Give her five back blows."),
    E.INSTRUCTED_ABDOMINAL_THRUSTS: ("choking", "Now five abdominal thrusts."),
    E.INSTRUCTED_ALTERNATE: ("choking", "Keep alternating back blows and thrusts."),
    E.ASKED_LAST_KNOWN_WELL: ("stroke", "When was he last known normal?"),
    E.ASKED_FACE: ("stroke", "Ask him to smile. Does one side droop?"),
    E.ASKED_ARM: ("stroke", "Have him raise both arms. Does one drift down?"),
    E.ASKED_SPEECH: ("stroke", "Is his speech slurred?"),
    E.ASKED_SUBSTANCE: ("overdose", "Did he take anything?"),
    E.INSTRUCTED_NALOXONE: ("overdose", "Spray the naloxone in one nostril."),
    E.ASKED_ANYONE_INSIDE: ("structure_fire", "Is anyone still inside the house?"),
    E.INSTRUCTED_GET_OUT: ("structure_fire", "Get out of the house now."),
    E.INSTRUCTED_CLOSE_DOORS: ("structure_fire", "Close the doors behind you."),
    E.INSTRUCTED_STAY_OUT: ("structure_fire", "Stay out, don't go back in."),
}

_SUFFIX = r"(Street|St|Avenue|Ave|Road|Rd|Lane|Ln|Drive|Dr|Court|Ct|Boulevard|Blvd|Way|Place|Pl|Circle|Terrace|Parkway|Highway)"
_REAL = [
    (re.compile(r"(?<!\d)\d{3}[-. )]*\d{3}[-. ]?\d{4}(?!\d)"), "a 10-digit phone number"),
    (re.compile(r"(?<!\d)\d{5}(-\d{4})?(?!\d)"), "a ZIP code"),
    (re.compile(r",\s*[A-Z]{2}\b"), "a state abbreviation"),
    (re.compile(_SUFFIX + r"\.?,\s*[A-Z][a-z]+"), "a city or state after the street"),
]
ADULT_AGE = 18


def _strings(data: dict) -> list[str]:
    """Every piece of text in the file a trainee or trainer could hear or read (ids and env names excepted)."""
    out: list[str] = []

    def walk(v, key=""):
        if isinstance(v, str) and key not in ("id", "voice_env", "call_type", "kind"):
            out.append(v)
        elif isinstance(v, dict):
            for k, x in v.items():
                walk(x, k)
        elif isinstance(v, list):
            for x in v:
                walk(x, key if key in ("facts",) else "")

    walk(data)
    return [s for s in out if not re.fullmatch(r"[a-z_]+", s)]  # event names and fact ids in lists


def _first(problems: list[str]) -> str | None:
    return "; ".join(problems) if problems else None


def check_scenario(data: dict) -> list[tuple[str, str | None]]:
    """Run every check on one parsed scenario file."""
    synthetic = (
        "synthetic",
        None if data.get("synthetic") is True else '"synthetic" must be true: fictional people and places only',
    )
    try:
        s = Scenario(**{**data, "synthetic": True})
    except (ValidationError, TypeError) as e:
        return [("schema", str(e).splitlines()[0] + f" ({len(str(e).splitlines())} lines)"), synthetic]
    texts = _strings(data)
    ids = {f.id for f in s.facts}
    card = load_card(card_path(s.call_type.value)) if card_path(s.call_type.value).exists() else {}
    heard = {ev for ev in E if ev in {x.type for x in detect(EXAMPLES[ev][1], 0, "", s.call_type.value)}}
    refs = [f"{f.id} names {r}" for f in s.facts for r in [*f.after, *f.volunteer_unless] if r not in ids]
    if s.curveball:
        refs += [
            f"curveball names {r}" for r in [s.curveball.after_fact, *s.curveball.bystander_knows] if r and r not in ids
        ]
    return [
        ("schema", None),
        synthetic,
        (
            "adult_patient",
            None
            if s.patient is None or s.patient.age >= ADULT_AGE
            else f"patient age {s.patient.age}: adult patients only (no child patients in practice calls)",
        ),
        (
            "no_real_places_or_numbers",
            _first([f"{what} in {t!r}" for t in texts for r, what in _REAL if r.search(t)]),
        ),
        (
            "no_banned_words",
            _first([f"{b!r} in {t!r}" for t in texts for b in safety.BANNED_WORDS if re.search(b, t, re.I)]),
        ),
        (
            "caller_lines_safe",
            _first([f"{v} in {f.text!r}" for f in s.facts if (v := safety.caller_line_violation(f.text))]),
        ),
        (
            "facts_reachable",
            _first(
                [
                    f"{f.id}: no question the detector hears on a {s.call_type.value} call releases it"
                    for f in s.facts
                    if f.volunteer_at_ms is None and not set(f.revealed_by) & heard
                ]
            ),
        ),
        ("fact_references", _first(sorted(set(refs)))),
        (
            "card_lines_exist",
            None
            if card
            and not (
                missing := [
                    e.value for e in [*s.required_events, *s.compressions_require] if not lines_for_event(card, e.value)
                ]
            )
            else f"no card for {s.call_type.value}"
            if not card
            else f"no line on the {s.call_type.value} card for {', '.join(missing)}",
        ),
    ]
