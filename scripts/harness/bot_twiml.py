"""Trainee bot for the Phase 4 harness: turn one labelled seed case into TwiML that SPEAKS each
trainee turn near its labelled second, so real calls (real speech-to-text, real timing) can be scored
against known truth. Pure generator; placing the calls costs money and needs Vivek's yes.

    uv run python scripts/harness/bot_twiml.py s1-slow > /tmp/s1-slow.xml

Speech length is ESTIMATED at 2.6 words per second (an assumption, not a measurement): each <Pause>
fills the gap between the end of one turn and the labelled start of the next. The harness then
records the REAL prompt arrival times, and the timer error metric uses those, not this estimate.
The bot waits ~1 s after the scenario connects so its first words land after the setup frame.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[2]
WORDS_PER_S = 2.6


def bot_twiml(case: dict, voice: str = "Polly.Matthew", lead_s: int = 1) -> str:
    """`lead_s`: silence before the first turn. A real call to the line needs the disclaimer's length (live.py)."""
    parts = [f'<?xml version="1.0" encoding="UTF-8"?><Response><Pause length="{lead_s}"/>']
    clock = 0.0
    for turn in case["turns"]:
        gap = max(0, round(turn["t_s"] - clock))
        if gap:
            parts.append(f'<Pause length="{gap}"/>')
            clock += gap
        parts.append(f'<Say voice="{voice}">{escape(turn["text"])}</Say>')
        clock += len(turn["text"].split()) / WORDS_PER_S
    parts.append('<Pause length="5"/><Play digits="*"/><Pause length="30"/></Response>')
    return "".join(parts)


if __name__ == "__main__":
    cases = {
        json.loads(line)["id"]: json.loads(line)
        for line in (ROOT / "evals" / "seed_cases.jsonl").read_text().splitlines()
        if line.strip()
    }
    print(bot_twiml(cases[sys.argv[1]]))
