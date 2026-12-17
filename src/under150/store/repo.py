"""SQLite store (DECISIONS D6). Schema follows docs/ARCHITECTURE.md section 2. On Vercel the same queries run on a
Turso database through turso_serverless, a sqlite3-shaped driver over HTTP (D39).

Raw phone numbers are never stored: the trainee id is domain.identity.trainee_id (a salted hash).
The call id doubles as the report id: a random 16-character URL-safe token, the only key to a report.
"""

from __future__ import annotations

import json
import secrets
import sqlite3
import time
from collections import Counter

import turso_serverless
from turso_serverless.session import Session as _TursoSession

from under150.domain.models import (
    COMPRESSION_TARGET_MS,
    RECOGNITION_TARGET_MS,
    FeedbackItem,
    Intervals,
    ProtocolEvent,
    Utterance,
)
from under150.domain.debrief import picked_line
from under150.domain.safety import NOT_A_PROTOCOL

SCHEMA = """
CREATE TABLE IF NOT EXISTS rate_hits (
  key TEXT NOT NULL,
  t REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS rate_hits_by_key ON rate_hits(key, t);
CREATE TABLE IF NOT EXISTS trainees (
  id TEXT PRIMARY KEY,
  first_seen TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS calls (
  id TEXT PRIMARY KEY,
  trainee_id TEXT REFERENCES trainees(id),
  call_sid TEXT,
  scenario_id TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'dial_in',
  recognition_ms INTEGER,
  first_compression_ms INTEGER,
  end_reason TEXT,
  recording_sid TEXT,
  started_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS calls_by_sid ON calls(call_sid);
CREATE INDEX IF NOT EXISTS calls_by_trainee ON calls(trainee_id, started_at);
CREATE TABLE IF NOT EXISTS utterances (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  call_id TEXT NOT NULL REFERENCES calls(id),
  speaker TEXT NOT NULL,
  t_ms INTEGER NOT NULL,
  text TEXT NOT NULL,
  heard_text TEXT,
  guard_hit TEXT
);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  call_id TEXT NOT NULL REFERENCES calls(id),
  type TEXT NOT NULL,
  t_ms INTEGER NOT NULL,
  utterance TEXT NOT NULL,
  detector TEXT NOT NULL,
  rule_id TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  call_id TEXT NOT NULL REFERENCES calls(id),
  kind TEXT NOT NULL,
  message TEXT,
  protocol_line_id TEXT,
  quoted_line TEXT,
  evidence_t_ms INTEGER,
  evidence_text TEXT,
  trap TEXT
);
CREATE TABLE IF NOT EXISTS contests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  call_id TEXT NOT NULL REFERENCES calls(id),
  event_id INTEGER REFERENCES events(id),
  event_index INTEGER,
  note TEXT NOT NULL,
  at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS drills (
  call_id TEXT PRIMARY KEY REFERENCES calls(id),
  parent_id TEXT NOT NULL REFERENCES calls(id),
  target TEXT NOT NULL,
  cue_t_ms INTEGER,
  before_ms INTEGER
);
CREATE TABLE IF NOT EXISTS call_picks (
  call_id TEXT PRIMARY KEY REFERENCES calls(id),
  trap TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS call_cards (
  call_id TEXT PRIMARY KEY REFERENCES calls(id),
  card_id TEXT NOT NULL REFERENCES protocol_cards(id)
);
CREATE TABLE IF NOT EXISTS protocol_cards (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  csv TEXT NOT NULL,
  mapping_confirmed INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS protocol_lines (
  card_id TEXT NOT NULL REFERENCES protocol_cards(id),
  line_id TEXT NOT NULL,
  text TEXT NOT NULL,
  event TEXT,
  PRIMARY KEY (card_id, line_id)
);
"""
MEMORY_WINDOW = 5


DB_ERRORS = (sqlite3.Error, turso_serverless.Error)  # catch this, not sqlite3.Error: either backend may be live


