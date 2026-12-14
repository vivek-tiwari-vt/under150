"""FastAPI routes only. Business logic lives in domain/. See docs/API_CONTRACT.md."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from under150.domain.safety import NOT_A_PROTOCOL
from under150.domain.scenario import SCENARIOS, load_scenario

app = FastAPI(title="Under150 training line")
WEB = Path(__file__).resolve().parents[3] / "web"


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True, "training_only": True, "note": NOT_A_PROTOCOL}


@app.post("/twiml/voice")
async def twiml_voice(request: Request) -> Response:
    """Twilio Voice URL. Validate X-Twilio-Signature, pick a scenario (memory or rotation),
    return adapters.twilio.twiml.scenario_twiml(...) with Parameters scenario_id, call_kind."""
    raise NotImplementedError("Phase 1: US1")


@app.post("/twiml/after")
async def twiml_after(request: Request) -> Response:
    """<Connect action> URL: runs when the relay session ends (HandoffData, SessionStatus).
    Return <Say> voice debrief then <Hangup/>. If the session ended for break_character, just hang up."""
    raise NotImplementedError("Phase 3: US6")


@app.websocket("/ws/relay")
async def relay(ws: WebSocket) -> None:
    """ConversationRelay socket. 1 validate handshake signature, 2 on setup: t0, load scenario,
    3 on prompt: safety check -> detect events -> scenario.step -> stream caller tokens,
    4 on interrupt: store heard_text, 5 on dtmf '*': end(reason='trainee_ended')."""
    raise NotImplementedError("Phase 1: US1, US3, US4, US5")


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    """Practice library cards. Never returns fact text: the caller hides it until the trainee asks."""
    out = []
    for f in sorted(SCENARIOS.glob("*.json")):
        s = load_scenario(f.stem)
        n = len(s.traps)
        out.append({"id": s.id, "title": s.title, "call_type": s.call_type.value,
                    "caller": {"name": s.caller.name, "relation": s.caller.relation}, "hidden_facts": len(s.facts),
                    "teaser": f"{n} trap{'s' if n != 1 else ''} on this call. The caller won't hand you the facts."})
    return out


@app.post("/api/ring-me")
async def ring_me(payload: dict) -> dict:
    """{to, access_code} -> places an outbound call. Access code + allowlist + rate limit."""
    raise NotImplementedError("Phase 3: US2")


@app.post("/api/sim/turn")
async def sim_turn(payload: dict) -> dict:
    """Browser simulator, same engine, no Twilio: {session_id, text, t_ms} -> {caller, events, clock}."""
    raise NotImplementedError("Phase 4: US9")


@app.get("/api/report/{call_id}")
async def report(call_id: str) -> dict:
    raise NotImplementedError("Phase 3: US6")


@app.post("/api/report/{call_id}/contest")
async def contest(call_id: str, payload: dict) -> dict:
    """Trainer marks a detected event wrong. Logged; becomes an eval case (red-first loop)."""
    raise NotImplementedError("Phase 4")


if WEB.exists():
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
