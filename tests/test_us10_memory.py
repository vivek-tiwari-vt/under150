"""US10 (nice): the next call targets the trainee's weakest cue."""
from under150.store.repo import connect, weakest_cue


def test_weakest_cue_after_two_missed_gasps(tmp_path):
    conn = connect(str(tmp_path / "t.db"))
    conn.execute("INSERT INTO trainees(id) VALUES ('t_abc')")
    for i in range(2):
        conn.execute("INSERT INTO calls(id, trainee_id, scenario_id) VALUES (?, 't_abc', 's1_gasping_bed')", (f"c{i}",))
        conn.execute("INSERT INTO feedback(call_id, kind, trap) VALUES (?, 'missed', 'agonal_breathing')", (f"c{i}",))
    assert weakest_cue(conn, "t_abc") == "agonal_breathing"