class _FreshStream(_TursoSession):
    """Outside a transaction each statement opens a new server stream: the shared connection sits idle between
    calls and an idle stream expires on the server, which would fail the next statement.
    shortcut: overrides the private _post/_autocommit of turso-serverless 0.1.0 (pinned in pyproject); recheck on
    any upgrade."""

    def _post(self, path: str, body: dict) -> bytes:
        if self._autocommit:
            body = {**body, "baton": None}
        return super()._post(path, body)


def open_db(settings) -> sqlite3.Connection:
    """The store a config.Settings names: Turso when both TURSO_* values are set, else the DATABASE_PATH file."""
    return connect(settings.database_path, settings.turso_database_url, settings.turso_auth_token)


def connect(path: str, turso_url: str = "", turso_token: str = "") -> sqlite3.Connection:
    if turso_url and turso_token:
        # isolation_level=None and BEGIN/COMMIT as on SQLite; no PRAGMAs: they would hold for one stream only
        conn = turso_serverless.Connection(_FreshStream(turso_url, auth_token=turso_token), isolation_level=None)
        conn.row_factory = turso_serverless.Row
        conn.executescript(SCHEMA)
        return conn
    conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)  # autocommit
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if path != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(SCHEMA)
    return conn


RATE_KEEP_S = 86_400  # rate-limit rows older than a day count for no window (the longest in api/app.py is 10 minutes)
_CALL_TABLES = ("contests", "call_picks", "call_cards", "feedback", "events", "utterances")  # contests point at events


def purge(conn: sqlite3.Connection, days: int, now: float) -> dict[str, int]:
    """Delete calls started more than `days` days before `now` (unix seconds), with their transcript, events,
    feedback, contests, card link and recording id; drill calls of a purged call go with it. Also trainees left
    with no call and rate-limit rows older than RATE_KEEP_S. Uploaded cards stay. days <= 0: nothing, {}.
    One transaction. Returns rows deleted per table."""
    if days <= 0:
        return {}
    cutoff = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(now - days * 86_400))
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("CREATE TEMP TABLE IF NOT EXISTS purge_ids (id TEXT PRIMARY KEY)")
        conn.execute("DELETE FROM purge_ids")
        conn.execute("INSERT INTO purge_ids SELECT id FROM calls WHERE started_at < ?", (cutoff,))
        conn.execute(  # drills of drills too: repeat until no new child is found
            "WITH RECURSIVE kids(id) AS (SELECT id FROM purge_ids UNION SELECT d.call_id FROM drills d JOIN kids "
            "ON d.parent_id = kids.id) INSERT OR IGNORE INTO purge_ids SELECT id FROM kids"
        )
        gone = {
            t: conn.execute(f"DELETE FROM {t} WHERE call_id IN (SELECT id FROM purge_ids)").rowcount
            for t in _CALL_TABLES
        }
        gone["drills"] = conn.execute(
            "DELETE FROM drills WHERE call_id IN (SELECT id FROM purge_ids) OR parent_id IN (SELECT id FROM purge_ids)"
        ).rowcount
        gone["calls"] = conn.execute("DELETE FROM calls WHERE id IN (SELECT id FROM purge_ids)").rowcount
        gone["trainees"] = conn.execute(
            "DELETE FROM trainees WHERE first_seen < ? AND id NOT IN (SELECT trainee_id FROM calls "
            "WHERE trainee_id IS NOT NULL)",
            (cutoff,),
        ).rowcount
        gone["rate_hits"] = conn.execute("DELETE FROM rate_hits WHERE t < ?", (now - RATE_KEEP_S,)).rowcount
        conn.execute("DELETE FROM purge_ids")
    except BaseException:
        conn.rollback()
        raise
    conn.commit()
    return gone


def hits(conn: sqlite3.Connection, key: str, since: float) -> list[float]:
    """Times of the uses of a rate-limit key after `since` (unix seconds), oldest first."""
    return [r[0] for r in conn.execute("SELECT t FROM rate_hits WHERE key = ? AND t > ? ORDER BY t", (key, since))]


