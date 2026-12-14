"""Green now: scenario packs (DECISIONS D11) load, cite their own card, and stay inside the Safety Law."""
import re

import pytest

from under150.domain import safety
from under150.domain.models import PACK_EVENTS, SCORED_EVENTS, CallType, Scenario
from under150.domain.protocol import card_path, load_card
from under150.domain.scenario import SCENARIOS, load_scenario

ALL = sorted(p.stem for p in SCENARIOS.glob("*.json"))
PACKS = [i for i in ALL if load_scenario(i).call_type is not CallType.CARDIAC_ARREST]
BANNED = re.compile(r"\b(certified|certification|AHA[- ]approved|endorsed|guarantee|lifesaving)\b", re.I)


def test_every_call_type_has_a_card_and_two_scenarios():
    for ct in CallType:
        assert card_path(ct.value).exists(), ct
        assert sum(load_scenario(i).call_type is ct for i in ALL) >= 2, ct


@pytest.mark.parametrize("sid", PACKS)
def test_pack_checklist_is_on_its_own_card(sid):
    s = load_scenario(sid)
    covered = {ln.event for ln in load_card(card_path(s.call_type.value)).values()}
    missing = [e.value for e in s.required_events if e.value not in covered]
    assert not missing, missing


@pytest.mark.parametrize("sid", ALL)
def test_fact_lines_pass_the_caller_guards(sid):
    for f in load_scenario(sid).facts:
        assert safety.caller_line_violation(f.text) is None, f.text
        assert not BANNED.search(f.text), f.text


@pytest.mark.parametrize("sid", ALL)
def test_scenarios_are_adult_and_synthetic(sid):
    s = load_scenario(sid)
    assert s.synthetic and s.content_note
    assert s.patient is None or s.patient.age >= 18


def test_every_pack_line_has_a_source_and_unique_prefix():
    for ct in CallType:
        card = load_card(card_path(ct.value))
        assert all(ln.source for ln in card.values())
        if ct is not CallType.CARDIAC_ARREST:
            assert len({lid.rstrip("0123456789") for lid in card}) == 1, ct


def test_pack_events_are_not_scored_yet():
    # D11: a pack event gets scored credit only after it has detector rules and labelled eval turns.
    assert not (PACK_EVENTS & SCORED_EVENTS)


def test_pack_scenario_needs_a_checklist():
    with pytest.raises(ValueError):
        Scenario(id="x", title="x", call_type="choking", caller={"name": "A", "relation": "b", "voice_env": "V",
                 "start_panic": 1}, facts=[], traps=[], synthetic=True, content_note="n")


@pytest.mark.parametrize("sid", ALL)
def test_every_scenario_can_start_a_session(sid):
    from under150.domain.scenario import initial_state
    s = load_scenario(sid)
    st = initial_state(s)
    assert st.patient_position == (s.patient.position if s.patient else None)


def test_no_real_chicago_streets():
    # Safety Law rule 6: addresses are fictional. These are real Chicago streets the first draft used.
    real = re.compile(r"\b(kedzie|cermak|pulaski|halsted|ashland|western|michigan avenue)\b", re.I)
    for sid in ALL:
        assert not real.search(SCENARIOS.joinpath(f"{sid}.json").read_text()), sid
