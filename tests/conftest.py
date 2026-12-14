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
