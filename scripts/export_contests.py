"""Print every contested event as a JSONL eval case to relabel (the red-first loop, issue #11).

    uv run python scripts/export_contests.py >> evals/contested_cases.jsonl
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from under150 import config  # noqa: E402
from under150.store import repo  # noqa: E402

if __name__ == "__main__":
    for line in repo.contests_as_eval_cases(repo.connect(config.load().database_path)):
        print(line)
