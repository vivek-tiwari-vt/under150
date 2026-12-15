"""Delete calls older than RETENTION_DAYS (default 60; DECISIONS D27) from the db at DATABASE_PATH, the same
purge the server runs at startup. Prints the rows deleted per table.

    uv run python scripts/purge_old_calls.py
    RETENTION_DAYS=0 keeps everything.
"""

from __future__ import annotations

import time

from under150 import config
from under150.store import repo

if __name__ == "__main__":
    s = config.load()
    gone = repo.purge(repo.connect(s.database_path), s.retention_days, time.time())
    print(f"retention {s.retention_days} days, db {s.database_path}")
    for table, n in gone.items():
        print(f"{table}: {n}")
    if not gone:
        print("nothing purged (RETENTION_DAYS is 0)")
