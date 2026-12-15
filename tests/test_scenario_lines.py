"""The scripted caller as a 911 trainer hears it (docs/SCENARIOS_REVIEW.md). Each test pins one line that was
wrong when all 16 scenarios were run through the simulator with no LLM key."""

import re
from random import Random

import pytest

from under150.domain.caller_script import scripted_line
from under150.domain.models import EventType
from under150.domain.protocol import load_card
from under150.domain.scenario import SCENARIOS, initial_state, load_scenario
from under150.domain.session import CallSession

ALL = sorted(p.stem for p in SCENARIOS.glob("*.json"))
SEEDS = range(12)
TYPES = ("cardiac_arrest", "choking", "overdose", "stroke", "structure_fire", "domestic_violence")
ASKS_FOR_ORDERS = re.compile(r"what do i do|tell me what to do|what next|what else", re.I)


@pytest.mark.parametrize("sid", ALL)
def test_no_fact_opens_with_an_acknowledgement(sid):
    """The filler already says "Okay": ch2 said "Got it. Okay, I've got my arms around her"."""
    for f in load_scenario(sid).facts:
        assert not re.match(r"(okay|ok|alright|got it|um)\b", f.text, re.I), (sid, f.id, f.text)


def test_after_an_instruction_she_does_it_instead_of_asking_what_to_do():
    """od1: "Get the naloxone and spray it in one nostril." got "Oh God. What do I do?"."""
    s = load_scenario("od1_roommate_gurgling")
    act = CallSession(scenario=s, card=load_card(), state=initial_state(s)).on_prompt(
        "Get the naloxone and spray it in one nostril.", 30_000
    )
    assert act.instructed
    for seed in SEEDS:
        for panic in range(4):
            for ct in TYPES:
                line = scripted_line([], panic, False, Random(seed), commanded=True, instructed=True, call_type=ct)
                assert not ASKS_FOR_ORDERS.search(line), (panic, ct, line)


def test_recognition_alone_is_not_an_instruction():
    s = load_scenario("s1_gasping_bed")
    act = CallSession(scenario=s, card=load_card(), state=initial_state(s)).on_prompt("This is cardiac arrest.", 30_000)
    assert act.commanded and not act.instructed


def test_she_never_claims_an_action_nobody_ordered():
    """ch1: "It came out! He's coughing" then, with no instruction, "I'm doing it. What else?"."""
    for seed in SEEDS:
        for panic in range(4):
            for ct in TYPES:
                for commanded in (False, True):
                    line = scripted_line([], panic, False, Random(seed), commanded=commanded, call_type=ct)
                    assert "doing it" not in line.lower(), (panic, ct, line)


def test_a_caller_hiding_from_someone_never_shouts_a_fact():
    """dv1 whispers from a locked bathroom; at panic 3 the repeat came out as "He's right out there!"."""
    s = load_scenario("dv1_whispering_bathroom")
    for f in s.facts:
        for seed in SEEDS:
            line = scripted_line([f.text], 3, False, Random(seed), call_type=s.call_type.value)
            assert "!" not in line, line


@pytest.mark.parametrize("sid", ALL)
def test_every_caller_can_give_a_callback_number(sid):
    """s2, s3, s4, od2, dv1 and st2 answered "What's your callback number?" with "What do I do? What do I do?"."""
    s = load_scenario(sid)
    assert any(EventType.ASKED_CALLBACK in f.revealed_by for f in s.facts), sid


def _asked_what_happened(text: str) -> bool:
    from under150.domain.detector import detect

    return any(e.type.value == "asked_what_happened" for e in detect(text, 0))


@pytest.mark.parametrize(
    "text",
    [
        "911, what's going on?",
        "911, what's your emergency?",
        "Tell me exactly what happened.",
        "What happened to him?",
        "What's the matter, what happened?",
        "Okay, what's on fire?",
        "What's burning?",
        "What's wrong?",
    ],
)
def test_the_opening_complaint_question_is_heard(text):
    assert _asked_what_happened(text), text


@pytest.mark.parametrize(
    "text",
    [
        "911, what is the address of your emergency?",
        "Is he breathing normally?",
        "Don't tell me what happened yet, what's the address?",
        "What happens next is the ambulance comes.",
        "911, what's the emergency address?",
    ],
)
def test_other_lines_are_not_the_opening_complaint(text):
    assert not _asked_what_happened(text), text


