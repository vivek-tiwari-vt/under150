"""US4: when the trainee talks over the caller, the transcript keeps only what was heard."""

from under150.domain.models import Speaker
from under150.domain.scenario import initial_state
from under150.domain.session import CallSession


def test_interrupt_truncates_heard_text(s1, card):
    s = CallSession(scenario=s1, card=card, state=initial_state(s1))
    s.accept_caller_line("My dad, he just fell over, he's not, please send someone!", 5_000)
    s.on_interrupt("My dad, he just fell over", 6_200)
    last = [u for u in s.transcript if u.speaker is Speaker.CALLER][-1]
    assert last.heard_text == "My dad, he just fell over"
