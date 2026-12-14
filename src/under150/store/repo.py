"""SQLite store (DECISIONS D6). Schema follows docs/ARCHITECTURE.md section 2."""
from __future__ import annotations

import sqlite3


def connect(path: str) -> sqlite3.Connection:
    raise NotImplementedError("Phase 1: create tables trainees, calls, utterances, events, feedback, contests")


def save_utterance(conn: sqlite3.Connection, call_id: str, speaker: str, t_ms: int, text: str,
                   heard_text: str | None = None) -> None:
    raise NotImplementedError("Phase 1")


def weakest_cue(conn: sqlite3.Connection, trainee_id: str) -> str | None:
    """The trap this trainee missed most often in their last 5 calls (US10 memory)."""
    raise NotImplementedError("Phase 5 (nice-to-have)")