@pytest.mark.parametrize("sid", ALL)
def test_every_caller_says_what_happened_when_asked_first(sid):
    """'What's going on?' got only a plea on every call: no scenario had an opening complaint."""
    s = load_scenario(sid)
    act = CallSession(scenario=s, card=load_card(), state=initial_state(s)).on_prompt("911, what's going on?", 2000)
    assert act.released_facts, sid


def test_the_downplaying_roommate_says_she_is_just_tired():
    s = load_scenario("st2_says_just_tired")
    act = CallSession(scenario=s, card=load_card(), state=initial_state(s)).on_prompt("What's going on?", 2000)
    assert "just tired" in " ".join(act.released_facts)


def test_the_kitchen_fire_detail_answers_what_is_burning_not_a_second_address_ask():
    s = load_scenario("fi1_kitchen_fire_grandfather")
    sess = CallSession(scenario=s, card=load_card(), state=initial_state(s))
    sess.on_prompt("What's the address?", 2000)
    assert not any("stove" in f for f in sess.on_prompt("Say the address again?", 9000).released_facts)
    assert any("stove" in f for f in sess.on_prompt("What's burning?", 16000).released_facts)


def test_the_llm_caller_is_told_where_to_carry_the_count_on_from():
    from under150.adapters.llm.caller import system_prompt

    s = load_scenario("s3_says_breathing")
    sess = CallSession(scenario=s, card=load_card(), state=initial_state(s))
    for i, text in enumerate(["Put your hands in the center of his chest.", "Push hard and fast.", "Keep going."]):
        sess.on_prompt(text, 2000 + 5000 * i)
    assert sess.state.compressing and sess.state.compress_turns == 2
    assert "carry on from seven" in system_prompt(sess)


def _session(sid):
    s = load_scenario(sid)
    return CallSession(scenario=s, card=load_card(), state=initial_state(s))


@pytest.mark.parametrize(
    ("sid", "lines"),
    [
        (
            "dv1_whispering_bathroom",
            [
                "What's the address?",
                "What apartment?",
                "Are you safe to talk? Just say yes or no.",
                "Where is he right now?",
                "Does he have any weapons?",
                "Help is on the way. You're doing great.",
            ],
        ),
        (
            "st1_woke_up_this_way",
            [
                "What's the address?",
                "Ask him to smile. Does one side droop?",
                "Have him raise both arms. Does one drift down?",
                "Is his speech slurred?",
                "Help is on the way. You're doing great.",
            ],
        ),
    ],
)
def test_calm_specific_questions_and_reassurance_calm_a_caller_too(sid, lines):
    """dv1 and st1 stayed at panic 3 through a good call: only commands calmed anyone."""
    sess = _session(sid)
    start = sess.state.panic
    for i, text in enumerate(lines):
        sess.on_prompt(text, 2000 + 7000 * i)
    assert sess.state.panic < start, (sid, sess.state.panic)


def test_a_hedged_question_calms_nobody():
    sess = _session("dv1_whispering_bathroom")
    for i in range(4):
        sess.on_prompt("Um, maybe tell me the address, if you can?", 2000 + 7000 * i)
    assert sess.state.panic == 3


@pytest.mark.parametrize("sid", ["fi1_kitchen_fire_grandfather", "fi2_trapped_bedroom", "od1_roommate_gurgling"])
def test_fire_and_overdose_callers_do_not_go_from_full_panic_to_none_in_three_commands(sid):
    sess = _session(sid)
    assert sess.state.panic == 3 and sess.scenario.calm_needs >= 2
    for i, text in enumerate(
        ["Get out of the house now.", "Close the doors behind you.", "Stay out, don't go back in."]
        if sid.startswith("fi")
        else ["Get the naloxone kit.", "Spray it in one nostril.", "Put him on his side."]
    ):
        sess.on_prompt(text, 2000 + 7000 * i)
    assert sess.state.panic >= 2, (sid, sess.state.panic)


