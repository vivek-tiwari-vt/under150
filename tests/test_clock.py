"""Green now: the AHA clock is deterministic code (Law 2)."""

from under150.domain.clock import compute_intervals, fmt_mmss
from under150.domain.models import EventType


def test_research_walkthrough_times(make_event, s1):
    # Jordan: recognition at 1:52, first compression at 2:31 (research file section 3)
    evs = [
        make_event("recognized_arrest", 112),
        make_event("instructed_floor", 125),
        make_event("instructed_hands", 140),
        make_event("instructed_push", 151),
    ]
    iv = compute_intervals(evs, s1.compressions_require)
    assert (fmt_mmss(iv.recognition_ms), fmt_mmss(iv.first_compression_ms)) == ("1:52", "2:31")
    assert not iv.recognition_met and not iv.compression_met


def test_compression_needs_every_required_instruction(make_event, s1):
    evs = [make_event("recognized_arrest", 30), make_event("instructed_hands", 40), make_event("instructed_push", 45)]
    iv = compute_intervals(evs, s1.compressions_require)  # patient still on the bed
    assert iv.first_compression_ms is None


def test_cpr_instruction_counts_as_recognition(make_event):
    evs = [make_event("instructed_hands", 37), make_event("instructed_push", 43)]
    iv = compute_intervals(evs, [EventType.INSTRUCTED_HANDS, EventType.INSTRUCTED_PUSH])
    assert iv.recognition_ms == 37_000 and iv.first_compression_ms == 43_000
    assert iv.recognition_met and iv.compression_met


def test_targets_are_strict(make_event):
    evs = [make_event("recognized_arrest", 90), make_event("instructed_hands", 100), make_event("instructed_push", 150)]
    iv = compute_intervals(evs, [EventType.INSTRUCTED_HANDS, EventType.INSTRUCTED_PUSH])
    assert not iv.recognition_met and not iv.compression_met  # AHA: under 90 s, under 150 s


def test_floor_alone_is_not_recognition(make_event):
    iv = compute_intervals([make_event("instructed_floor", 20)], [EventType.INSTRUCTED_PUSH])
    assert iv.recognition_ms is None
    assert fmt_mmss(None) == "not reached"
