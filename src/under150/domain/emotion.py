"""Emotion tags for the caller's voice (D38). Pure.

ElevenLabs v3/v4 voices read inline audio tags such as [crying] or [panicked, fast]; other voices would speak
them aloud. The tag is chosen here from the caller's state, never by the LLM: any [bracket] text the LLM writes
is stripped before the guard sees the sentence (strip_tags), so it can neither inject a tag nor hide words inside
one. Tags are added to the spoken stream only, after the guard, one per sentence (a streamed tag fades). They
never reach the stored transcript, heard_text, the report, the simulator or the detector.
"""

from __future__ import annotations

import re

from under150.domain.models import CallerState, Scenario

TAGS = frozenset(
    {
        "[panicked, fast]",
        "[shaky, briskly]",
        "[whispering]",
        "[out of breath]",
        "[out of breath, exhausted]",
    }
)
TIRED_AFTER = 3  # compressing turns before she sounds tired (as in the caller prompt)
_BRACKET = re.compile(r"\[[^\]]*\]?")
_SENTENCE = re.compile(r"(?<=[!?])\s+|(?<=[^.]\.)\s+")  # "..." is a pause inside a sentence, not an end
_V3_V4 = re.compile(r"-v[34](_turbo)?(-|$)")


def strip_tags(text: str) -> str:
    """Any [bracket] text, an unclosed one to the end, removed; spaces closed up."""
    return " ".join(_BRACKET.sub(" ", text).split())


def speaks_tags(voice: str | None) -> bool:
    """Only an ElevenLabs v3/v4 voice string ('<id>-v4', '<id>-v4_turbo-0.3_0.8') reads tags."""
    return bool(voice and _V3_V4.search(voice))


def tag_for(scenario: Scenario, state: CallerState) -> str | None:
    """One tag from the caller's state. Whisper and urgent profiles persist. Otherwise counting she is out of
    breath; a bystander is shaken but steadier; otherwise the panic level. Calm (panic 0): no tag."""
    if scenario.caller.whisper and state.speaker == "caller":
        return "[whispering]"
    # Cooperation can change without switching vocal style halfway through the call.
    if scenario.caller.urgent_voice and state.speaker == "caller":
        return "[panicked, fast]"
    if state.compressing:
        return "[out of breath, exhausted]" if state.compress_turns >= TIRED_AFTER else "[out of breath]"
    if state.speaker == "bystander":
        return "[shaky, briskly]"
    return {3: "[panicked, fast]", 2: "[panicked, fast]", 1: "[shaky, briskly]"}.get(state.panic)


def tag_sentences(text: str, tag: str | None, cont: bool = False) -> str:
    """The tag before every sentence of a spoken chunk. `cont`: the chunk goes on a sentence the last chunk
    left open on "...", so its first part gets no tag."""
    if not tag:
        return text
    assert tag in TAGS, tag
    parts = [s for s in _SENTENCE.split(text.strip()) if s]
    return " ".join(s if cont and i == 0 else f"{tag} {s}" for i, s in enumerate(parts))
