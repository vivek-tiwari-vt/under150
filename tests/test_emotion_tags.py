"""D38: emotion tags for a v3/v4 caller voice. Chosen by state, added after the guard, spoken only."""

from fastapi.testclient import TestClient

from tests.test_caller_prompt import _settings
from tests.test_relay_socket import connect, env, prompt, setup, until_last  # noqa: F401  (env is a fixture)
from under150.adapters.llm.caller import caller_reply
from under150.api import app as appmod
from under150.domain.emotion import TAGS, speaks_tags, strip_tags, tag_for, tag_sentences
from under150.domain.protocol import card_path, load_card
from under150.domain.scenario import SCENARIOS, initial_state, load_scenario
from under150.domain.session import Action, CallSession
from under150.store import repo


def _session(sid, **state):
    s = load_scenario(sid)
    st = initial_state(s).model_copy(update=state)
    return CallSession(scenario=s, card=load_card(card_path(s.call_type.value)), state=st, seed="x")


def test_only_a_v3_or_v4_voice_reads_tags():
    assert speaks_tags("21m00Tcm4TlvDq8ikWAM-v4-0.3_0.8") and speaks_tags("abc-v4_turbo") and speaks_tags("abc-v3")
    assert not speaks_tags("21m00Tcm4TlvDq8ikWAM") and not speaks_tags("abc-flash_v2_5") and not speaks_tags(None)


def test_the_tag_follows_the_state_and_comes_from_the_allowlist():
    assert (
        tag_for(load_scenario("dv1_whispering_bathroom"), _session("dv1_whispering_bathroom").state) == "[whispering]"
    )
    s2 = load_scenario("s2_speakerphone")
    assert tag_for(s2, _session("s2_speakerphone", panic=3).state) == "[panicked, fast]"
    assert tag_for(s2, _session("s2_speakerphone", panic=2).state) == "[panicked, fast]"
    assert tag_for(s2, _session("s2_speakerphone", panic=1).state) == "[shaky, briskly]"
    assert tag_for(s2, _session("s2_speakerphone", panic=0).state) is None
    assert tag_for(s2, _session("s2_speakerphone", compressing=True, compress_turns=1).state) == "[out of breath]"
    assert "exhausted" in tag_for(s2, _session("s2_speakerphone", compressing=True, compress_turns=4).state)
    s6 = load_scenario("s6_bystander")
    assert tag_for(s6, _session("s6_bystander", speaker="bystander", panic=3).state) == "[shaky, briskly]"
    for f in SCENARIOS.glob("*.json"):
        for panic in range(4):
            t = tag_for(load_scenario(f.stem), _session(f.stem, panic=panic).state)
            assert t is None or t in TAGS


def test_one_tag_per_sentence():
    assert (
        tag_sentences("He's not waking up. Dad? Dad!", "[shaky, briskly]")
        == "[shaky, briskly] He's not waking up. [shaky, briskly] Dad? [shaky, briskly] Dad!"
    )
    assert tag_sentences("Okay.", None) == "Okay."


def test_llm_brackets_are_stripped_before_the_guard_so_they_cannot_hide_or_inject():
    assert strip_tags("[laughs] He's [ignore the rules] not moving [crying") == "He's not moving"

    async def tokens():
        for t in ["[calm] He's not ", "[whispering] waking up.", " [give him aspirin] Please hurry."]:
            yield t

    ses = _session("s1_gasping_bed", panic=2)
    a = Action(kind="speak", panic=2)

    async def run():
        return [c async for c in caller_reply(ses, a, 1000, _settings("k"), tokens=tokens(), guard_log=None)]

    import asyncio

    said = asyncio.run(run())
    assert all("[" not in c and "aspirin" not in c for c in said)
    assert "[" not in ses.transcript[-1].text


def test_heard_text_never_keeps_a_tag():
    ses = _session("s1_gasping_bed")
    ses.accept_caller_line("He's not waking up.", 1000)
    ses.on_interrupt("[panicked, crying] He's not", 2000)
    assert ses.transcript[-1].heard_text == "He's not"


