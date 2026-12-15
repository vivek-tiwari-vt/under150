"""QA review of one practice call. Pure.

Items and example point weights come from the sample call-taking review forms (Police, Fire, EMS) in
APCO/NENA ANS 1.107.1-2015, which the standard marks as informative: a center sets its own weights.
Only items we can detect in the trainee's words are modeled (data/qa_forms.csv, DECISIONS D15).
An item counts only when the scenario tests it; address and callback always count.
"""

from __future__ import annotations

import csv
from pathlib import Path

from pydantic import BaseModel

from under150.domain.models import SCORED_EVENTS, CallType, Detector, EventType, ProtocolEvent, Scenario

FORMS = Path(__file__).resolve().parents[3] / "data" / "qa_forms.csv"
FORM_FOR = {
    CallType.CARDIAC_ARREST: "EMS",
    CallType.CHOKING: "EMS",
    CallType.STROKE: "EMS",
    CallType.OVERDOSE: "EMS",
    CallType.STRUCTURE_FIRE: "FIRE",
    CallType.DOMESTIC_VIOLENCE: "POLICE",
}
ALWAYS = {EventType.ASKED_ADDRESS, EventType.ASKED_CALLBACK}


class FormRow(BaseModel):
    item: str
    question: str
    points: int
    events: frozenset[EventType]


class QAItem(BaseModel):
    item: str
    question: str
    points: int
    applicable: bool
    met: bool
    evidence_t_ms: int | None = None
    evidence_text: str | None = None


class QAReview(BaseModel):
    form: str
    items: list[QAItem]
    earned: int
    possible: int
    percent: float


def load_forms(path: Path = FORMS) -> dict[str, list[FormRow]]:
    forms: dict[str, list[FormRow]] = {}
    with path.open(newline="") as f:
        for r in csv.DictReader(f):
            forms.setdefault(r["form"], []).append(
                FormRow(
                    item=r["item"],
                    question=r["question"],
                    points=int(r["points"]),
                    events=frozenset(EventType(e) for e in r["events"].split(";")),
                )
            )
    return forms


def _tested(s: Scenario) -> set[EventType]:
    tested = set(s.required_events) | set(s.compressions_require) | ALWAYS
    if s.call_type is CallType.CARDIAC_ARREST:
        tested |= SCORED_EVENTS
    return tested


def qa_review(s: Scenario, events: list[ProtocolEvent]) -> QAReview:
    """LLM-detected events never earn credit (Safety Law rule 4)."""
    tested = _tested(s)
    credited = sorted((e for e in events if e.detector is not Detector.LLM), key=lambda e: e.t_ms)
    items = []
    for row in load_forms()[FORM_FOR[s.call_type]]:
        # only events this scenario tests: naloxone on a cardiac call is not "gave the CPR instructions"
        hit = next((e for e in credited if e.type in row.events & tested), None)
        items.append(
            QAItem(
                item=row.item,
                question=row.question,
                points=row.points,
                applicable=bool(row.events & tested),
                met=hit is not None,
                evidence_t_ms=hit.t_ms if hit else None,
                evidence_text=hit.utterance if hit else None,
            )
        )
    possible = sum(i.points for i in items if i.applicable)
    earned = sum(i.points for i in items if i.applicable and i.met)
    return QAReview(
        form=FORM_FOR[s.call_type],
        items=items,
        earned=earned,
        possible=possible,
        percent=round(100 * earned / possible, 2) if possible else 0.0,
    )
