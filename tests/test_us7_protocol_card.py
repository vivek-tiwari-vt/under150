"""US7: an uploaded center card is mapped to events once, with suggestions (DECISIONS D5)."""
from pathlib import Path

from under150.domain.citations import best_line
from under150.domain.protocol import parse_card

ALT = Path(__file__).resolve().parents[1] / "evals" / "alt_card_example.csv"


def test_suggests_the_floor_line_on_a_center_card():
    lines = parse_card(ALT.read_text())
    line, score = best_line("patient left on the bed, move them flat on their back on the floor", lines)
    assert line.line_id == "L7" and score > 0
