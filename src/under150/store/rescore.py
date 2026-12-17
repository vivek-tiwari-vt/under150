"""Re-score audit (Law 2): the score is a pure function of what was said. Replay every stored, scored call
through the engine (drill.replay: detector, state machine, curveballs) and compare the events and the clock
with what was stored. A difference is either a bug or a detector rule that changed since the call.

    uv run python -m under150.store.rescore [--db PATH]   # prints JSON: calls, identical, drift
"""

from __future__ import annotations

import argparse
import json
import sqlite3

from under150.domain.clock import compute_intervals
from under150.domain.drill import replay
from under150.domain.protocol import card_path, load_card
from under150.domain.scenario import load_scenario
from under150.store import repo

SKIP = ("failed", "no_speech", "break_character")  # unscored, or a safety exit that kept no dialogue


def _key(e) -> str:
    return f"{e.type.value}@{e.t_ms}:{e.rule_id}"


def rescore(conn: sqlite3.Connection) -> dict:
    calls = conn.execute(
        f"SELECT * FROM calls WHERE end_reason IS NOT NULL AND end_reason NOT IN {SKIP} ORDER BY started_at, rowid"
    ).fetchall()
    drift = []
    for c in calls:
        s = load_scenario(c["scenario_id"])
        ses = replay(s, load_card(card_path(s.call_type.value)), repo.load_utterances(conn, c["id"]), seed=c["id"])
        stored = [e for e in repo.load_events(conn, c["id"]) if e.detector.value == "rule"]  # not llm or manual fixes
        again = compute_intervals(ses.events, s.compressions_require)
        clock = {k: [c[k], v] for k, v in again.model_dump().items() if c[k] != v}
        a, b = sorted(map(_key, stored)), sorted(map(_key, ses.events))
        if a != b or clock:
            drift.append(
                {
                    "call_id": c["id"],
                    "scenario_id": s.id,
                    "kind": c["kind"],
                    "clock": clock,
                    "stored_only": sorted(set(a) - set(b)),
                    "replayed_only": sorted(set(b) - set(a)),
                }
            )
    return {"calls": len(calls), "identical": len(calls) - len(drift), "drift": drift}


if __name__ == "__main__":
    from under150 import config

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--db", default=None, help="SQLite path (default: DATABASE_PATH)")
    args = ap.parse_args()
    print(json.dumps(rescore(repo.connect(args.db) if args.db else repo.open_db(config.load())), indent=2))
