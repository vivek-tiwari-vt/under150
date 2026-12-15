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
        Scenario(
            id="x",
            title="x",
            call_type="choking",
            caller={"name": "A", "relation": "b", "voice_env": "V", "start_panic": 1},
            facts=[],
            traps=[],
            synthetic=True,
            content_note="n",
        )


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


GOOD_CALLS = {
    "ch1_cant_speak_diner": "ch-good",
    "st1_woke_up_this_way": "st-good",
    "od1_roommate_gurgling": "od-good",
    "fi1_kitchen_fire_grandfather": "fi-good",
    "dv1_whispering_bathroom": "dv-good",
}


@pytest.mark.parametrize("sid", sorted(GOOD_CALLS))
def test_a_good_pack_call_unlocks_every_checklist_fact(sid):
    # Issue #15: the detector hears pack steps, so the state machine releases what the caller knows.
    import json
    from under150.domain.session import CallSession
    from under150.domain.scenario import initial_state

    case = next(
        c
        for c in map(json.loads, (SCENARIOS.parents[1] / "evals" / "seed_cases.jsonl").read_text().splitlines())
        if c["id"] == GOOD_CALLS[sid]
    )
    s = load_scenario(sid)
    sess = CallSession(scenario=s, card=load_card(card_path(s.call_type.value)), state=initial_state(s))
    for t in case["turns"]:
        assert sess.on_prompt(t["text"], t["t_s"] * 1000).kind == "speak"
    want = {f.id for f in s.facts if set(f.revealed_by) & set(s.required_events)}
    assert want <= sess.state.revealed, want - sess.state.revealed
    assert set(s.required_events) <= {e.type for e in sess.events}


@pytest.mark.parametrize("sid", ALL)
def test_after_names_real_facts(sid):
    s = load_scenario(sid)
    ids = {f.id for f in s.facts}
    assert all(set(f.after) <= ids - {f.id} for f in s.facts)


def test_echo_back_earns_no_checklist_credit():
    """An echo of the caller's last line asks nothing; a real question in the same turn still counts."""
    from under150.domain.detector import detect
    from under150.domain.models import EventType as E

    got = lambda text, caller="": {e.type for e in detect(text, 0, caller)}  # noqa: E731
    caller = "He has a knife, he's in the kitchen"
    assert got("Okay, so he has a knife.") == set()  # a plain statement asks nothing, caller line or not
    assert got("Okay, so he has a knife.", caller) == set()
    assert got("Okay, he has a knife. Is anyone hurt?", caller) == {E.ASKED_INJURIES}
    assert E.ASKED_WEAPONS in got("He has a knife? Any other weapons in the house?", caller)
    assert got("You're doing back blows, good.", "I'm hitting his back") == set()
    assert E.RECOGNIZED_ARREST not in got("Don't do compressions yet, wait for me.")
    assert E.RECOGNIZED_ARREST not in got("Still gurgling, okay. If he stops breathing we start CPR.")  # conditional
    assert E.INSTRUCTED_FLOOR not in got("We'll get her on the floor in a minute, first your number?")  # deferred
    assert E.INSTRUCTED_ABDOMINAL_THRUSTS not in got("I wouldn't do abdominal thrusts right now.")  # modal negation
    assert E.ASKED_CONSCIOUS in got("She's gasping, okay. Just tell me is she awake")  # embedded ask
    assert E.RECOGNIZED_ARREST not in got("If he stops breathing completely, we start CPR.")  # if, then a comma
    assert E.RECOGNIZED_ARREST not in got("Good. You're doing compressions, good.")  # acknowledgement
    assert E.INSTRUCTED_FLOOR not in got("Alright. We'll get him on the floor in a sec.")
    assert E.INSTRUCTED_FLOOR not in got("Okay, you got him onto the floor", "I got him onto the floor")  # cardiac echo
    assert E.INSTRUCTED_PUSH not in got("So you're pushing hard and fast, good", "I'm pushing hard")
    assert E.INSTRUCTED_PUSH in got("You push hard and fast, right in the middle")  # still an instruction
    assert E.ASKED_CALLBACK not in got("112 Quarry Road. I'll get your number in a minute.")


def test_session_passes_the_callers_last_line_to_the_detector():
    from under150.domain.models import EventType as E
    from under150.domain.scenario import initial_state
    from under150.domain.session import CallSession

    s = load_scenario("dv1_whispering_bathroom")
    sess = CallSession(scenario=s, card=load_card(card_path(s.call_type.value)), state=initial_state(s))
    sess.on_prompt("911, where is your emergency?", 1000)
    sess.accept_caller_line("He has a knife, he's in the kitchen.", 2000)
    sess.on_prompt("Okay, so he has a knife.", 3000)
    assert E.ASKED_WEAPONS not in {e.type for e in sess.events}
