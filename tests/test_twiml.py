"""Green now: TwiML puts the disclaimer before the scenario and never forwards the call."""

import re

import pytest

from under150.adapters.twilio.twiml import say_and_hangup, scenario_twiml


def test_disclaimer_before_connect_and_trainee_speaks_first():
    x = scenario_twiml(
        "wss://example.test/ws/relay", "https://example.test/twiml/after", {"scenario_id": "s1_gasping_bed"}
    )
    assert x.index("<Say>Training line.") < x.index("<Connect")
    assert "welcomeGreeting" not in x
    assert 'dtmfDetection="true"' in x and '<Parameter name="scenario_id" value="s1_gasping_bed"/>' in x


def test_never_dials_or_forwards():
    x = scenario_twiml("wss://example.test/ws/relay", "https://example.test/twiml/after", {})
    assert not re.search(r"<Dial|<Enqueue|<Redirect", x)


def test_requires_wss():
    with pytest.raises(ValueError):
        scenario_twiml("ws://example.test/ws/relay", "https://example.test/after", {})


def test_escapes_text():
    assert "&lt;b&gt;" in say_and_hangup("<b>")


def test_trainee_input_reaches_us_while_the_caller_talks():
    """reportInputDuringAgentSpeech defaults to "none" since May 2025: without "any", a trainee who talks
    over the counting caller, presses star or says a real-emergency phrase would not be heard until she stops."""
    from under150.adapters.twilio.twiml import scenario_twiml

    x = scenario_twiml("wss://h/ws/relay", "https://h/twiml/after", {"scenario_id": "s1_gasping_bed"})
    assert 'reportInputDuringAgentSpeech="any"' in x and 'interruptible="any"' in x
