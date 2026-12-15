"""The recording proxy closes its Twilio client however the response ends (audit, Dec 15)."""

import pytest

from under150.api import app as appmod
from under150.store import repo


class FakeVoice:
    instances: list["FakeVoice"] = []

    def __init__(self, *a, **k):
        self.closed = False
        FakeVoice.instances.append(self)

    async def recording_url(self, call_sid):
        return "https://api.twilio.com/2010-04-01/Accounts/AC1/Recordings/RE1.mp3"

    async def stream(self, url):
        yield b"abc"

    async def aclose(self):
        self.closed = True


@pytest.fixture
def call_with_recording(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "a.db"))
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "AC1")
    monkeypatch.setattr(appmod, "TwilioVoice", FakeVoice)
    FakeVoice.instances.clear()
    conn = appmod.db()
    cid = repo.create_call(conn, "s1_gasping_bed", "dial_in", None, "CA1")
    conn.execute("UPDATE calls SET end_reason = 'hangup' WHERE id = ?", (cid,))
    return cid


async def test_a_browser_that_leaves_before_the_first_byte_still_closes_the_client(call_with_recording):
    resp = await appmod.report_audio(call_with_recording)

    async def receive():
        return {"type": "http.disconnect"}

    async def send(message):
        raise OSError("browser went away")

    with pytest.raises(Exception):
        await resp({"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send)
    assert FakeVoice.instances[-1].closed


async def test_a_full_download_closes_it_too(call_with_recording):
    resp = await appmod.report_audio(call_with_recording)
    sent = []

    async def receive():
        return {"type": "http.request"}

    async def send(message):
        sent.append(message)

    await resp({"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send)
    assert any(m.get("body") == b"abc" for m in sent) and FakeVoice.instances[-1].closed
