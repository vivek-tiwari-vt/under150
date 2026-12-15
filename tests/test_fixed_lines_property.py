"""Property: no fixed line the caller can add ever fails the final whole-turn guard (D31).

Seeded random walks drive trainee turns through every scenario with the scripted caller (no LLM). Before each
reply, in that exact state, every fixed line the caller could add is checked the way caller_reply's final check
sees it: [earlier caller lines this turn, the filler or the opener, the line]. Candidates: every filler for her
panic, the scripted line under many rng draws (facts released this turn, holding, acting, following, nothing new,
counting; also the repeat swap, which speaks the same scripted line), and every fallback line. A failure would be
voiced to the trainee and then stored as a fallback nobody heard, so it is a bug in the data or the line choice."""

import asyncio
import dataclasses
from random import Random

from under150 import config
from under150.adapters.llm.caller import TIRED_AFTER, caller_reply
from under150.domain import caller_script as cs
from under150.domain.authoring import EXAMPLES
from under150.domain.caller_script import count_start, scripted_line
from under150.domain.protocol import load_card
from under150.domain.scenario import SCENARIOS, initial_state, load_scenario
from under150.domain.session import FALLBACK_LINES, CallSession

SEED, WALKS, MAX_TURNS, DRAWS = 1215, 16, 30, 24
TURNS = sorted({text for _, text in EXAMPLES.values()}) + [
    "Okay.",
    "Stay on the line with me.",
    "Help is on the way, you're doing great.",
    "Tell me exactly what happened.",
    "Can you get closer to him?",
    "Keep going, push hard and fast.",
    "I'm sorry, say that again?",
    "Is anyone else there with you?",
]


def _candidates(ses: CallSession, a) -> set[str]:
    st = ses.state
    lines = set(FALLBACK_LINES)
    for i in range(DRAWS):
        lines.add(
            scripted_line(
                a.released_facts,
                a.panic or 0,
                a.compressing,
                Random(i),
                st.compress_turns >= TIRED_AFTER,
                a.commanded,
                ses.scenario.call_type.value,
                a.instructed,
                count_start(st.compress_turns),
                a.holding,
                "",
            )
        )
    return lines


def _walk(sid: str, rng: Random, settings, stats: dict, bad: list, planted: str = "") -> None:
    s = load_scenario(sid)
    ses = CallSession(scenario=s, card=load_card(), state=initial_state(s), seed=f"walk:{sid}:{rng.random()}")
    ses.repeat_caller = rng.random() < 0.5  # a known trainee called back: the first turn opens with REPEAT_OPENERS
    t = 0
    for _ in range(MAX_TURNS):
        t += rng.randint(1500, 9000)
        a = ses.on_prompt(rng.choice(TURNS), t)
        if a.kind != "speak" or a.say:
            if a.kind == "end":
                return
            continue
        heads = (
            cs.REPEAT_OPENERS if a.opener in cs.REPEAT_OPENERS else [a.opener] if a.opener else cs._FILLER[a.panic or 0]
        )
        lines = _candidates(ses, a) | ({planted} if planted else set())
        stats["states"] += 1
        stats["released"] += bool(a.released_facts)
        stats["compressing"] += a.compressing
        stats["opener"] += bool(a.opener)
        stats["facts"] |= {(sid, f) for f in a.released_facts}
        before = len(ses.guard_log)
        for head in heads:
            for line in lines:
                stats["checks"] += 1
                stats["lines"].add(line)
                if reason := ses.guard(" ".join([*ses.caller_turn(), head, line]), t):
                    bad.append((sid, t, reason, head, line))
        del ses.guard_log[before:]  # the probes are not part of the call

        async def reply():
            async for _ in caller_reply(ses, a, t, settings, guard_log=None):
                pass

        asyncio.run(reply())  # the real scripted reply moves the call on


def test_no_fixed_caller_line_fails_the_final_guard_in_any_reached_state():
    settings = dataclasses.replace(config.load(), llm_api_key="", caller_model_id="")
    rng, stats, bad = Random(SEED), _stats(), []
    ids = sorted(f.stem for f in SCENARIOS.glob("*.json"))
    for sid in ids:
        for _ in range(WALKS):
            _walk(sid, rng, settings, stats, bad)
    total_facts = sum(len(load_scenario(i).facts) for i in ids)
    print(
        f"\nscenarios={len(ids)} walks={len(ids) * WALKS} states={stats['states']} checks={stats['checks']} "
        f"distinct_lines={len(stats['lines'])} states_releasing={stats['released']} "
        f"compressing={stats['compressing']} opener={stats['opener']} facts_released={len(stats['facts'])}/{total_facts}"
    )
    # coverage floor, so a change to the walk cannot quietly test less (Dec 15: 7653 states, 752 lines, 120/120)
    assert stats["states"] > 6000 and len(stats["lines"]) > 600 and len(stats["facts"]) == total_facts
    assert stats["compressing"] > 100 and stats["opener"] > 0
    assert bad == [], bad[:10]


def _stats() -> dict:
    return {"states": 0, "checks": 0, "lines": set(), "released": 0, "compressing": 0, "opener": 0, "facts": set()}


def test_the_probe_catches_a_line_that_would_fail():
    """The property is only worth its pass if it can fail: a planted line with dispatcher jargon is caught."""
    settings = dataclasses.replace(config.load(), llm_api_key="", caller_model_id="")
    bad: list = []
    _walk("s1_gasping_bed", Random(SEED), settings, _stats(), bad, planted="Should I start CPR on him?")
    assert bad and {b[2] for b in bad} == {"jargon"}
