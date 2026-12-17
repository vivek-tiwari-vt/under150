"""The store picks Turso only when both TURSO_* values are set (D39). No network: the Turso round trip runs the real
turso_serverless Connection, Cursor and Row over a stand-in session backed by sqlite3, so it checks the driver
surface repo.py uses, not the HTTP wire."""

import sqlite3

import pytest
import turso_serverless
from turso_serverless.session import Session, StmtResult

from under150 import config
from under150.store import repo


class _SqliteSession:
    """What turso_serverless.Connection asks of its session, answered by a local sqlite3 file."""

    def __init__(self, url: str, auth_token: str | None = None) -> None:
        self.db = sqlite3.connect(":memory:", isolation_level=None)

    @property
    def autocommit(self) -> bool:
        return not self.db.in_transaction

    def execute_stmt(self, sql, args=None, named_args=None, want_rows=True) -> StmtResult:
        try:
            cur = self.db.execute(sql, args or dict(named_args or []))
        except sqlite3.Error as e:
            raise RuntimeError(str(e)) from None
        cols = [d[0] for d in cur.description or []]
        return StmtResult(cols, cur.fetchall() if cols else [], cur.rowcount, cur.lastrowid)

    def execute_pipeline(self, requests, track_autocommit=True):
        self.db.executescript(requests[0]["sql"])
        return [{"type": "ok"}]

    def close(self) -> None:
        self.db.close()


def _settings(monkeypatch, **env):
    for k in ("TURSO_DATABASE_URL", "TURSO_AUTH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return config.load()


@pytest.mark.parametrize(
    "env",
    [{}, {"TURSO_DATABASE_URL": "libsql://x.turso.io"}, {"TURSO_AUTH_TOKEN": "t"}],
)
def test_sqlite_unless_both_turso_names_are_set(monkeypatch, tmp_path, env):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "t.db"))
    assert isinstance(repo.open_db(_settings(monkeypatch, **env)), sqlite3.Connection)


def test_both_turso_names_pick_turso_and_round_trip(monkeypatch, tmp_path):
    monkeypatch.setattr(repo, "_FreshStream", _SqliteSession)
    s = _settings(monkeypatch, TURSO_DATABASE_URL="libsql://x.turso.io", TURSO_AUTH_TOKEN="t")
    conn = repo.open_db(s)
    assert isinstance(conn, turso_serverless.Connection)

    repo.ensure_trainee(conn, "t_abc")
    call_id = repo.create_call(conn, "s1_gasping_bed", "dial_in", "t_abc", "CA1")
    row = repo.call_by_sid(conn, "CA1")
    assert row["id"] == call_id and row["scenario_id"] == "s1_gasping_bed" and row[0] == call_id
    assert dict(repo.get_call(conn, call_id))["trainee_id"] == "t_abc"

    conn.execute("BEGIN IMMEDIATE")  # app._tx: a failed block leaves nothing behind
    conn.execute("UPDATE calls SET end_reason = 'x' WHERE id = ?", (call_id,))
    conn.rollback()
    assert repo.get_call(conn, call_id)["end_reason"] is None

    with pytest.raises(repo.DB_ERRORS):
        conn.execute("SELECT nope FROM calls")
    assert repo.purge(conn, 1, 10**10)["calls"] == 1  # BEGIN IMMEDIATE, a temp table, rowcount


def test_fresh_stream_only_outside_a_transaction(monkeypatch):
    sent = []
    monkeypatch.setattr(Session, "_post", lambda self, path, body: sent.append(body["baton"]))
    s = repo._FreshStream("libsql://x.turso.io", auth_token="t")
    s._baton = "old"
    s._autocommit = True
    s._post("/v3/cursor", {"baton": s._baton})
    s._autocommit = False
    s._post("/v3/cursor", {"baton": s._baton})
    assert sent == [None, "old"]
