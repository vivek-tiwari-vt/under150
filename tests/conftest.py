from pathlib import Path

import pytest

from under150.domain.models import Detector, EventType, ProtocolEvent
from under150.domain.protocol import load_card
from under150.domain.scenario import load_scenario


@pytest.fixture
def s1():
    return load_scenario("s1_gasping_bed")


@pytest.fixture
def card():
    return load_card()


def ev(kind: str, t_s: float, text: str = "test utterance") -> ProtocolEvent:
    return ProtocolEvent(type=EventType(kind), t_ms=int(t_s * 1000), utterance=text, detector=Detector.MANUAL)


@pytest.fixture
def make_event():
    return ev


_ENV_NAMES = [
    line.split("=", 1)[0]
    for line in (Path(__file__).parents[1] / ".env.example").read_text().splitlines()
    if "=" in line and not line.startswith("#")
]


@pytest.fixture(autouse=True)
def _no_local_dotenv(monkeypatch):
    """Tests never read the developer's .env: a filled one (real Twilio values) changed what two tests saw."""
    import dotenv

    import under150.config

    monkeypatch.setattr(under150.config, "load_dotenv", lambda *a, **k: False)
    monkeypatch.setattr(dotenv, "dotenv_values", lambda *a, **k: {})
    for name in _ENV_NAMES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _own_db(monkeypatch, tmp_path):
    """Each test gets its own database: rate-limit counts live there now and must not leak between tests or runs."""
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
