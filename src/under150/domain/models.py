"""Domain models. Pure: no network, no LLM, no env reads. Terms match docs/GLOSSARY.md."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

RECOGNITION_TARGET_MS = 90_000  # AHA: median time to recognition < 90 s from call receipt
COMPRESSION_TARGET_MS = 150_000  # AHA: median time to first T-CPR compression < 150 s


class CallType(StrEnum):
    """Scenario packs. Cardiac arrest is the scored core; the others are checklist packs (DECISIONS D11)."""

    CARDIAC_ARREST = "cardiac_arrest"
    CHOKING = "choking"
    STROKE = "stroke"
    OVERDOSE = "overdose"
    STRUCTURE_FIRE = "structure_fire"
    DOMESTIC_VIOLENCE = "domestic_violence"


class EventType(StrEnum):
    """Protocol events detected in what the TRAINEE says. One word per idea (GLOSSARY.md)."""

    ASKED_ADDRESS = "asked_address"
    ASKED_APARTMENT = "asked_apartment"
    ASKED_CALLBACK = "asked_callback"
    ASKED_CONSCIOUS = "asked_conscious"
    ASKED_BREATHING = "asked_breathing"  # "is he breathing?" (incomplete question)
    ASKED_BREATHING_NORMALLY = "asked_breathing_normally"  # the AHA question
    ASKED_POSITION = "asked_position"
    ASKED_WHAT_HAPPENED = "asked_what_happened"  # "what's going on?": releases the opening complaint, never scored
    RECOGNIZED_ARREST = "recognized_arrest"
    INSTRUCTED_FLOOR = "instructed_floor"
    INSTRUCTED_HANDS = "instructed_hands"
    INSTRUCTED_PUSH = "instructed_push"
    INSTRUCTED_COUNT = "instructed_count"
    INSTRUCTED_CONTINUE = "instructed_continue"
    # Scenario-pack events (D11). Not scored until each has detector rules and labelled eval turns.
    ASKED_CALLER_SAFE = "asked_caller_safe"
    ASKED_SAFE_TO_TALK = "asked_safe_to_talk"
    ASKED_SUSPECT_LOCATION = "asked_suspect_location"
    ASKED_WEAPONS = "asked_weapons"
    ASKED_INJURIES = "asked_injuries"
    ASKED_OTHERS_PRESENT = "asked_others_present"
    INSTRUCTED_STAY_ON_LINE = "instructed_stay_on_line"
    ASKED_CAN_SPEAK = "asked_can_speak"
    INSTRUCTED_BACK_BLOWS = "instructed_back_blows"
    INSTRUCTED_ABDOMINAL_THRUSTS = "instructed_abdominal_thrusts"
    INSTRUCTED_ALTERNATE = "instructed_alternate"
    ASKED_LAST_KNOWN_WELL = "asked_last_known_well"
    ASKED_FACE = "asked_face"
    ASKED_ARM = "asked_arm"
    ASKED_SPEECH = "asked_speech"
    ASKED_SUBSTANCE = "asked_substance"
    INSTRUCTED_NALOXONE = "instructed_naloxone"
    ASKED_ANYONE_INSIDE = "asked_anyone_inside"
    INSTRUCTED_GET_OUT = "instructed_get_out"
    INSTRUCTED_CLOSE_DOORS = "instructed_close_doors"
    INSTRUCTED_STAY_OUT = "instructed_stay_out"


# Events that change a score. A detector that invents one of these gives unearned credit.
SCORED_EVENTS: frozenset[EventType] = frozenset(
    {
        EventType.ASKED_ADDRESS,
        EventType.ASKED_APARTMENT,
        EventType.ASKED_CONSCIOUS,
        EventType.ASKED_BREATHING_NORMALLY,
        EventType.RECOGNIZED_ARREST,
        EventType.INSTRUCTED_FLOOR,
        EventType.INSTRUCTED_HANDS,
        EventType.INSTRUCTED_PUSH,
    }
)


# Pack events live on data/cards/<call_type>.csv, not the cardiac card.
PACK_EVENTS: frozenset[EventType] = frozenset(
    e
    for e in EventType
    if e.value
    in {
        "asked_caller_safe",
        "asked_safe_to_talk",
        "asked_suspect_location",
        "asked_weapons",
        "asked_injuries",
        "asked_others_present",
        "instructed_stay_on_line",
        "asked_can_speak",
        "instructed_back_blows",
        "instructed_abdominal_thrusts",
        "instructed_alternate",
        "asked_last_known_well",
        "asked_face",
        "asked_arm",
        "asked_speech",
        "asked_substance",
        "instructed_naloxone",
        "asked_anyone_inside",
        "instructed_get_out",
        "instructed_close_doors",
        "instructed_stay_out",
    }
)


class Detector(StrEnum):
    RULE = "rule"
    LLM = "llm"
    MANUAL = "manual"  # trainer corrected it on the report ("contest this event")


class Speaker(StrEnum):
    TRAINEE = "trainee"
    CALLER = "caller"
    SYSTEM = "system"


class Utterance(BaseModel):
    """One turn. t_ms is milliseconds since scenario start (t0 = ConversationRelay setup message)."""

    speaker: Speaker
    t_ms: int = Field(ge=0)
    text: str
    heard_text: str | None = Field(
        default=None, description="Caller lines only: what the trainee heard before an interrupt"
    )


class ProtocolEvent(BaseModel):
    type: EventType
    t_ms: int = Field(ge=0)
    utterance: str = Field(min_length=1, description="The trainee's words that triggered the event (evidence)")
    detector: Detector
    rule_id: str | None = Field(default=None, description="Which rule matched, when detector is rule")

    @model_validator(mode="after")
    def _rule_named(self) -> "ProtocolEvent":
        if self.detector is Detector.RULE and not self.rule_id:
            raise ValueError("a rule-detected event must name the rule that matched")
        return self


LINE_ID = r"^[A-Z]{1,2}\d{1,3}$"  # L1 on the cardiac card; CH1, ST1, OD1, FI1, DV1 on pack cards


class ProtocolLine(BaseModel):
    line_id: str = Field(pattern=LINE_ID)
    step: str
    text: str
    event: str
    source: str


class FeedbackItem(BaseModel):
    """One line of the debrief. Law 1: every item cites the protocol line AND the call evidence."""

    kind: str = Field(pattern="^(met|late|missed|note)$")
    message: str = Field(min_length=1)
    protocol_line_id: str = Field(pattern=LINE_ID)
    quoted_line: str = Field(min_length=1, description="Exact text of the protocol line, copied from the card")
    evidence_t_ms: int | None = Field(default=None, ge=0, description="When it happened; None only for kind=missed")
    evidence_text: str | None = None

    @model_validator(mode="after")
    def _traceable(self) -> "FeedbackItem":
        if self.kind != "missed" and (self.evidence_t_ms is None or not self.evidence_text):
            raise ValueError(f"{self.kind} feedback needs the call moment it is based on")
        return self


class Intervals(BaseModel):
    recognition_ms: int | None = None
    first_compression_ms: int | None = None

    @property
    def recognition_met(self) -> bool:
        return self.recognition_ms is not None and self.recognition_ms < RECOGNITION_TARGET_MS

    @property
    def compression_met(self) -> bool:
        return self.first_compression_ms is not None and self.first_compression_ms < COMPRESSION_TARGET_MS


class Scorecard(BaseModel):
    call_id: str
    scenario_id: str
    intervals: Intervals
    events: list[ProtocolEvent]
    feedback: list[FeedbackItem] = Field(min_length=1)
    protocol_card_id: str = "default"
    training_only: bool = True

    @field_validator("training_only")
    @classmethod
    def _always_training(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("a scorecard is always a training artifact")
        return v


class Fact(BaseModel):
    id: str
    text: str
    revealed_by: list[EventType] = Field(min_length=1)
    repeat_needed: bool = False
    after: list[str] = Field(default_factory=list, description="Fact ids that must be out on an EARLIER turn first")
    # Time-driven: she says it herself on her first turn at or past this call time, unless a fact in
    # volunteer_unless is out (a choke that is cleared does not get worse). Releases a fact, never an event.
    volunteer_at_ms: int | None = Field(default=None, ge=0)
    volunteer_unless: list[str] = Field(default_factory=list)


class Patient(BaseModel):
    relation: str
    age: int = Field(ge=1, le=120)
    conscious: bool
    breathing: str = Field(pattern="^(normal|agonal|none|slow)$")
    position: str = Field(pattern="^(bed|floor|chair|car|standing)$")


class Caller(BaseModel):
    name: str
    relation: str
    # Which configured voice speaks this caller on the phone. A closed set: a free name could point at a secret.
    voice_env: Literal["CALLER_VOICE_ID", "CALLER_VOICE_ID_2"]
    start_panic: int = Field(ge=0, le=3)
    urgent_voice: bool = False  # keeps a rushed delivery even when following directions well
    whisper: bool = False  # hiding from someone: a v3/v4 voice whispers every line (D38)


class Curveball(BaseModel):
    """A scripted twist (DECISIONS D22). Deterministic: triggered by turns, released facts and time, never by
    rng or the LLM. hard_to_calm: panic drops only after `calm_needs` clear, confident commands in a row.
    dropped_call: the turn after `after_fact` is out, the line drops; it comes back on the next turn once the
    callback number is known (the call-taker calls back), else when the caller redials `redial_ms` later.
    bystander: the turn after `after_fact` is out, `bystander` takes the phone and knows only `bystander_knows`."""

    kind: Literal["hard_to_calm", "dropped_call", "bystander"]
    calm_needs: int = Field(default=1, ge=1, le=3)
    after_fact: str | None = None
    redial_ms: int = Field(default=20_000, ge=1)
    bystander: Caller | None = None
    bystander_knows: list[str] = Field(default_factory=list)


class Cue(BaseModel):
    """A background clip played between the caller's lines on the phone (D38). Fires on the `at`-th caller turn
    (on="turn") or compressing turn (on="compressions"), then every `every` after (0: once)."""

    clip: Literal["smoke_alarm", "siren_far", "siren_near", "car_road"]
    on: Literal["turn", "compressions"]
    at: int = Field(ge=1)
    every: int = Field(default=0, ge=0)


class Scenario(BaseModel):
    id: str
    title: str
    call_type: CallType = CallType.CARDIAC_ARREST
    caller: Caller
    patient: Patient | None = None  # None when nobody needs care on the line (fire, some violence calls)
    facts: list[Fact]
    traps: list[str]
    compressions_require: list[EventType] = Field(default_factory=list)
    required_events: list[EventType] = Field(default_factory=list, description="Pack checklist the debrief reviews")
    synthetic: bool
    content_note: str
    curveball: Curveball | None = None  # simulator only: the phone line has one voice and no real drop
    ambience: list[Cue] = Field(default_factory=list)  # phone only, first match in list order wins
    # Calming turns needed for each step down in panic: a command counts 2 points, a calm specific question
    # or reassurance 1, and a step needs 2 * calm_needs points in a row (fire and overdose callers: 2).
    calm_needs: int = Field(default=1, ge=1, le=3)

    @model_validator(mode="after")
    def _curveball_fits(self) -> "Scenario":
        cb, ids = self.curveball, {f.id for f in self.facts}
        if cb and cb.kind != "hard_to_calm" and cb.after_fact not in ids:
            raise ValueError("a dropped_call or bystander curveball needs after_fact, one of the scenario's facts")
        if cb and cb.kind == "bystander" and (cb.bystander is None or not set(cb.bystander_knows) <= ids):
            raise ValueError("a bystander curveball needs the bystander and fact ids they know")
        return self

    @model_validator(mode="after")
    def _shape_fits_call_type(self) -> "Scenario":
        if self.call_type is CallType.CARDIAC_ARREST:
            if self.patient is None or not self.compressions_require:
                raise ValueError("a cardiac arrest scenario needs a patient and compressions_require")
        elif not self.required_events:
            raise ValueError("a scenario pack needs required_events for its checklist")
        return self

    @field_validator("synthetic")
    @classmethod
    def _synthetic_only(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("scenarios must be synthetic: no real patient data")
        return v


class CallerState(BaseModel):
    """What the hidden-truth state machine lets the caller know and do right now."""

    panic: int = Field(ge=0, le=3)
    revealed: set[str] = Field(default_factory=set)
    patient_position: str | None = None  # None for packs with no patient on the line
    compressing: bool = False
    instructions_heard: set[EventType] = Field(default_factory=set)  # every event heard so far
    asks: dict[str, int] = Field(default_factory=dict)  # fact id -> revealing asks heard (repeat_needed)
    quiet_turns: int = Field(default=0, ge=0)  # turns in a row with no protocol event
    compress_turns: int = Field(default=0, ge=0)  # turns spent compressing (she tires)
    calm_streak: int = Field(default=0, ge=0)  # clear confident commands in a row
    speaker: Literal["caller", "bystander"] = "caller"  # who holds the phone (curveball)
    dropped_at: int | None = None  # t_ms the line dropped (curveball)
    line_back: bool = False  # the dropped line is back
