"""FastAPI routes only. Business logic lives in domain/. See docs/API_CONTRACT.md."""
from __future__ import annotations

import itertools
import logging
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from under150 import config
from under150.adapters.twilio import signature, twiml
from under150.domain.pick import pick_scenario
from under150.domain.safety import NOT_A_PROTOCOL

log = logging.getLogger("under150")
app = FastAPI(title="Under150 training line")
WEB = Path(__file__).resolve().parents[3] / "web"
CALL_KINDS = frozenset({"dial_in", "ring_me", "harness"})
_rotation = itertools.count()
XML = "text/xml"


def _public_url(settings: config.Settings, request: Request) -> str:
    """The URL Twilio signed: our public base plus the path and query Twilio called."""
    base = (settings.public_base_url or str(request.base_url)).rstrip("/")
    q = request.url.query
    return f"{base}{request.url.path}" + (f"?{q}" if q else "")


def _ws_url(settings: config.Settings) -> str:
    if settings.public_ws_url:
        return settings.public_ws_url
    return settings.public_base_url.rstrip("/").replace("https://", "wss://", 1) + "/ws/relay"


async def _signed_form(request: Request, settings: config.Settings) -> dict[str, str] | None:
    """Form params when X-Twilio-Signature is valid, else None. Bodies are never logged."""
    form = {k: str(v) for k, v in (await request.form()).items()}
    if signature.validate(settings.twilio_auth_token, _public_url(settings, request), form,
                          request.headers.get("X-Twilio-Signature")):
        return form
    log.warning("refused unsigned request to %s", request.url.path)
    return None


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True, "training_only": True, "note": NOT_A_PROTOCOL}


@app.post("/twiml/voice")
async def twiml_voice(request: Request) -> Response:
    """Twilio Voice URL. Validate X-Twilio-Signature, pick a scenario (memory or rotation),
    return adapters.twilio.twiml.scenario_twiml(...) with Parameters scenario_id, call_kind."""
    settings = config.load()
    if await _signed_form(request, settings) is None:
        return Response(status_code=403)
    kind = request.query_params.get("kind", "dial_in")
    params = {"scenario_id": pick_scenario(next(_rotation)),
              "call_kind": kind if kind in CALL_KINDS else "dial_in"}
    base = settings.public_base_url.rstrip("/")
    try:
        body = twiml.scenario_twiml(_ws_url(settings), f"{base}/twiml/after", params,
                                    voice=settings.caller_voice_id or None, tts_provider=settings.tts_provider,
                                    transcription_provider=settings.transcription_provider)
    except ValueError:
        log.error("PUBLIC_WS_URL or PUBLIC_BASE_URL is not a wss/https URL")
        body = twiml.say_and_hangup("The training line is not set up yet. Please try again later.")
    return Response(content=body, media_type=XML)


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
