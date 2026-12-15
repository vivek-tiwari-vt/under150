"""Fixed copy and the web page never use banned words (docs/GLOSSARY.md)."""

import re
from pathlib import Path

from under150.domain import safety

ROOT = Path(__file__).resolve().parents[1]
PAGES = ("index.html", "practice.html", "report.html", "cards.html", "drill.html", "trainer.html")
BANNED = [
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


def _copy_strings():
    yield from (safety.DISCLAIMER, safety.BREAK_CHARACTER, safety.NOT_A_PROTOCOL)
    for f in PAGES:
        yield (ROOT / "web" / f).read_text()  # a missing page fails here, not silently


def test_no_banned_words():
    for s in _copy_strings():
        for b in BANNED:
            assert not re.search(b, s, re.I), (b, s[:80])


def test_not_a_protocol_line_is_explicit():
    assert "Not a certified protocol" in safety.NOT_A_PROTOCOL


def test_not_a_protocol_line_fits_every_call_type():
    # Scenario packs cover fire and domestic violence calls too, so the debrief must not say T-CPR only.
    assert (
        safety.NOT_A_PROTOCOL
        == "Practice feedback based on public guidance. Not a certified protocol. Your center's card wins."
    )


def test_web_pages_use_the_fixed_debrief_copy():
    for f in PAGES:
        text = (ROOT / "web" / f).read_text()
        assert "T-CPR outline" not in text and safety.NOT_A_PROTOCOL in text, f
