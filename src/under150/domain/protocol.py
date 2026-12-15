"""Protocol card loading. Pure, real code. The card is the trust anchor for every debrief citation."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from under150.domain.models import ProtocolLine

DEFAULT_CARD = Path(__file__).resolve().parents[3] / "data" / "protocol_card.csv"
PACK_CARDS = DEFAULT_CARD.parent / "cards"


def card_path(call_type: str) -> Path:
    """Cardiac arrest keeps the original card; every other pack has data/cards/<call_type>.csv."""
    return DEFAULT_CARD if call_type == "cardiac_arrest" else PACK_CARDS / f"{call_type}.csv"


def parse_card(text: str) -> list[ProtocolLine]:
    """Parse a protocol card CSV (line_id,step,text,event,source). Uploaded cards are untrusted data:
    they are parsed into fields and never executed or obeyed."""
    rows = list(csv.DictReader(io.StringIO(text)))
    lines = [ProtocolLine(**{k: (v or "").strip() for k, v in r.items() if k}) for r in rows]
    ids = [ln.line_id for ln in lines]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate line_id in protocol card")
    if not lines:
        raise ValueError("protocol card is empty")
    return lines


def load_card(path: Path = DEFAULT_CARD) -> dict[str, ProtocolLine]:
    return {ln.line_id: ln for ln in parse_card(path.read_text())}


def lines_for_event(card: dict[str, ProtocolLine], event: str) -> list[ProtocolLine]:
    """Direct event -> line mapping (DECISIONS D5: used first; retrieval only for uploaded cards)."""
    return [ln for ln in card.values() if ln.event == event]
