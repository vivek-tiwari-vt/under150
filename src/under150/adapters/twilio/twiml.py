"""TwiML builders. Real code. Attribute names verified Dec 13, 2026 on
twilio.com/docs/voice/twiml/connect/conversationrelay.

Design (DECISIONS D4): the disclaimer is a <Say> BEFORE <Connect>, so (1) it always plays in full and
cannot be interrupted by the scenario, (2) the scenario clock starts at the `setup` message, and
(3) there is no welcomeGreeting, so the trainee speaks first, as in a real center.
"""

from __future__ import annotations

from xml.sax.saxutils import quoteattr, escape

from under150.domain.safety import DISCLAIMER


def scenario_twiml(
    ws_url: str,
    action_url: str,
    params: dict[str, str],
    voice: str | None = None,
    tts_provider: str = "ElevenLabs",
    transcription_provider: str = "Deepgram",
    hints: str = "CPR,chest,breathing,gasping,floor,apartment,address,heel of your hand,push hard",
    turn_detection: bool = True,
) -> str:
    if not ws_url.startswith("wss://"):
        raise ValueError("ConversationRelay needs a wss:// URL")
    attrs = {
        "url": ws_url,
        "ttsProvider": tts_provider,
        "transcriptionProvider": transcription_provider,
        "hints": hints,
        "interruptible": "any",
        "reportInputDuringAgentSpeech": "any",  # default "none" since May 2025: star and break-character phrases must get through
        "dtmfDetection": "true",
        "language": "en-US",
    }
    if voice:
        attrs["voice"] = voice
    if turn_detection:
        attrs.update({"turnDetection": "true", "includeInPrompt": "turn-state"})
    a = " ".join(f"{k}={quoteattr(v)}" for k, v in attrs.items())
    p = "".join(f"<Parameter name={quoteattr(k)} value={quoteattr(v)}/>" for k, v in params.items())
    return (
        '<?xml version="1.0" encoding="UTF-8"?><Response>'
        f"<Say>{escape(DISCLAIMER)}</Say>"
        f"<Connect action={quoteattr(action_url)}><ConversationRelay {a}>{p}</ConversationRelay></Connect>"
        "</Response>"
    )


def reject_busy() -> str:
    """Decline the call before it is answered: the caller hears a busy tone and Twilio bills nothing."""
    return '<?xml version="1.0" encoding="UTF-8"?><Response><Reject reason="busy"/></Response>'


def say_and_hangup(text: str) -> str:
    return f'<?xml version="1.0" encoding="UTF-8"?><Response><Say>{escape(text)}</Say><Hangup/></Response>'
