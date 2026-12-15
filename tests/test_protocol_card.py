"""Green now: the default protocol card is the trust anchor for citations."""

import pytest

from under150.domain.models import PACK_EVENTS, EventType
from under150.domain.protocol import lines_for_event, parse_card


def test_card_covers_every_scored_event(card):
    covered = {ln.event for ln in card.values()}
    for e in (
        "asked_address",
        "asked_conscious",
        "asked_breathing_normally",
        "recognized_arrest",
        "instructed_floor",
        "instructed_hands",
        "instructed_push",
    ):
        assert e in covered, e
    assert all(e.value in covered for e in EventType if e.value.startswith("instructed_") and e not in PACK_EVENTS)


def test_every_line_has_a_source(card):
    assert all(ln.source for ln in card.values())


def test_aha_targets_line(card):
    assert "90 seconds" in card["L12"].text and "150 seconds" in card["L12"].text


def test_lookup(card):
    assert [ln.line_id for ln in lines_for_event(card, "instructed_floor")] == ["L7"]


def test_uploaded_card_with_duplicate_ids_is_rejected():
    with pytest.raises(ValueError):
        parse_card("line_id,step,text,event,source\nL1,a,b,,x\nL1,c,d,,y\n")
