"""Issue #10: every call is saved, raw phone numbers never are, and the report reads back."""

import re

import pytest

from under150.domain.clock import compute_intervals
from under150.domain.debrief import tagged_feedback
from under150.domain.identity import trainee_id
from under150.domain.models import Detector, EventType, ProtocolEvent
from under150.store import repo


def _call(conn, s1, card, make_event):
    tid = trainee_id("salt", "+13125550100")
    cid = repo.create_call(conn, "s1_gasping_bed", "dial_in", tid, "CA123")
    repo.save_utterance(conn, cid, "trainee", 2000, "911, what is the address?")
    repo.save_utterance(conn, cid, "caller", 3500, "It's 4120 North, please hurry, he's", heard_text="It's 4120 North")
    evs = [
        make_event("asked_address", 2, "911, what is the address?"),
        ProtocolEvent(
            type=EventType.RECOGNIZED_ARREST,
            t_ms=112_000,
            utterance="That's not normal breathing.",
            detector=Detector.RULE,
            rule_id="R_recognized_1",
        ),
        make_event("instructed_floor", 125),
        make_event("instructed_hands", 140),
        make_event("instructed_push", 151),
    ]
    repo.save_events(conn, cid, evs)
    iv = compute_intervals(evs, s1.compressions_require)
    repo.save_feedback(conn, cid, tagged_feedback(s1, evs, iv, card))
    repo.finish_call(conn, cid, iv, "trainee_ended")
    return cid, tid


def test_round_trip(tmp_path, s1, card, make_event):
    conn = repo.connect(str(tmp_path / "t.db"))
    cid, _ = _call(conn, s1, card, make_event)
    r = repo.load_report(conn, cid)
    assert r["intervals"] == {"recognition_ms": 112_000, "first_compression_ms": 151_000}
    assert r["timeline"][1]["heard_text"] == "It's 4120 North"
    assert r["events"][1]["rule_id"] == "R_recognized_1"
    assert all(card[f["protocol_line_id"]].text == f["quoted_line"] for f in r["feedback"])
    assert r["targets"]["first_compression_ms"] == 150_000 and r["training_only"]
    assert repo.call_by_sid(conn, "CA123")["id"] == cid
    assert repo.load_report(conn, "nope") is None


def test_report_id_is_random_16_chars():
    ids = {repo.new_call_id() for _ in range(200)}
    assert len(ids) == 200 and all(re.fullmatch(r"[A-Za-z0-9_-]{16}", i) for i in ids)


def test_phone_numbers_never_stored(tmp_path, s1, card, make_event):
    path = tmp_path / "t.db"
    conn = repo.connect(str(path))
    _call(conn, s1, card, make_event)
    conn.close()
    raw = (
        path.read_bytes() + (tmp_path / "t.db-wal").read_bytes()
        if (tmp_path / "t.db-wal").exists()
        else path.read_bytes()
    )
    assert b"3125550100" not in raw
    with pytest.raises(ValueError):
        repo.ensure_trainee(repo.connect(":memory:"), "+13125550100")


def test_feedback_keeps_the_trap(tmp_path, s1, card, make_event):
    conn = repo.connect(str(tmp_path / "t.db"))
    cid, tid = _call(conn, s1, card, make_event)
    traps = {r["trap"] for r in conn.execute("SELECT trap FROM feedback WHERE call_id = ?", (cid,))}
    assert {"missing_apartment", "address_withheld_first_ask"} <= traps


def test_contest_becomes_an_eval_case(tmp_path, s1, card, make_event):
    conn = repo.connect(str(tmp_path / "t.db"))
    cid, _ = _call(conn, s1, card, make_event)
    case = repo.save_contest(conn, cid, 1, "He said 'not normal', the rule is right but it was late")
    assert case["contested_event"] == "recognized_arrest"
    assert '"needs_label": true' in repo.contests_as_eval_cases(conn)[0]
    with pytest.raises(IndexError):
        repo.save_contest(conn, cid, 99, "x")
