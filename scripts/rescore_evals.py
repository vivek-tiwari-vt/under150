"""Place every scripted eval call through the simulator API into a fresh SQLite file, then re-score them all
(under150.store.rescore, D25). Prints the audit JSON; exits 1 if any call scores differently on replay.

    uv run python scripts/rescore_evals.py      # seed cases, harness scripts and curveball cases
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ["seed_cases.jsonl", "harness_scripts.jsonl", "curveball_cases.jsonl"]


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        os.environ.update(DATABASE_PATH=str(Path(tmp) / "audit.db"), LLM_API_KEY="")   # scripted caller, no network
        from fastapi.testclient import TestClient

        from under150.api.app import app, db
        from under150.store.rescore import rescore
        c = TestClient(app)
        for name in CASES:
            for line in (ROOT / "evals" / name).read_text().splitlines():
                case = json.loads(line) if line.strip() else None
                if not case:
                    continue
                sid = c.post("/api/sim/start", json={"scenario_id": case["scenario"]}).json()["session_id"]
                t = 0
                for turn in case["turns"]:
                    t = int(turn["t_s"] * 1000)
                    r = c.post("/api/sim/turn", json={"session_id": sid, "text": turn["text"], "t_ms": t})
                    assert r.status_code == 200, (case["id"], r.text)   # a dropped turn would hide a difference
                c.post("/api/sim/end", json={"session_id": sid, "t_ms": t + 1000})
        out = rescore(db())
    print(json.dumps(out, indent=2))
    return 0 if not out["drift"] else 1


if __name__ == "__main__":
    sys.exit(main())
