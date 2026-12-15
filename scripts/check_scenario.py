"""Check a scenario file against the Safety Law before it is used (docs/AUTHORING.md).

    uv run python scripts/check_scenario.py data/scenarios/my_scenario.json

Prints PASS or FAIL per check and exits 1 on any fail."""

import json
import sys
from pathlib import Path

from under150.domain.authoring import check_scenario


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        data = json.loads(Path(argv[0]).read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"FAIL file: {e}")
        return 1
    results = check_scenario(data if isinstance(data, dict) else {})
    for name, problem in results:
        print(f"FAIL {name}: {problem}" if problem else f"PASS {name}")
    return 1 if any(p for _, p in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
