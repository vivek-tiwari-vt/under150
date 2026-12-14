"""Citation retrieval for UPLOADED protocol cards, whose lines have no `event` column we trust.
DECISIONS D5: keyword-weighted token overlap won the spike (scripts/bench/spike_citation.py). Pure."""
from __future__ import annotations

from under150.domain.models import ProtocolLine


def best_line(query: str, card: list[ProtocolLine]) -> tuple[ProtocolLine, float]:
    """Top protocol line for a feedback topic, with its score. Below the cutoff the debrief says
    'no matching line on your card' instead of citing a weak match."""
    raise NotImplementedError("Phase 3: port from scripts/bench/spike_citation.py")
