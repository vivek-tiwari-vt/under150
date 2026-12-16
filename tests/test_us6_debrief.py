"""US6: the debrief quotes the protocol line and the call moment for every item (Law 1)."""

import pytest

from under150.domain.clock import compute_intervals
from under150.domain.debrief import build_feedback, voice_debrief
from under150.domain.safety import NOT_A_PROTOCOL


def _events(make_event):
    return [
        make_event("asked_address", 2, "911, what is the address?"),
        make_event("asked_breathing", 58, "Is he breathing?"),
        make_event("recognized_arrest", 112, "That's not normal breathing."),
        make_event("instructed_floor", 125),
        make_event("instructed_hands", 140),
        make_event("instructed_push", 151),
    ]


def test_feedback_cites_card_and_flags_missed_apartment(s1, card, make_event):
    evs = _events(make_event)
    fb = build_feedback(s1, evs, compute_intervals(evs, s1.compressions_require), card)
    assert all(card[f.protocol_line_id].text == f.quoted_line for f in fb)
    assert any(f.kind == "missed" and f.protocol_line_id == "L1" for f in fb)  # apartment
    assert any(f.kind == "late" and f.protocol_line_id in ("L5", "L12") for f in fb)  # recognition 1:52


def test_voice_debrief_reads_both_times_and_disclaimer(s1, card, make_event):
    evs = _events(make_event)
    iv = compute_intervals(evs, s1.compressions_require)
    text = voice_debrief(iv, build_feedback(s1, evs, iv, card))
    assert "1:52" in text and "2:31" in text and NOT_A_PROTOCOL in text
    assert len(text.split()) < 70  # under about 25 seconds spoken


def test_fast_call_is_met_and_llm_events_earn_nothing(s1, card, make_event):
    from under150.domain.models import Detector, ProtocolEvent

    evs = [
        make_event(k, t)
        for k, t in [
            ("asked_address", 2),
            ("asked_address", 6),
            ("asked_apartment", 9),
            ("asked_conscious", 15),
            ("asked_breathing_normally", 20),
            ("recognized_arrest", 30),
            ("instructed_floor", 40),
            ("instructed_hands", 50),
            ("instructed_push", 60),
        ]
    ]
    iv = compute_intervals(evs, s1.compressions_require)
    fb = build_feedback(s1, evs, iv, card)
    assert [f.kind for f in fb] == ["met", "met"]
    llm = [ProtocolEvent(type=e.type, t_ms=e.t_ms, utterance=e.utterance, detector=Detector.LLM) for e in evs]
    fb2 = build_feedback(s1, llm, iv, card)
    assert sum(f.kind == "missed" for f in fb2) >= 5


def test_pack_debrief_cites_its_own_card(make_event):
    from under150.domain.protocol import card_path, load_card
    from under150.domain.scenario import load_scenario

    s = load_scenario("ch1_cant_speak_diner")
    pack = load_card(card_path("choking"))
    fb = build_feedback(s, [make_event("asked_address", 3)], compute_intervals([], []), pack)
    assert fb and all(
        f.protocol_line_id.startswith("CH") and pack[f.protocol_line_id].text == f.quoted_line for f in fb
    )
    text = voice_debrief(compute_intervals([], []), fb, timed=False)
    assert "Recognition" not in text and NOT_A_PROTOCOL in text


def test_pack_steps_not_heard_are_honest_misses(make_event):
    # Issue #15: pack events have rules now, so an unheard step is a miss, said as "I didn't hear".
    from under150.domain.models import Intervals
    from under150.domain.protocol import card_path, load_card
    from under150.domain.scenario import load_scenario

    ch1 = load_scenario("ch1_cant_speak_diner")
    fb = build_feedback(ch1, [make_event("asked_address", 2)], Intervals(), load_card(card_path("choking")))
    back = next(f for f in fb if f.protocol_line_id == "CH4")
    assert back.kind == "missed" and back.message.startswith("I didn't hear") and back.evidence_t_ms is None
    text = voice_debrief(Intervals(), fb, timed=False)
    assert "I didn't hear" in text and NOT_A_PROTOCOL in text and len(text.split()) < 70


def test_messages_quote_the_trainee_briefly(s1, card, make_event):
    evs = [
        make_event(
            "recognized_arrest", 112, "Okay, that's not normal breathing, this is cardiac arrest and we start now."
        )
    ]
    fb = build_feedback(s1, evs, compute_intervals(evs, s1.compressions_require), card)
    rec = next(f for f in fb if f.kind == "late" and "called it" in f.message)
    # The quote is the part that earned the credit (QA Dec 15), still short, in the trainee's words. Since D37 that
    # is the clause naming the arrest; "not normal breathing" alone earns nothing.
    assert (
        "\u201cthis is cardiac arrest and we start now\u201d" in rec.message and "22 seconds past 1:30" in rec.message
    )