def test_the_same_plea_never_comes_twice_in_a_row():
    """'I'm here, I'm here!' came back verbatim on the next turn, from pools of three."""
    from under150.adapters.llm.caller import caller_reply
    from tests.test_caller_prompt import _settings
    from under150.domain.caller_script import _FILLER
    import asyncio

    fillers = {f for v in _FILLER.values() for f in v}

    async def run(seed):
        sess = _session("s2_speakerphone")
        sess.rng = lambda: Random(seed)  # noqa: E731
        said = []
        for i, text in enumerate(["Hello?", "Okay.", "Is she okay?", "Can you check on her?", "Okay.", "Hmm."]):
            a = sess.on_prompt(text, 2000 + 7000 * i)
            out = [x async for x in caller_reply(sess, a, 2000 + 7000 * i, _settings(), guard_log=None)]
            said.append(" ".join(x for x in out if x not in fillers))
        return said

    for seed in SEEDS:
        said = asyncio.run(run(seed))
        assert all(a != b for a, b in zip(said, said[1:])), (seed, said)


def test_stay_on_the_line_gets_an_acknowledgement_not_im_doing_it():
    """Web sweep: 'Okay, stay on the line with me.' got 'I'm doing it' with no instruction to do."""
    for sid in ("s1_gasping_bed", "dv1_whispering_bathroom", "fi2_trapped_bedroom"):
        sess = _session(sid)
        a = sess.on_prompt("Okay, stay on the line with me.", 2000)
        for seed in SEEDS:
            for panic in range(4):
                line = scripted_line(
                    a.released_facts,
                    panic,
                    False,
                    Random(seed),
                    commanded=a.commanded,
                    call_type=sess.scenario.call_type.value,
                    instructed=a.instructed,
                    holding=a.holding,
                )
                low = line.lower()
                assert "here" in low and "doing it" not in low and "trying" not in low, (sid, panic, line)


@pytest.mark.parametrize(
    ("sid", "line", "says"),
    [
        ("dv2_neighbor_through_wall", "Is anyone hurt?", "crying"),
        ("od2_parked_car", "Did he take anything?", "needle"),
        ("st1_woke_up_this_way", "What unit?", "house"),
    ],
)
def test_a_direct_question_gets_a_real_answer(sid, line, says):
    """These got a plea: no fact answered them."""
    sess = _session(sid)
    a = sess.on_prompt(line, 2000)
    assert any(says in f.lower() for f in a.released_facts), (sid, a.released_facts)


def test_where_is_he_right_now_is_a_position_question_on_a_cardiac_call():
    from under150.domain.detector import detect

    got = {e.type.value for e in detect("Where is he right now?", 0, "", "cardiac_arrest")}
    assert got == {"asked_position"}
    got = {e.type.value for e in detect("Where is he right now?", 0, "", "domestic_violence")}
    assert got == {"asked_suspect_location"}
    sess = _session("s1_gasping_bed")
    a = sess.on_prompt("Where is he right now?", 2000)
    assert any("bed" in f.lower() for f in a.released_facts)


def _events(sess):
    return [(e.type, e.t_ms) for e in sess.events]


def test_ch2_choking_gets_worse_on_its_own_when_nobody_handles_it():
    """She only got worse if the trainee asked again. Now she says so herself once enough time passes."""
    sess = _session("ch2_coughing_then_worse")
    worse_at = next(f.volunteer_at_ms for f in sess.scenario.facts if f.id == "worse")
    assert worse_at
    sess.on_prompt("What's the address?", 2000)
    early = sess.on_prompt("Okay.", worse_at - 1000)
    assert not any("can't cough" in f for f in early.released_facts)
    late = sess.on_prompt("Okay, I'm here.", worse_at + 1000)
    assert any("can't cough" in f for f in late.released_facts)
    late2 = sess.on_prompt("Okay.", worse_at + 8000)
    assert not any("can't cough" in f for f in late2.released_facts)


def test_ch2_does_not_get_worse_once_it_is_out():
    sess = _session("ch2_coughing_then_worse")
    worse_at = next(f.volunteer_at_ms for f in sess.scenario.facts if f.id == "worse")
    for i, t in enumerate(
        ["Give her five back blows.", "Now five abdominal thrusts.", "Keep alternating back blows and thrusts."]
    ):
        sess.on_prompt(t, 2000 + 5000 * i)
    assert "cleared" in sess.state.revealed
    a = sess.on_prompt("Okay.", worse_at + 1000)
    assert not a.released_facts


def test_the_volunteered_fact_changes_no_event():
    """Scoring is events only: a fact she volunteers adds none."""
    sess = _session("ch2_coughing_then_worse")
    worse_at = next(f.volunteer_at_ms for f in sess.scenario.facts if f.id == "worse")
    sess.on_prompt("Okay, I'm here.", worse_at + 1000)
    assert _events(sess) == []
