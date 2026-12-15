"""Caller curveballs: deterministic state-machine paths (hard to calm, dropped call, bystander), seeded
eval cases, and the Safety Law in every new state."""

import json
import re
from pathlib import Path

import pytest

from under150.adapters.llm import caller
from under150.domain import safety
from under150.domain.caller_script import has_jargon
from under150.domain.protocol import card_path, load_card
from under150.domain.scenario import SCENARIOS, initial_state, load_scenario
from under150.domain.models import Speaker, Utterance
from under150.domain.session import CallSession, curveball_lines
from tests.test_caller_prompt import _settings

CASES = [
    json.loads(x)
    for x in (Path(__file__).parents[1] / "evals" / "curveball_cases.jsonl").read_text().splitlines()
    if x.strip()
]
ALL = sorted(p.stem for p in SCENARIOS.glob("*.json"))
BANNED = re.compile(r"\b(certified|certification|AHA[- ]approved|endorsed|guarantee|lifesaving)\b", re.I)


def _ses(sid):
    s = load_scenario(sid)
    return CallSession(scenario=s, card=load_card(card_path(s.call_type.value)), state=initial_state(s), seed="cb")


def test_three_curveball_variants_exist():
    kinds = {load_scenario(i).curveball.kind for i in ALL if load_scenario(i).curveball}
    assert kinds == {"hard_to_calm", "dropped_call", "bystander"}


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_seeded_curveball_case(case):
    ses = _ses(case["scenario"])
    fixed = curveball_lines(ses.scenario)
    for turn in case["turns"]:
        before = len(ses.events)
        a = ses.on_prompt(turn["text"], turn["t_s"] * 1000)
        want = turn["expect"]
        assert a.kind == "speak", turn
        if "say" in want:
            got = next((k for k, v in fixed.items() if v in (a.say, a.opener)), None)
            assert got == want["say"], turn
        if "panic" in want:
            assert ses.state.panic == want["panic"], turn
        if "speaker" in want:
            assert ses.state.speaker == want["speaker"], turn
        if "released" in want:
            ids = [f.id for f in ses.scenario.facts if f.text in a.released_facts]
            assert ids == want["released"], turn
        if "events" in want:
            assert [e.type.value for e in ses.events[before:]] == want["events"], turn
        if not a.say:  # caller_reply stores fixed lines itself
            ses.accept_caller_line((a.opener or "") + " Okay.", turn["t_s"] * 1000)


@pytest.mark.parametrize("sid", ["s5_dropped_call", "s6_bystander", "s4_hard_to_calm"])
def test_break_character_and_star_win_in_every_curveball_state(sid):
    case = next(c for c in CASES if c["scenario"] == sid)
    for n in range(len(case["turns"]) + 1):
        for exit_ in ("break", "star"):
            ses = _ses(sid)
            for turn in case["turns"][:n]:
                ses.on_prompt(turn["text"], turn["t_s"] * 1000)
            if exit_ == "break":
                a = ses.on_prompt("Is this a real emergency? Are you a bot?", 60_000)
                assert a.kind == "end" and a.say == safety.BREAK_CHARACTER
            else:
                assert ses.on_dtmf("*", 60_000).reason == "trainee_ended"


@pytest.mark.parametrize("sid", ALL)
def test_curveball_lines_pass_every_guard(sid):
    s = load_scenario(sid)
    facts = [f.text for f in s.facts]
    for line in curveball_lines(s).values():
        assert safety.caller_line_violation(line) is None, line
        assert safety.leaks_hidden_fact(line, facts) is None, (sid, line)
        assert not has_jargon(line) and not BANNED.search(line), line


