"""US10 (nice): the next call targets the trainee's weakest cue."""

from under150.store.repo import connect, weakest_cue


def test_weakest_cue_after_two_missed_gasps(tmp_path):
    conn = connect(str(tmp_path / "t.db"))
    conn.execute("INSERT INTO trainees(id) VALUES ('t_abc')")
    for i in range(2):
        conn.execute("INSERT INTO calls(id, trainee_id, scenario_id) VALUES (?, 't_abc', 's1_gasping_bed')", (f"c{i}",))
        conn.execute("INSERT INTO feedback(call_id, kind, trap) VALUES (?, 'missed', 'agonal_breathing')", (f"c{i}",))
    assert weakest_cue(conn, "t_abc") == "agonal_breathing"


async def test_second_call_targets_the_most_missed_trap(monkeypatch, tmp_path):
    """Issue #14: a trainee who keeps missing the 'says he's breathing' trap gets a call that has it."""
    import httpx

    from under150.adapters.twilio.signature import compute_signature
    from under150.api import app as appmod
    from under150.domain.identity import trainee_id

    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "tok")
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://line.example")
    monkeypatch.setenv("SERVER_SALT", "pepper")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "m.db"))
    conn = appmod.db()
    tid = trainee_id("pepper", "+13125550100")
    conn.execute("INSERT INTO trainees(id) VALUES (?)", (tid,))
    for i in range(2):
        conn.execute(
            "INSERT INTO calls(id, trainee_id, scenario_id) VALUES (?, ?, 's3_says_breathing')", (f"m{i}", tid)
        )
        conn.execute(
            "INSERT INTO feedback(call_id, kind, trap) VALUES (?, 'missed', 'breathing_yes_but_agonal')", (f"m{i}",)
        )

    async def call(frm):
        params = {"CallSid": "CA" + frm[-4:], "From": frm, "To": "+13125550199"}
        url = "https://line.example/twiml/voice"
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=appmod.app), base_url="https://line.example"
        ) as c:
            r = await c.post(
                "/twiml/voice", data=params, headers={"X-Twilio-Signature": compute_signature("tok", url, params)}
            )
        return r.text.split('name="scenario_id" value="')[1].split('"')[0]

    assert {await call("+13125550100") for _ in range(3)} == {"s3_says_breathing"}
    assert len({await call("+13125550111") for _ in range(3)}) == 3  # a new trainee just rotates
    stored = conn.execute("SELECT trainee_id FROM calls WHERE call_sid = 'CA0100' LIMIT 1").fetchone()[0]
    assert stored == tid and "3125550100" not in stored
