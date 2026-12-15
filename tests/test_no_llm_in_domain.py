"""Law 2: the domain layer never calls a model, the network or reads env."""

from pathlib import Path

DOMAIN = Path(__file__).resolve().parents[1] / "src" / "under150" / "domain"
BANNED = (
    "import openai",
    "from openai",
    "import anthropic",
    "import httpx",
    "from httpx",
    "import requests",
    "os.environ",
    "import twilio",
    "from twilio",
    "time.time(",
    "datetime.now(",
)


def test_domain_is_pure():
    for f in DOMAIN.glob("*.py"):
        text = f.read_text()
        for b in BANNED:
            assert b not in text, f"{f.name} contains {b!r}"
