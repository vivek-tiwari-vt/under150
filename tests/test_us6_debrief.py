"""US6: the debrief quotes the protocol line and the call moment for every item (Law 1)."""
from under150.domain.clock import compute_intervals
from under150.domain.debrief import build_feedback, voice_debrief
from under150.domain.safety import NOT_A_PROTOCOL


def _events(make_event):
    return [make_event("asked_address", 2, "911, what is the address?"),
            make_event("asked_breathing", 58, "Is he breathing?"),
            make_event("recognized_arrest", 112, "That's not normal breathing."),
            make_event("instructed_floor", 125), make_event("instructed_hands", 140), make_event("instructed_push", 151)]


def test_feedback_cites_card_and_flags_missed_apartment(s1, card, make_event):
    evs = _events(make_event)
    fb = build_feedback(s1, evs, compute_intervals(evs, s1.compressions_require), card)
    assert all(card[f.protocol_line_id].text == f.quoted_line for f in fb)
    assert any(f.kind == "missed" and f.protocol_line_id == "L1" for f in fb)       # apartment
    assert any(f.kind == "late" and f.protocol_line_id in ("L5", "L12") for f in fb)  # recognition 1:52


def test_voice_debrief_reads_both_times_and_disclaimer(s1, card, make_event):
    evs = _events(make_event)
    iv = compute_intervals(evs, s1.compressions_require)
    text = voice_debrief(iv, build_feedback(s1, evs, iv, card))
    assert "1:52" in text and "2:31" in text and NOT_A_PROTOCOL in text
    assert len(text.split()) < 70  # under about 25 seconds spoken