async def test_fixed_curveball_line_is_the_whole_reply_and_handover_replaces_the_filler():
    ses = _ses("s5_dropped_call")
    for t, text in ((2_000, "What is the address?"), (9_000, "Is he awake?")):
        a = ses.on_prompt(text, t)
        [x async for x in caller.caller_reply(ses, a, t, _settings(""), guard_log=None)]
    a = ses.on_prompt("Is he breathing normally?", 15_000)
    out = [x async for x in caller.caller_reply(ses, a, 15_000, _settings("k"), guard_log=None)]
    assert out == [curveball_lines(ses.scenario)["dead_line"]]

    ses = _ses("s6_bystander")
    a = ses.on_prompt("What is the address?", 2_000)
    [x async for x in caller.caller_reply(ses, a, 2_000, _settings(""), guard_log=None)]
    a = ses.on_prompt("What apartment?", 9_000)
    out = [x async for x in caller.caller_reply(ses, a, 9_000, _settings(""), guard_log=None)]
    assert out[0] == curveball_lines(ses.scenario)["handover"] and "apartment 4d" in out[1].lower()
    assert "You are Ray, a neighbor" in caller.system_prompt(ses)


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_drill_replay_rebuilds_every_curveball_state(case):
    from under150.domain.drill import replay

    ses = _ses(case["scenario"])
    for turn in case["turns"]:
        a = ses.on_prompt(turn["text"], turn["t_s"] * 1000)
        line = a.say or ses.accept_caller_line((a.opener or "") + " Okay.", turn["t_s"] * 1000)
        if a.say:
            ses.transcript.append(
                Utterance(speaker=Speaker.SYSTEM if a.system else Speaker.CALLER, t_ms=turn["t_s"] * 1000, text=line)
            )
    again = replay(ses.scenario, ses.card, ses.transcript, seed="cb")
    assert again.events == ses.events and again.state == ses.state


def test_reveal_times_knows_the_neighbor_never_had_the_number():
    from under150.domain.scenario import reveal_times

    ses = _ses("s6_bystander")
    for t, text in ((2, "What is the address?"), (9, "What apartment?"), (15, "What number are you calling from?")):
        ses.on_prompt(text, t * 1000)
    assert reveal_times(ses.scenario, ses.events)["callback"] is None
    assert reveal_times(ses.scenario, ses.events)["apartment"] == 9_000


def test_the_reconnect_turn_is_heard_and_scored():
    ses = _ses("s5_dropped_call")
    for t, text in ((2, "What is the address?"), (9, "Is he awake?"), (15, "Is he breathing normally?")):
        ses.on_prompt(text, t * 1000)
    a = ses.on_prompt("This is cardiac arrest, we start CPR now.", 40_000)
    assert a.opener == curveball_lines(ses.scenario)["reconnect_redial"]
    assert [e.type.value for e in ses.events if e.t_ms == 40_000] == ["recognized_arrest"]


def test_a_question_between_two_commands_breaks_the_calm_streak():
    ses = _ses("s4_hard_to_calm")
    for t, text in (
        (2, "This is cardiac arrest. We start CPR now."),
        (9, "What is the address?"),
        (16, "Get him off the chair onto the floor."),
    ):
        ses.on_prompt(text, t * 1000)
    assert ses.state.panic == 3
    ses.on_prompt("Put the heel of your hand in the center of his chest.", 23_000)
    assert ses.state.panic == 2


def test_simulator_frames_show_the_drop_and_the_new_voice_and_the_phone_never_gets_a_curveball():
    from fastapi.testclient import TestClient
    from under150.api.app import PHONE_IDS, app

    c = TestClient(app)
    assert not {"s4_hard_to_calm", "s5_dropped_call", "s6_bystander"} & PHONE_IDS and "s1_gasping_bed" in PHONE_IDS
    sid = c.post("/api/sim/start", json={"scenario_id": "s5_dropped_call"}).json()["session_id"]
    turns = [
        c.post("/api/sim/turn", json={"session_id": sid, "text": x, "t_ms": t}).json()
        for t, x in ((2_000, "What is the address?"), (9_000, "Is he awake?"), (15_000, "Is he breathing?"))
    ]
    assert (
        turns[-1].get("system_line")
        and turns[-1]["caller"] == curveball_lines(load_scenario("s5_dropped_call"))["dead_line"]
    )
    sid = c.post("/api/sim/start", json={"scenario_id": "s6_bystander"}).json()["session_id"]
    turns = [
        c.post("/api/sim/turn", json={"session_id": sid, "text": x, "t_ms": t}).json()
        for t, x in ((2_000, "What is the address?"), (9_000, "What apartment?"))
    ]
    assert "caller_name" not in turns[0] and turns[1]["caller_name"] == "Ray"