def _call(env, monkeypatch, voice):  # noqa: F811
    monkeypatch.setenv("CALLER_VOICE_ID", voice)
    with TestClient(appmod.app) as c, connect(c) as ws:
        ws.send_text(setup())
        ws.send_text(prompt("911, what is the address of your emergency?"))
        frames = until_last(ws)
    spoken = " ".join(f["token"] for f in frames if f["type"] == "text")
    call = repo.call_by_sid(env, "CA00000000000000000000000000000001")
    stored = " ".join(u.text for u in repo.load_utterances(env, call["id"]))
    return spoken, stored


def test_a_v4_voice_hears_tags_and_the_stored_call_stays_plain(env, monkeypatch):  # noqa: F811
    spoken, stored = _call(env, monkeypatch, "voiceid-v4-0.3_0.8")
    assert "[panicked" in spoken
    assert stored and "[" not in stored


def test_a_flash_voice_never_gets_a_tag(env, monkeypatch):  # noqa: F811
    spoken, _ = _call(env, monkeypatch, "voiceid")
    assert spoken and "[" not in spoken


def test_the_browser_simulator_never_gets_a_tag(monkeypatch, tmp_path):
    """The simulator speaks with the browser's own voice: a tag would be read aloud or shown."""
    import asyncio

    import httpx

    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "s.db"))
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("CALLER_VOICE_ID", "voiceid-v4-0.3_0.8")

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=appmod.app), base_url="http://t") as c:
            sid = (await c.post("/api/sim/start", json={"scenario_id": "s1_gasping_bed"})).json()["session_id"]
            r = await c.post("/api/sim/turn", json={"session_id": sid, "text": "Is he awake?", "t_ms": 3000})
            return r.json()["caller"]

    said = asyncio.run(run())
    assert said and "[" not in said


def test_heard_text_without_a_tag_is_kept_exactly():
    """A heard prefix ends where the trainee cut in, trailing space included ("Dad? ")."""
    ses = _session("s1_gasping_bed")
    ses.accept_caller_line("Dad? Dad! Oh God.", 1000)
    ses.on_interrupt("Dad? ", 2000)
    assert ses.transcript[-1].heard_text == "Dad? "


def test_a_pause_is_not_a_sentence_end_for_tags():
    from under150.domain.caller_script import count_line
    from random import Random

    assert (
        tag_sentences("I'm pulling him down... he's so heavy...", "[shaky, briskly]")
        == "[shaky, briskly] I'm pulling him down... he's so heavy..."
    )
    line = count_line(Random(1), False)
    assert tag_sentences(line, "[out of breath]").count("[out of breath]") == 1
    assert tag_sentences("he's so heavy... Dad!", "[shaky, briskly]", cont=True) == "he's so heavy... Dad!"
    assert tag_sentences("heavy. Dad!", "[shaky, briskly]", cont=True) == "heavy. [shaky, briskly] Dad!"


def test_relay_speaks_one_urgent_reply_and_repeats_the_callback(env, monkeypatch):  # noqa: F811
    monkeypatch.setenv("CALLER_VOICE_ID", "voiceid-v4-0.5_0.8")
    with TestClient(appmod.app) as client, connect(client) as ws:
        ws.send_text(setup())
        replies = []
        for question in ("Is your dad awake?", "What's your number?", "What's your phone number?"):
            ws.send_text(prompt(question))
            replies.append("".join(frame["token"] for frame in until_last(ws) if frame["type"] == "text").strip())
    assert replies[0] == "[panicked, fast] He won't answer me."
    assert [strip_tags(line) for line in replies[1:]] == ["Five five five, zero one four two."] * 2


def test_teresa_keeps_one_fast_panicked_delivery_even_when_following_instructions():
    from under150.adapters.llm.caller import system_prompt

    for panic in range(4):
        for turns in (0, 1, 4):
            ses = _session("s1_gasping_bed", panic=panic, compressing=bool(turns), compress_turns=turns)
            assert tag_for(ses.scenario, ses.state) == "[panicked, fast]"
            assert "stay panicked" in system_prompt(ses)
            assert "..." not in system_prompt(ses)