def add_hit(conn: sqlite3.Connection, key: str, t: float, forget_before: float) -> None:
    """Records one use and drops uses too old to count for any key, so the table stays small."""
    conn.execute("DELETE FROM rate_hits WHERE t <= ?", (forget_before,))
    conn.execute("INSERT INTO rate_hits(key, t) VALUES (?, ?)", (key, t))


def drop_hit(conn: sqlite3.Connection, key: str, t: float) -> None:
    conn.execute(
        "DELETE FROM rate_hits WHERE rowid = (SELECT rowid FROM rate_hits WHERE key = ? AND t = ? LIMIT 1)", (key, t)
    )


def new_call_id() -> str:
    return secrets.token_urlsafe(12)  # 16 characters


def ensure_trainee(conn: sqlite3.Connection, trainee_id: str) -> None:
    if not trainee_id.startswith("t_"):
        raise ValueError("trainee id must be the salted hash from domain.identity, never a phone number")
    conn.execute("INSERT OR IGNORE INTO trainees(id) VALUES (?)", (trainee_id,))


def create_call(
    conn: sqlite3.Connection,
    scenario_id: str,
    kind: str = "dial_in",
    trainee_id: str | None = None,
    call_sid: str | None = None,
    call_id: str | None = None,
) -> str:
    if trainee_id:
        ensure_trainee(conn, trainee_id)
    call_id = call_id or new_call_id()
    conn.execute(
        "INSERT INTO calls(id, trainee_id, call_sid, scenario_id, kind) VALUES (?, ?, ?, ?, ?)",
        (call_id, trainee_id, call_sid, scenario_id, kind),
    )
    return call_id


def call_by_sid(conn: sqlite3.Connection, call_sid: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM calls WHERE call_sid = ? ORDER BY started_at DESC LIMIT 1", (call_sid,)
    ).fetchone()


