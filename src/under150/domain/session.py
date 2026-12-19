"""One training call, as a pure state holder. The WebSocket route in api/app.py feeds it frames
with the current time; it returns what to do next. No network, no LLM, no clock reads (time is passed in).

Interface for the API / simulator:
- on_prompt(text, t_ms) -> Action: "end" (break_character / max_duration, `say` is fixed copy) or
  "speak" with the facts released THIS turn, panic and compressing for the caller prompt.
  `known_facts()` gives every fact released so far (the only facts a caller prompt may hold).
- guard(text, t_ms) -> reason | None: advice, role and leak guards on caller text; hits go to guard_log.
  A streaming adapter calls it on the turn's text so far plus each new sentence.
- accept_caller_line(line, t_ms) -> str: guard + store one caller line (a fallback replaces a bad one).
  Store the whole spoken turn as ONE line so on_interrupt's heard_text maps onto it.
- on_interrupt(heard, t_ms), on_dtmf(digit, t_ms), tick(t_ms) for the max call length.
- guard_log: list of {"t_ms", "reason" (medical_advice | role_claim | leak | jargon | early_compressions | repeat), "text"} for tmp/guard.log.
- seed: set per call (the call id) so scripted lines vary between calls; rng() is seeded per turn.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from random import Random

from under150.domain import safety
from under150.domain.caller_script import has_jargon, scripted_line
from under150.domain.detector import detect
from under150.domain.emotion import strip_tags
from under150.domain.models import CallerState, EventType, ProtocolEvent, ProtocolLine, Scenario, Speaker, Utterance
from under150.domain.scenario import CLEAR_COMMANDS, moved, step, unrevealed_texts

# A hedged command does not calm a panicked caller (STT keeps fillers like "um").
HEDGES = re.compile(r"\b(maybe|i think|i guess|kind of|sort of|try to|if you can|perhaps|um+|uh+)\b", re.I)
# Reassurance calms a little (caller-side only: it releases no fact and scores nothing).
REASSURE = re.compile(
    r"\b(help is (on (the|its) way|coming)|(they're|they are) (on (the|their) way|coming)"
    r"|(the )?(ambulance|paramedics|medics|officers|police|firefighters|fire department|crew) (is|are) (on the way|coming)"
    r"|i'?m (right )?here with you|you'?re doing (great|good|well|fine)|i'?m (staying|not hanging up))\b",
    re.I,
)
# Dropped-call curveball: the trainee says they are calling the caller back (the simulator has no dial pad).
CALL_BACK = re.compile(
    r"\b(call|calling|ring|ringing|dial|dialing|dialling)\b.{0,20}\bback\b|\bcall(ing)? (the|that|your) (number|cell|phone)\b",
    re.I,
)
# Voice output and the scorer must agree on whether compressions have begun.
_EARLY_COMPRESSIONS = re.compile(
    r"\b(?:pushing|pressing|compressing|pumping|(?:doing|started|starting) (?:the )?(?:chest )?(?:compressions|cpr))\b"
    r"|(?:^|[.!?]\s+)(?:one\W+two\W+three|1\W+2\W+3)\b",
    re.I,
)
FALLBACK_LINES = ["I don't know, I don't know, please!", "Please, just tell me what to do!", "What? Say that again!"]


def curveball_lines(s: Scenario) -> dict[str, str]:
    """Fixed curveball copy (never LLM text). dead_line is a system line; the rest are the caller's.
    No digits: the leak guard matches fact numbers as substrings."""
    cb = s.curveball
    if cb is None or cb.kind == "hard_to_calm":
        return {}
    if cb.kind == "dropped_call":
        return {
            "dead_line": "The line is silent. The call has dropped.",
            "reconnect_called_back": "Hello? Hello! It cut off, I'm here, I'm still here!",
            "no_number": "You have no callback number for this caller, so you can't call back. The line stays dead.",
            "reconnect_redial": "Hello? It's me again, it cut off! Are you there?",
        }
    return {
        "handover": f"Hello? This is {cb.bystander.name}, her {cb.bystander.relation}. "
        "She can't talk right now, she gave me the phone."
    }


@dataclass
class Action:
    kind: str  # "speak" | "end"
    reason: str = ""  # for end: trainee_ended | break_character | max_duration
    say: str | None = None  # fixed text to speak (safety exit, curveball or callback), never LLM text
    opener: str | None = None  # fixed curveball line said before this turn's reply (the handover)
    system: bool = False  # `say` is a system line (the dropped call), not the caller
    released_facts: list[str] = field(default_factory=list)
    panic: int | None = None
    compressing: bool = False
    commanded: bool = False  # a clear command or recognition was heard this turn
    instructed: bool = False  # an instruction (not only recognition) was heard this turn
    holding: bool = False  # the only instruction was "stay on the line": she acknowledges, she has nothing to do
    doing: tuple[str, ...] = ()  # this turn's instruction events: she says what she is doing (D38)


@dataclass
class CallSession:
    scenario: Scenario
    card: dict[str, ProtocolLine]
    state: CallerState
    transcript: list[Utterance] = field(default_factory=list)
    events: list[ProtocolEvent] = field(default_factory=list)
    max_duration_ms: int = 6 * 60_000
    guard_log: list[dict] = field(default_factory=list)
    ended: str | None = None  # end reason once the call is over
    seed: str = ""  # per call (e.g. the call id): varies scripted lines between calls

    def rng(self) -> Random:
        """Seeded per call and turn: two calls sound different, a replay sounds the same."""
        return Random(f"{self.seed}:{len(self.transcript)}")

    def known_facts(self) -> list[str]:
        """Released facts, minus where the patient was once they have been moved (it is no longer true)."""
        gone = moved(self.scenario, self.state)
        return [
            f.text for f in self.scenario.facts if f.id in self.state.revealed and not (gone and f.id == "position")
        ]

    def _end(self, reason: str, t_ms: int, say: str | None = None) -> Action:
        self.ended = reason
        if say:
            self.transcript.append(Utterance(speaker=Speaker.SYSTEM, t_ms=t_ms, text=say))
        return Action(kind="end", reason=reason, say=say)

    def tick(self, t_ms: int) -> Action | None:
        """Ends the call once it runs past max_duration_ms. The API may call it on a timer."""
        if self.ended:
            return Action(kind="end", reason=self.ended)
        return self._end("max_duration", t_ms) if t_ms >= self.max_duration_ms else None

    def on_prompt(self, text: str, t_ms: int) -> Action:
        """1 safety.needs_break_character -> end with BREAK_CHARACTER, 2 max duration, 3 detector.detect,
        4 scenario.step, 5 return speak with released facts and panic for the caller prompt."""
        if self.ended:
            return Action(kind="end", reason=self.ended)
        self.transcript.append(Utterance(speaker=Speaker.TRAINEE, t_ms=t_ms, text=text))
        if safety.needs_break_character(text):
            return self._end("break_character", t_ms, safety.BREAK_CHARACTER)
        if over := self.tick(t_ms):
            return over
        lines, opener = curveball_lines(self.scenario), None
        if dead := self._dead_line(text, t_ms):
            if dead in ("dead_line", "no_number"):  # talking to a dead line: nobody hears it, nothing is scored
                return Action(kind="speak", say=lines[dead], system=True, panic=self.state.panic)
            opener = lines[dead]  # the line is back: this turn is heard, after the caller's hello
        speaker = self.state.speaker
        found = detect(text, t_ms, self._last_caller_turn(), self.scenario.call_type.value)
        self.events.extend(found)
        self.state, released = step(
            self.scenario,
            self.state,
            [e.type for e in found],
            confident=not HEDGES.search(text),
            reassured=bool(REASSURE.search(text)),
            t_ms=t_ms,
        )
        if self.state.speaker != speaker:
            opener = lines["handover"]
        ins = {e.type for e in found if e.type.value.startswith("instructed_")}
        # Repeat a released callback exactly, without giving a new speaker the caller's number.
        say = None
        if self.state.speaker == "caller" and any(e.type == EventType.ASKED_CALLBACK for e in found):
            number = next((f for f in self.scenario.facts if f.id == "callback" and f.id in self.state.revealed), None)
            if number and not opener:
                facts = [number.text, *(f.text for f in released if f.id != "callback")]
                say = scripted_line(facts, self.state.panic, False, self.rng(), call_type=self.scenario.call_type.value)
        elif (
            not released
            and not opener
            and {e.type for e in found} == {EventType.ASKED_ADDRESS}
            and self.state.asks.get("street") == 1
            and "street" not in self.state.revealed
        ):
            # On a first, deliberately unanswered address question the model can invent a street.
            say = "Wait, what did you say?"
        elif (
            self.scenario.caller.urgent_voice
            and self.state.patient_position == "bed"
            and {e.type for e in found} == {EventType.RECOGNIZED_ARREST}
            and not released
            and not opener
        ):
            # Announcing CPR alone gives the caller no task and does not move the patient.
            say = "What do I do?"
        elif (
            self.scenario.compressions_require
            and not self.state.compressing
            and self.state.patient_position == "floor"
            and ins == {EventType.INSTRUCTED_HANDS}
            and not released
            and not opener
        ):
            # Hand placement alone is not permission to start pushing.
            say = "My hands are there! What now?"
        if say and self.guard(say, t_ms):
            say = self.fallback_line()
        return Action(
            kind="speak",
            say=say,
            released_facts=[f.text for f in released],
            panic=self.state.panic,
            opener=opener,
            compressing=self.state.compressing,
            commanded=any(e.type in CLEAR_COMMANDS for e in found),
            instructed=bool(ins - {EventType.INSTRUCTED_STAY_ON_LINE}),
            holding=ins == {EventType.INSTRUCTED_STAY_ON_LINE},
            doing=tuple(sorted(e.value for e in ins)),
        )

    def _dead_line(self, text: str, t_ms: int) -> str | None:
        """Dropped-call curveball: the turn after `after_fact` is out, the line drops. It stays dead until the
        trainee calls back with the callback number they took, or the caller redials `redial_ms` after the drop.
        Calling back without the number gets the fixed no_number line."""
        cb, st = self.scenario.curveball, self.state
        if cb is None or cb.kind != "dropped_call" or st.line_back:
            return None
        if st.dropped_at is None:
            if cb.after_fact not in st.revealed:
                return None
            self.state = st.model_copy(update={"dropped_at": t_ms})
            return "dead_line"
        calling = bool(CALL_BACK.search(text))
        if calling and "callback" in st.revealed:
            back = "reconnect_called_back"
        elif t_ms - st.dropped_at >= cb.redial_ms:
            back = "reconnect_redial"
        else:
            return "no_number" if calling else "dead_line"
        self.state = st.model_copy(update={"line_back": True})
        return back

    def _last_caller_turn(self) -> str:
        """What the caller said (or was heard saying, if cut off) since the trainee's previous turn."""
        lines: list[str] = []
        for u in reversed(self.transcript[:-1]):  # [-1] is the trainee turn being scored
            if u.speaker is Speaker.TRAINEE:
                break
            if u.speaker is Speaker.CALLER:
                lines.insert(0, u.text if u.heard_text is None else u.heard_text)
        return " ".join(lines)

    def guard(self, text: str, t_ms: int) -> str | None:
        """Advice, role, hidden-fact and jargon guards on caller text. Returns the reason, logged, or None.
        Jargon: a dispatcher word ("agonal", "CPR") the trainee has not said and no released fact holds."""
        reason = safety.caller_line_violation(text)
        if reason is None and safety.leaks_hidden_fact(text, unrevealed_texts(self.scenario, self.state)):
            reason = "leak"
        said = " ".join([*(u.text for u in self.transcript if u.speaker is Speaker.TRAINEE), *self.known_facts()])
        if (
            reason is None
            and self.scenario.compressions_require
            and not self.state.compressing
            and _EARLY_COMPRESSIONS.search(text)
        ):
            reason = "early_compressions"
        if reason is None and has_jargon(text, said):
            reason = "jargon"
        if reason:
            self.guard_log.append({"t_ms": t_ms, "reason": reason, "text": text})
        return reason

    def fallback_line(self) -> str:
        """Fixed in-character line spoken in place of a guarded one; rotates with each guard hit."""
        return FALLBACK_LINES[max(len(self.guard_log) - 1, 0) % len(FALLBACK_LINES)]

    def caller_turn(self) -> list[str]:
        """Caller lines since the trainee last spoke: the context every caller guard check includes."""
        turn: list[str] = []
        for u in reversed(self.transcript):
            if u.speaker is not Speaker.CALLER:
                break
            turn.insert(0, u.text)
        return turn

    def accept_caller_line(self, line: str, t_ms: int) -> str:
        """Run the guards on an LLM line (with this turn's earlier caller lines, so a fact split across
        lines is still caught). Return it, or a FALLBACK_LINES entry if it fails. Store what is spoken."""
        if self.guard(" ".join([*self.caller_turn(), line]), t_ms):
            line = self.fallback_line()
        self.transcript.append(Utterance(speaker=Speaker.CALLER, t_ms=t_ms, text=line))
        return line

    def on_interrupt(self, utterance_until_interrupt: str, t_ms: int) -> None:
        """Set heard_text on the last caller utterance: the trainee only heard this part."""
        for u in reversed(self.transcript):
            if u.speaker is Speaker.CALLER:
                heard = utterance_until_interrupt  # a spoken emotion tag is not words (D38); else kept as heard
                u.heard_text = strip_tags(heard) if "[" in heard else heard
                return

    def on_dtmf(self, digit: str, t_ms: int) -> Action | None:
        """'*' ends the scenario (safety.END_KEY). Other digits are ignored."""
        return self._end("trainee_ended", t_ms) if digit == safety.END_KEY and not self.ended else None
