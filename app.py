"""Vercel entrypoint (DECISIONS D39): Vercel loads a top-level `app` from app.py at the repo root. The package lives
under src/ and reads data/ and web/ from the repo tree, so put src/ first on the path and re-export the app."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from under150.api.app import app  # noqa: E402

__all__ = ["app"]
