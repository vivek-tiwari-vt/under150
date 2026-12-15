"""Drill the miss: restart a finished call at the moment before its first missed or late step (pure rules)."""

import pytest
from under150.domain.clock import compute_intervals
from under150.domain.drill import Moment, drill_feedback, pick_moment, replay, upto
from under150.domain.models import Detector, EventType as E, ProtocolEvent, Speaker
from under150.domain.protocol import card_path, load_card
from under150.domain.scenario import initial_state, load_scenario
from under150.domain.session import CallSession

S1_CALL = [
    (2_000, "911, what is the address of your emergency?"),
    (9_000, "What is the address?"),
    (12_000, "What apartment number?"),
    (20_000, "Is he awake?"),
    (30_000, "Is he breathing normally?"),
    (50_000, "Okay, stay with me."),
    (110_000, "This is cardiac arrest. We start CPR now."),
    (120_000, "Get him off the bed onto the floor."),
    (130_000, "Put the heel of your hand in the center of his chest."),
    (140_000, "Push hard and fast."),
]


def _call(sid="s1_gasping_bed", turns=S1_CALL):
    s = load_scenario(sid)
    ses = CallSession(scenario=s, card=load_card(card_path(s.call_type.value)), state=initial_state(s), seed="x")
    for t, text in turns:
        a = ses.on_prompt(text, t)
        ses.accept_caller_line(" ".join(a.released_facts) or "Please hurry!", t)
    return ses


def _ev(kind, t):
    return ProtocolEvent(type=E(kind), t_ms=t, utterance="x", detector=Detector.RULE, rule_id="r")


def test_replay_reproduces_the_stored_call():
    ses = _call()
    again = replay(ses.scenario, ses.card, ses.transcript, seed="x")
    assert again.events == ses.events and again.state == ses.state
    assert [u.text for u in again.transcript] == [u.text for u in ses.transcript]


def test_late_recognition_restarts_at_the_breathing_answer():
    ses = _call()
    m = pick_moment(ses.scenario, ses.events, compute_intervals(ses.events, ses.scenario.compressions_require))
    assert m == Moment(target=E.RECOGNIZED_ARREST, cue_t_ms=30_000, before_ms=110_000)
    cut = upto(ses.transcript, m.cue_t_ms)
    assert cut[-1].speaker is Speaker.CALLER and "gasping" in cut[-1].text
    assert [u.t_ms for u in cut if u.speaker is Speaker.TRAINEE][-1] == 30_000


def test_missed_apartment_restarts_after_the_address_question():
    s = load_scenario("s1_gasping_bed")
    evs = [
        _ev("asked_address", 5_000),
        _ev("asked_conscious", 10_000),
        _ev("asked_breathing_normally", 15_000),
        _ev("recognized_arrest", 20_000),
        _ev("instructed_floor", 25_000),
        _ev("instructed_hands", 30_000),
        _ev("instructed_push", 35_000),
    ]
    m = pick_moment(s, evs, compute_intervals(evs, s.compressions_require))
    assert m == Moment(target=E.ASKED_APARTMENT, cue_t_ms=5_000, before_ms=None)


def test_missed_address_restarts_at_the_start_and_a_clean_call_has_no_drill():
    s = load_scenario("s1_gasping_bed")
    assert pick_moment(s, [], compute_intervals([], s.compressions_require)).cue_t_ms is None
    evs = [
        _ev("asked_address", 5_000),
        _ev("asked_apartment", 6_000),
        _ev("asked_conscious", 10_000),
        _ev("asked_breathing_normally", 15_000),
        _ev("recognized_arrest", 20_000),
        _ev("instructed_floor", 25_000),
        _ev("instructed_hands", 30_000),
        _ev("instructed_push", 35_000),
    ]
    assert pick_moment(s, evs, compute_intervals(evs, s.compressions_require)) is None


def test_pack_miss_restarts_after_its_cue():
    s = load_scenario("ch1_cant_speak_diner")
    evs = [_ev("asked_address", 3_000), _ev("asked_callback", 5_000), _ev("asked_can_speak", 9_000)]
    m = pick_moment(s, evs, compute_intervals(evs, s.compressions_require))
    assert m == Moment(target=E.INSTRUCTED_BACK_BLOWS, cue_t_ms=9_000, before_ms=None)


def test_drill_feedback_cites_the_line_and_shows_before_and_after():
    s = load_scenario("s1_gasping_bed")
    card = load_card()
    m = Moment(target=E.RECOGNIZED_ARREST, cue_t_ms=30_000, before_ms=110_000)
    [hit] = drill_feedback(s, m, [_ev("recognized_arrest", 34_000)], card)
    assert hit.kind == "met" and hit.protocol_line_id == "L5" and hit.evidence_t_ms == 34_000
    assert "4 seconds after" in hit.message and "80 seconds" in hit.message
    [miss] = drill_feedback(s, m, [_ev("asked_address", 40_000)], card)
    assert miss.kind == "missed" and miss.protocol_line_id == "L5"


@pytest.mark.parametrize(
    "after_ms, said",
    [(1_000, "1 second after"), (1_999, "1 second after"), (500, "under a second after"), (2_000, "2 seconds after")],
)
def test_drill_seconds_read_as_plain_english(after_ms, said):
    m = Moment(target=E.RECOGNIZED_ARREST, cue_t_ms=30_000, before_ms=31_000)
    [hit] = drill_feedback(
        load_scenario("s1_gasping_bed"), m, [_ev("recognized_arrest", 30_000 + after_ms)], load_card()
    )
    assert said in hit.message and "1 seconds" not in hit.message and "0 seconds" not in hit.message
    assert "First try: 0:31, 1 second after the cue." in hit.message