def get_call(conn: sqlite3.Connection, call_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM calls WHERE id = ?", (call_id,)).fetchone()


def save_utterance(
    conn: sqlite3.Connection,
    call_id: str,
    speaker: str,
    t_ms: int,
    text: str,
    heard_text: str | None = None,
    guard_hit: str | None = None,
) -> None:
    conn.execute(
        "INSERT INTO utterances(call_id, speaker, t_ms, text, heard_text, guard_hit) VALUES (?,?,?,?,?,?)",
        (call_id, speaker, t_ms, text, heard_text, guard_hit),
    )


def save_events(conn: sqlite3.Connection, call_id: str, events: list[ProtocolEvent]) -> None:
    conn.executemany(
        "INSERT INTO events(call_id, type, t_ms, utterance, detector, rule_id) VALUES (?,?,?,?,?,?)",
        [(call_id, e.type.value, e.t_ms, e.utterance, e.detector.value, e.rule_id) for e in events],
    )


def save_feedback(
    conn: sqlite3.Connection, call_id: str, items: list[tuple[FeedbackItem, str | None]] | list[FeedbackItem]
) -> None:
    rows = []
    for it in items:
        f, trap = it if isinstance(it, tuple) else (it, None)
        rows.append(
            (call_id, f.kind, f.message, f.protocol_line_id, f.quoted_line, f.evidence_t_ms, f.evidence_text, trap)
        )
    conn.executemany(
        "INSERT INTO feedback(call_id, kind, message, protocol_line_id, quoted_line, evidence_t_ms, "
        "evidence_text, trap) VALUES (?,?,?,?,?,?,?,?)",
        rows,
    )


def finish_call(
    conn: sqlite3.Connection, call_id: str, intervals: Intervals, end_reason: str, recording_sid: str | None = None
) -> None:
    conn.execute(
        "UPDATE calls SET recognition_ms = ?, first_compression_ms = ?, end_reason = ?, "
        "recording_sid = COALESCE(?, recording_sid) WHERE id = ?",
        (intervals.recognition_ms, intervals.first_compression_ms, end_reason, recording_sid, call_id),
    )


def load_events(conn: sqlite3.Connection, call_id: str) -> list[ProtocolEvent]:
    rows = conn.execute("SELECT * FROM events WHERE call_id = ? ORDER BY t_ms, id", (call_id,)).fetchall()
    return [
        ProtocolEvent(
            type=r["type"], t_ms=r["t_ms"], utterance=r["utterance"], detector=r["detector"], rule_id=r["rule_id"]
        )
        for r in rows
    ]


def load_utterances(conn: sqlite3.Connection, call_id: str) -> list[Utterance]:
    return [
        Utterance(speaker=r["speaker"], t_ms=r["t_ms"], text=r["text"], heard_text=r["heard_text"])
        for r in conn.execute("SELECT * FROM utterances WHERE call_id = ? ORDER BY t_ms, id", (call_id,))
    ]


def save_drill(
    conn: sqlite3.Connection, call_id: str, parent_id: str, target: str, cue_t_ms: int | None, before_ms: int | None
) -> None:
    conn.execute(
        "INSERT INTO drills(call_id, parent_id, target, cue_t_ms, before_ms) VALUES (?,?,?,?,?)",
        (call_id, parent_id, target, cue_t_ms, before_ms),
    )


def save_call_card(conn: sqlite3.Connection, call_id: str, card_id: str) -> None:
    """The uploaded card a call was scored against (none: the default card). A drill of it cites the same card."""
    conn.execute("INSERT INTO call_cards(call_id, card_id) VALUES (?,?)", (call_id, card_id))


def call_card(conn: sqlite3.Connection, call_id: str) -> str | None:
    row = conn.execute("SELECT card_id FROM call_cards WHERE call_id = ?", (call_id,)).fetchone()
    return row["card_id"] if row else None


def called_before(conn: sqlite3.Connection, trainee_id: str, call_id: str) -> bool:
    """A finished call by this trainee other than `call_id` (failed, silent or safety-exit calls don't count)."""
    return (
        conn.execute(
            "SELECT 1 FROM calls WHERE trainee_id = ? AND id != ? AND end_reason IS NOT NULL "
            "AND end_reason NOT IN ('failed', 'no_speech', 'break_character') LIMIT 1",
            (trainee_id, call_id),
        ).fetchone()
        is not None
    )


def save_pick(conn: sqlite3.Connection, call_id: str, trap: str) -> None:
    """The weakest trap a phone call was picked to test (US10). Only when the pick chose the scenario for it."""
    conn.execute("INSERT OR REPLACE INTO call_picks(call_id, trap) VALUES (?, ?)", (call_id, trap))


def get_pick(conn: sqlite3.Connection, call_id: str) -> str | None:
    row = conn.execute("SELECT trap FROM call_picks WHERE call_id = ?", (call_id,)).fetchone()
    return row["trap"] if row else None


def get_drill(conn: sqlite3.Connection, call_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM drills WHERE call_id = ?", (call_id,)).fetchone()


def load_report(conn: sqlite3.Connection, call_id: str) -> dict | None:
    """The report payload in docs/API_CONTRACT.md. No phone numbers, no Twilio ids."""
    call = get_call(conn, call_id)
    if call is None:
        return None
    timeline = load_utterances(conn, call_id)
    feedback = [
        FeedbackItem(
            kind=r["kind"],
            message=r["message"] or "",
            protocol_line_id=r["protocol_line_id"],
            quoted_line=r["quoted_line"],
            evidence_t_ms=r["evidence_t_ms"],
            evidence_text=r["evidence_text"],
        )
        for r in conn.execute(
            "SELECT * FROM feedback WHERE call_id = ? AND protocol_line_id IS NOT NULL ORDER BY id", (call_id,)
        )
    ]
    return {
        "call_id": call_id,
        "scenario_id": call["scenario_id"],
        "kind": call["kind"],
        "end_reason": call["end_reason"],
        "intervals": {"recognition_ms": call["recognition_ms"], "first_compression_ms": call["first_compression_ms"]},
        "targets": {"recognition_ms": RECOGNITION_TARGET_MS, "first_compression_ms": COMPRESSION_TARGET_MS},
        "timeline": [u.model_dump() for u in timeline],
        "events": [e.model_dump() for e in load_events(conn, call_id)],
        "feedback": [f.model_dump() for f in feedback],
        "recording_url": f"/api/report/{call_id}/audio" if call["recording_sid"] or call["call_sid"] else None,
        "note": NOT_A_PROTOCOL,
        "training_only": True,
    } | ({"picked_trap": {"trap": t, "line": picked_line(t)}} if (t := get_pick(conn, call_id)) else {})


def save_contest(conn: sqlite3.Connection, call_id: str, event_index: int, note: str) -> dict:
    """A trainer marks a detected event wrong. Returns the eval case it becomes (red-first loop)."""
    events = conn.execute("SELECT * FROM events WHERE call_id = ? ORDER BY t_ms, id", (call_id,)).fetchall()
    if not 0 <= event_index < len(events):
        raise IndexError("no such event on this call")
    ev = events[event_index]
    conn.execute(
        "INSERT INTO contests(call_id, event_id, event_index, note) VALUES (?,?,?,?)",
        (call_id, ev["id"], event_index, note),
    )
    return {
        "utterance": ev["utterance"],
        "contested_event": ev["type"],
        "detector": ev["detector"],
        "rule_id": ev["rule_id"],
        "note": note,
    }


def contests_as_eval_cases(conn: sqlite3.Connection) -> list[str]:
    """JSONL lines for evals/: each contested event becomes a case to relabel."""
    rows = conn.execute(
        "SELECT c.note, e.type, e.utterance, e.rule_id FROM contests c JOIN events e ON e.id = c.event_id ORDER BY c.id"
    ).fetchall()
    return [
        json.dumps(
            {
                "text": r["utterance"],
                "contested_event": r["type"],
                "rule_id": r["rule_id"],
                "note": r["note"],
                "needs_label": True,
            }
        )
        for r in rows
    ]


def weakest_cue(conn: sqlite3.Connection, trainee_id: str) -> str | None:
    """The trap this trainee missed most often in their last 5 calls (US10 memory).
    Ties go to the trap missed most recently."""
    calls = [
        r["id"]
        for r in conn.execute(
            "SELECT id FROM calls WHERE trainee_id = ? AND COALESCE(end_reason, '') NOT IN ('failed', 'no_speech') "
            "ORDER BY started_at DESC, rowid DESC LIMIT ?",
            (trainee_id, MEMORY_WINDOW),
        )
    ]
    if not calls:
        return None
    counts: Counter[str] = Counter()
    last_seen: dict[str, int] = {}
    for rank, cid in enumerate(calls):  # rank 0 is the newest call
        for r in conn.execute(
            "SELECT trap FROM feedback WHERE call_id = ? AND trap IS NOT NULL AND kind IN ('missed', 'late', 'note')",
            (cid,),
        ):
            counts[r["trap"]] += 1
            last_seen.setdefault(r["trap"], rank)
    if not counts:
        return None
    return max(counts, key=lambda t: (counts[t], -last_seen[t]))


def save_card(conn: sqlite3.Connection, name: str, csv_text: str, lines: list) -> str:
    """Store an uploaded card. Every line starts UNCONFIRMED (event NULL): uploaded event values are
    not trusted until the trainer confirms them (D5)."""
    card_id = secrets.token_urlsafe(8)
    conn.execute("INSERT INTO protocol_cards(id, name, csv) VALUES (?, ?, ?)", (card_id, name, csv_text))
    conn.executemany(
        "INSERT INTO protocol_lines(card_id, line_id, text, event) VALUES (?, ?, ?, NULL)",
        [(card_id, ln.line_id, ln.text) for ln in lines],
    )
    return card_id


def get_card(conn: sqlite3.Connection, card_id: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM protocol_cards WHERE id = ?", (card_id,)).fetchone()


def confirm_card(conn: sqlite3.Connection, card_id: str, confirmed: dict) -> None:
    """confirmed: {line_id: ProtocolLine with its confirmed event}. Replaces any earlier mapping."""
    conn.execute("UPDATE protocol_lines SET event = NULL WHERE card_id = ?", (card_id,))
    conn.executemany(
        "UPDATE protocol_lines SET event = ? WHERE card_id = ? AND line_id = ?",
        [(ln.event, card_id, lid) for lid, ln in confirmed.items()],
    )
    conn.execute("UPDATE protocol_cards SET mapping_confirmed = 1 WHERE id = ?", (card_id,))


def confirmed_lines(conn: sqlite3.Connection, card_id: str) -> dict[str, str]:
    """{line_id: event} for confirmed lines only."""
    return {
        r["line_id"]: r["event"]
        for r in conn.execute(
            "SELECT line_id, event FROM protocol_lines WHERE card_id = ? AND event IS NOT NULL", (card_id,)
        )
    }


# Trainer view. Each statistic is one query, returned next to its rows so the page can show it.
# Scored = ended, not failed, not silent, not a safety exit; drills restart mid-call, so they never count.
_SCORED = (
    "c.end_reason IS NOT NULL AND c.end_reason NOT IN ('failed', 'no_speech', 'break_character') AND c.kind != 'drill'"
)
RATES_SQL = (
    "SELECT c.kind, COUNT(*) AS calls,\n"
    "  SUM(c.recognition_ms IS NOT NULL AND c.recognition_ms < 90000) AS recognized_by_90s,\n"
    "  SUM(c.first_compression_ms IS NOT NULL AND c.first_compression_ms < 150000) AS compressions_by_150s\n"
    f"FROM calls c\nWHERE {_SCORED}\n  AND c.scenario_id IN ({{ids}})\nGROUP BY c.kind ORDER BY c.kind"
)
MISSED_SQL = (
    "SELECT f.protocol_line_id, f.quoted_line, COUNT(*) AS times\n"
    "FROM feedback f JOIN calls c ON c.id = f.call_id\n"
    f"WHERE f.kind = 'missed' AND {_SCORED}\n"
    "GROUP BY f.protocol_line_id, f.quoted_line ORDER BY times DESC, f.protocol_line_id LIMIT 5"
)
RECENT_SQL = (
    "SELECT c.id, c.trainee_id, c.scenario_id, c.kind, c.recognition_ms, c.first_compression_ms,\n"
    "  c.end_reason, c.started_at\nFROM calls c\n"
    "WHERE c.end_reason IS NOT NULL AND c.end_reason != 'break_character'\n"
    "ORDER BY c.started_at DESC, c.rowid DESC LIMIT 20"
)
TRAINEES_SQL = (
    "SELECT c.trainee_id FROM calls c WHERE c.trainee_id IS NOT NULL\n"
    "GROUP BY c.trainee_id ORDER BY MAX(c.started_at) DESC, MAX(c.rowid) DESC LIMIT 20"
)


def trainer_view(conn: sqlite3.Connection, cardiac_ids: list[str]) -> dict:
    """Recent calls, the 90 s / 150 s shares per call kind (cardiac only), the most missed card lines, and
    each trainee's weakest trap. Every number is read from the store; each comes with the query behind it."""

    def run(sql: str, params: list) -> dict:
        return {"sql": sql, "params": params, "rows": [dict(r) for r in conn.execute(sql, params)]}

    rates_sql = RATES_SQL.replace("{ids}", ", ".join("?" * len(cardiac_ids)))
    trainees = [r["trainee_id"] for r in conn.execute(TRAINEES_SQL)]
    return {
        "rates": run(rates_sql, list(cardiac_ids)),
        "missed_lines": run(MISSED_SQL, []),
        "recent": run(RECENT_SQL, []),
        "weakest": {
            "source": f"store/repo.py weakest_cue(trainee_id): the trap missed most in the last "
            f"{MEMORY_WINDOW} scored calls, ties to the most recent. Trainees: {TRAINEES_SQL}",
            "rows": [{"trainee_id": t, "weakest_trap": weakest_cue(conn, t)} for t in trainees],
        },
    }
