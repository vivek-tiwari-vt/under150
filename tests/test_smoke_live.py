"""scripts/smoke_live.py against the real app on a local port: every check passes on a good setup, a wrong
token fails the signed check, and the token never appears in the output."""
import importlib.util
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn

from under150.api import app as appmod

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "smoke_live.py"
PUBLIC = "https://line.example"   # what the server believes its public URL is; the TwiML wss url must use it
TOKEN = "smoke-token-do-not-print"


def _smoke():
    spec = importlib.util.spec_from_file_location("smoke_live", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def base(monkeypatch):
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
    monkeypatch.setenv("PUBLIC_BASE_URL", PUBLIC)
    monkeypatch.setenv("PUBLIC_WS_URL", "")
    monkeypatch.setenv("RING_ME_ACCESS_CODE", "the-code")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(appmod.app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(200):
        if server.started:
            break
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    t.join(5)


def test_every_check_passes_on_a_good_line(base, capsys):
    code = _smoke().main([base, "--public-url", PUBLIC])
    out = capsys.readouterr().out
    assert code == 0, out
    assert out.count("PASS") == 6 and "FAIL" not in out and TOKEN not in out


def test_a_wrong_token_fails_the_signed_check_and_exits_1(base, capsys, monkeypatch):
    smoke = _smoke()
    monkeypatch.setattr(smoke, "auth_token", lambda: "not-the-servers-token")
    code = smoke.main([base, "--public-url", PUBLIC])
    out = capsys.readouterr().out
    assert code == 1
    assert [ln.split()[0] for ln in out.splitlines() if "connects the relay" in ln] == ["FAIL"]
    assert "not-the-servers-token" not in out and TOKEN not in out


def test_a_line_that_is_down_fails_every_check_without_crashing(capsys):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]   # nothing listens here once the socket closes
    assert _smoke().main([f"http://127.0.0.1:{port}"]) == 1
    assert capsys.readouterr().out.count("FAIL") == 6
