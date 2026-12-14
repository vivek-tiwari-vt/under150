"""Event detector: rules first, LLM only for utterances no rule matches (DECISIONS D2). Pure.

The winning strategy from scripts/bench/spike_detector.py ("hybrid": negation-aware regex rules,
then rapidfuzz partial_ratio >= 90 against canonical phrases) is ported here in Phase 2.
The LLM fallback lives in adapters/llm and returns a candidate EventType that this module accepts
only for NON-scored events, or as a 'needs review' flag. It never grants credit on its own.
"""
from __future__ import annotations

from under150.domain.models import ProtocolEvent


def detect(text: str, t_ms: int) -> list[ProtocolEvent]:
    """All protocol events in one trainee utterance, each with detector=RULE and the rule_id."""
    raise NotImplementedError("Phase 2: port detect_hybrid from scripts/bench/spike_detector.py")