def test_pack_note_when_the_trainee_takes_the_first_answer(make_event):
    from under150.domain.models import Intervals
    from under150.domain.protocol import card_path, load_card
    from under150.domain.scenario import load_scenario

    st1, card = load_scenario("st1_woke_up_this_way"), load_card(card_path("stroke"))
    once = [make_event("asked_last_known_well", 40, "When was he last normal?")]
    notes = [f for f in build_feedback(st1, once, Intervals(), card) if f.kind == "note"]
    assert [n.protocol_line_id for n in notes] == ["ST6"] and notes[0].evidence_t_ms == 40_000
    twice = once + [make_event("asked_last_known_well", 48, "Before he went to bed?")]
    assert not [f for f in build_feedback(st1, twice, Intervals(), card) if f.kind == "note"]


def test_pack_checklist_lists_met_steps_with_the_call_moment(make_event):
    from under150.domain.models import Intervals
    from under150.domain.protocol import card_path, load_card
    from under150.domain.scenario import load_scenario

    ch1 = load_scenario("ch1_cant_speak_diner")
    fb = build_feedback(
        ch1, [make_event("asked_address", 2, "What's the address?")], Intervals(), load_card(card_path("choking"))
    )
    assert [f.protocol_line_id for f in fb] == ["CH1", "CH2", "CH3", "CH4", "CH5", "CH6"]  # card order
    assert fb[0].kind == "met" and fb[0].evidence_t_ms == 2000 and fb[0].evidence_text == "What's the address?"


def test_voice_debrief_says_a_missed_time_plainly():
    from under150.domain.models import Intervals

    text = voice_debrief(Intervals(), [])
    assert "You didn't recognize the arrest. The practice line is 1:30." in text
    assert "The instructions weren't all given. The practice line is 2:30." in text
    assert " at not reached" not in text


@pytest.mark.parametrize(
    "rec, comp, said",
    [
        (
            54_000,
            140_000,
            [
                "You recognized the arrest at 0:54, 36 seconds inside the 1:30 practice line.",
                "All the instructions were in by 2:20, 10 seconds inside the 2:30 practice line.",
            ],
        ),
        (
            91_000,
            151_000,
            [
                "You recognized the arrest at 1:31, 1 second past the 1:30 practice line.",
                "All the instructions were in by 2:31, 1 second past the 2:30 practice line.",
            ],
        ),
        (90_000, 150_000, ["You recognized the arrest at 1:30, right on the 1:30 practice line."]),
    ],
)
def test_voice_debrief_reads_like_a_trainer(rec, comp, said):
    from under150.domain.models import Intervals

    text = voice_debrief(Intervals(recognition_ms=rec, first_compression_ms=comp), [])
    assert text.startswith("Scenario over. You recognized") and all(s in text for s in said)
    assert "practice target" not in text and "Required instructions complete at" not in text


def test_instruction_completion_ignores_earlier_push_and_later_count_prompt(s1, card, make_event):
    # Out-of-order instructions: the first push is early; the last required
    # instruction and a later count prompt are different events.
    events = [
        make_event("instructed_push", 130),
        make_event("instructed_floor", 140),
        make_event("instructed_hands", 147),
        make_event("instructed_count", 152),
    ]
    iv = compute_intervals(events, s1.compressions_require)
    feedback = build_feedback(s1, events, iv, card)
    assert iv.first_compression_ms == 147_000
    assert "All the instructions were in by 2:27, 3 seconds inside" in voice_debrief(iv, feedback)
    assert any("Recognition inferred from an instruction at 2:10" in f.message for f in feedback)
    assert any("Required instructions complete at 2:27" in f.message for f in feedback)
    assert "2:32" not in voice_debrief(iv, feedback)


def test_missing_instruction_is_not_observed_compression(s1, card, make_event):
    events = [
        make_event("instructed_push", 130),
        make_event("instructed_hands", 147),
        make_event("instructed_count", 152),
    ]
    iv = compute_intervals(events, s1.compressions_require)
    feedback = build_feedback(s1, events, iv, card)
    assert iv.first_compression_ms is None
    spoken = voice_debrief(iv, feedback)
    assert "The instructions weren't all given." in spoken
    assert "Compressions never started" not in spoken


def test_clock_items_speak_like_a_trainer_and_say_what_to_do(s1, card, make_event):
    """#20 unslop: no system words ("detect", "review"), and a late or missing 2:30 says the next move."""
    evs = _events(make_event)  # last instruction at 2:31: late
    late = next(
        f
        for f in build_feedback(s1, evs, compute_intervals(evs, s1.compressions_require), card)
        if f.kind == "late" and "Required instructions" in f.message
    )
    assert "Review" not in late.message and "hands and push" in late.message
    evs = evs[:-1]  # push never heard: missing
    fb = build_feedback(s1, evs, compute_intervals(evs, s1.compressions_require), card)
    assert all("detect" not in f.message for f in fb)
    assert any(f.kind == "missed" and "2:30" in f.message and "every required instruction" in f.message for f in fb)
