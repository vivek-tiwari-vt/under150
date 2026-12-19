"""FastAPI routes only. Business logic lives in domain/. See docs/API_CONTRACT.md."""

from __future__ import annotations

import contextlib
import dataclasses
import functools
import hmac
import math
import itertools
import json
import logging
import secrets
import sqlite3
import time
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from under150 import config
from under150.adapters.llm.caller import aclose_clients, caller_reply
from under150.api import sim
from under150.adapters.twilio import relay as relay_frames, signature, twiml
from under150.adapters.twilio.access_token import voice_token
from under150.adapters.twilio.voice import TwilioVoice
from under150.domain.citations import apply_mapping, suggest_mapping
from under150.domain.clock import compute_intervals
from under150.domain.debrief import END_CUE, NOT_SCORED, _line, tagged_feedback, uncited, voice_debrief
from under150.domain.drill import Moment, achieves, drill_feedback, pick_moment, replay, upto
from under150.domain.identity import trainee_id
from under150.domain.models import (
    CallType,
    EventType,
    FeedbackItem,
    Intervals,
    ProtocolEvent,
    Scenario,
    Speaker,
    Utterance,
)
from under150.domain.ambience import cue_for
from under150.domain.emotion import speaks_tags, tag_for, tag_sentences
from under150.domain.pick import DEFAULT_ROTATION, pick_scenario
from under150.domain.protocol import card_path, load_card, parse_card
from under150.domain.safety import BREAK_CHARACTER, NOT_A_PROTOCOL, validate_ring_target
from under150.domain.scenario import SCENARIOS, initial_state, load_scenario, reveal_times
from under150.domain.session import CallSession
from under150.store import repo

log = logging.getLogger("under150")


@contextlib.asynccontextmanager
async def _lifespan(_app: FastAPI):
    """Startup: purge calls past RETENTION_DAYS (D27). A failed purge is logged, never fatal: the line stays up.
    Shutdown: close the shared LLM client (the SDK says garbage collection cannot await that)."""
    try:
        if gone := repo.purge(db(), config.load().retention_days, time.time()):
            log.info("retention purge: %s", gone)
    except repo.DB_ERRORS as e:
        log.warning("retention purge failed: %s", e)
    if warning := _salt_warning(config.load()):
        log.warning(warning)
    yield
    await aclose_clients()


def _salt_warning(settings: config.Settings) -> str | None:
    """The gate stores the access code hashed under SERVER_SALT; with none, a leaked db gives it to an offline guess."""
    if (settings.ring_me_access_code or settings.judge_access_code) and not settings.server_salt:
        return "SERVER_SALT is empty while an access code is set: set a long random salt before going live"
    return None


# No API explorer on a public line: it would hand anyone a form for every route.
app = FastAPI(title="Under150 training line", lifespan=_lifespan, docs_url=None, redoc_url=None, openapi_url=None)
SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),
    (b"referrer-policy", b"no-referrer"),  # report ids ride in page URLs
    (b"x-frame-options", b"DENY"),
    # Framing and plugins only: script/style/connect sources wait until the browser call is tested live (DECISIONS).
    (b"content-security-policy", b"frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'"),
]


class _SecurityHeaders:
    """Plain ASGI, not BaseHTTPMiddleware, so streamed sim turns and recordings keep their disconnect handling."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def with_headers(message) -> None:
            if message["type"] == "http.response.start":
                message["headers"] = [*message.get("headers", []), *SECURITY_HEADERS]
            await send(message)

        await self.app(scope, receive, with_headers)


app.add_middleware(_SecurityHeaders)
WEB = Path(__file__).resolve().parents[3] / "web"
CALL_KINDS = frozenset({"dial_in", "ring_me", "harness", "browser"})
_rotation = itertools.count()
XML = "text/xml"
RING_LIMIT, RING_WINDOW_S = 3, 600
# Dial-in needs no code, so the number itself is the open door: cap calls per caller and in total (D44).
DIAL_IN_PER_CALLER, DIAL_IN_TOTAL = 12, 40  # per 10 minutes
# Every limit below counts uses stored in SQLite (store/repo.py rate_hits), so a restart or a second worker on the
# same file sees them. Times are wall-clock seconds: a monotonic clock restarts with the host.
_now = time.time  # tests move the clock


def _key(key: str) -> str:
    """Keys hold the access code or a client IP: only their salted hash is written to disk."""
    salt = config.load().server_salt.encode()
    return hmac.new(salt, key.encode(), "sha256").hexdigest()[:32]


def _hits(key: str, now: float) -> list[float]:
    return repo.hits(db(), _key(key), now - RING_WINDOW_S)


def _hit(key: str, now: float) -> None:
    repo.add_hit(db(), _key(key), now, now - RING_WINDOW_S)


def _locked(key: str, now: float, limit: int) -> bool:
    """`limit` uses of `key` in the last 10 minutes already."""
    return len(_hits(key, now)) >= limit


def _rate_limited(key: str, now: float, limit: int = RING_LIMIT) -> bool:
    """`limit` per 10 minutes per key: 3 calls per access code (DECISIONS D10). Records the use when allowed."""
    if _locked(key, now, limit):
        return True
    _hit(key, now)
    return False


def _code_ok(settings: config.Settings, code: str, *, allow_judge: bool) -> bool:
    """Check the restricted code first so duplicate configuration cannot expose trainer data."""
    if settings.judge_access_code and hmac.compare_digest(code.encode(), settings.judge_access_code.encode()):
        return allow_judge
    return bool(settings.ring_me_access_code) and hmac.compare_digest(
        code.encode(), settings.ring_me_access_code.encode()
    )


# The access-code gate (D24), shared by Ring me, the browser-call token and the trainer view, so a guess on any
# of them counts on all: each client gets 3 free wrong codes per 10 minutes (the try after the third is still
# free), then waits 1, 2, 4... seconds (at most 30) after each further wrong code; across all clients, 100 wrong codes in 10 minutes closes the gate. A waiting or capped
# try is refused before the code is compared, so waiting is never a free guess.
CODE_FREE_TRIES, CODE_MAX_WAIT_S, CODE_GLOBAL_CAP = 3, 30, 100


def _code_wait(key: str, now: float) -> float:
    """Seconds this client must still wait before its next try."""
    q = _hits(key, now)
    if len(q) <= CODE_FREE_TRIES:
        return 0.0
    return max(0.0, q[-1] + min(2 ** (len(q) - CODE_FREE_TRIES - 1), CODE_MAX_WAIT_S) - now)


def _gate(
    settings: config.Settings, request: Request, code: object, *, allow_judge: bool = False
) -> JSONResponse | None:
    """None if `code` is the access code and this client may try now; else the 429 or 403 to return."""
    # shortcut: keyed by the socket's client IP; behind a tunnel every visitor shares one key, so a guesser there
    # makes others wait up to 30 s a try, and a script retrying on each opening can keep them out entirely.
    # Key on a forwarded IP from a trusted proxy if this goes past a demo.
    key, now = f"code:{request.client.host if request.client else '?'}", _now()
    if _locked("code:*", now, CODE_GLOBAL_CAP):
        return _bad("too many wrong codes on this server: try again in 10 minutes", 429)
    if wait := _code_wait(key, now):
        return JSONResponse(
            {"error": f"too many wrong codes: wait {math.ceil(wait)} s"},
            status_code=429,
            headers={"Retry-After": str(math.ceil(wait))},
        )
    if not _code_ok(settings, str(code or ""), allow_judge=allow_judge):
        _hit(key, now)
        _hit("code:*", now)
        return _bad("wrong access code", 403)
    return None


def _public_url(settings: config.Settings, request: Request) -> str:
    """The URL Twilio signed: our public base plus the path and query Twilio called."""
    base = (settings.public_base_url or str(request.base_url)).rstrip("/")
    q = request.url.query
    return f"{base}{request.url.path}" + (f"?{q}" if q else "")


def _ws_url(settings: config.Settings) -> str:
    if settings.public_ws_url:
        return settings.public_ws_url
    return settings.public_base_url.rstrip("/").replace("https://", "wss://", 1) + "/ws/relay"


@functools.cache
def _db(path: str, turso_url: str, turso_token: str) -> sqlite3.Connection:
    return repo.connect(path, turso_url, turso_token)


def db() -> sqlite3.Connection:
    s = config.load()
    return _db(s.database_path, s.turso_database_url, s.turso_auth_token)


@contextlib.contextmanager
def _tx(conn: sqlite3.Connection):
    """All the writes inside land together or not at all. Hold no await inside: the connection is shared."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.rollback()
        raise
    conn.commit()


def close_call(
    conn: sqlite3.Connection, call_id: str, end_reason: str, card_id: str | None = None, gaps: list[str] | None = None
) -> str:
    """Score a finished call from its stored events, save the feedback, return the spoken debrief.
    card_id: an uploaded card (confirmed lines only); notes it has no line for go into `gaps`."""
    call = repo.get_call(conn, call_id)
    s = load_scenario(call["scenario_id"])
    events = repo.load_events(conn, call_id)
    heard = conn.execute(
        "SELECT 1 FROM utterances WHERE call_id = ? AND speaker = 'trainee' LIMIT 1", (call_id,)
    ).fetchone()
    if end_reason == "failed" or call["end_reason"] == "failed" or (not heard and not events):
        # failed sticks: a later close (the socket closing after Twilio's action POST) does not score it
        conn.execute("DELETE FROM feedback WHERE call_id = ?", (call_id,))
        repo.finish_call(
            conn, call_id, Intervals(), "failed" if "failed" in (end_reason, call["end_reason"]) else "no_speech"
        )
        return NOT_SCORED
    iv = compute_intervals([e for e in events if e.detector.value != "llm"], s.compressions_require)
    card = _card(conn, s, card_id)
    drill = repo.get_drill(conn, call_id)
    if drill is not None:  # a drill is scored on its one step only (Drill the miss)
        m = Moment(EventType(drill["target"]), drill["cue_t_ms"], drill["before_ms"])
        out = drill_feedback(s, m, events, card)
        tagged = [(f, None) for f in out if isinstance(f, FeedbackItem)]
        missing = [f for f in out if isinstance(f, str)]
    else:
        tagged = tagged_feedback(s, events, iv, card)
        missing = uncited(s, events, iv, card) if card_id else []
    if gaps is not None:
        gaps.extend(missing)
    conn.execute("DELETE FROM feedback WHERE call_id = ?", (call_id,))  # idempotent if Twilio retries
    repo.save_feedback(conn, call_id, tagged)
    repo.finish_call(conn, call_id, iv, end_reason)
    if drill is not None:
        return " ".join([*(f.message for f, _ in tagged), *missing, NOT_A_PROTOCOL])
    return voice_debrief(
        iv,
        [f for f, _ in tagged],
        timed=s.call_type is CallType.CARDIAC_ARREST,
        uncited=len(missing),
        picked=repo.get_pick(conn, call_id),
    )


async def _signed_form(request: Request, settings: config.Settings) -> dict[str, str] | None:
    """Form params when X-Twilio-Signature is valid, else None. Bodies are never logged."""
    form = {k: str(v) for k, v in (await request.form()).items()}
    if signature.validate(
        settings.twilio_auth_token, _public_url(settings, request), form, request.headers.get("X-Twilio-Signature")
    ):
        return form
    log.warning("refused unsigned request to %s", request.url.path)
    return None


@app.get("/healthz")
async def healthz():
    """Up means the database answers too. async: a sync route would use the shared connection from a thread."""
    try:
        db().execute("SELECT 1").fetchone()
    except repo.DB_ERRORS:
        log.exception("health check: database unreadable")
        return JSONResponse({"ok": False, "training_only": True, "note": NOT_A_PROTOCOL}, status_code=503)
    body = {"ok": True, "training_only": True, "note": NOT_A_PROTOCOL}
    if warning := _salt_warning(config.load()):
        body["warnings"] = [warning]
    return body


def _phone_id(raw: str | None, where: str) -> str | None:
    """A scenario id from Twilio's request, if the phone line can run it (curveballs are simulator only, D22).
    Anything else is logged and dropped: the caller still gets a call from the rotation, never an error."""
    if not raw:
        return None
    if raw in PHONE_IDS:
        return raw
    log.warning("unknown scenario %r on a %s call: using the rotation", raw[:60], where)
    return None


def _phone_rotation(settings: config.Settings) -> tuple[str, ...]:
    """PHONE_ROTATION's known ids, in order; the default three when it is empty or names none."""
    ids = [i.strip() for i in settings.phone_rotation.split(",") if i.strip()]
    known = tuple(i for i in ids if _phone_id(i, "PHONE_ROTATION"))
    return known or DEFAULT_ROTATION


def _caller_voice(s: Scenario, settings: config.Settings) -> str | None:
    """The scenario's configured voice (`voice_env`), else the first voice, else the provider default."""
    by_env = {"CALLER_VOICE_ID": settings.caller_voice_id, "CALLER_VOICE_ID_2": settings.caller_voice_id_2}
    return by_env[s.caller.voice_env] or settings.caller_voice_id or None


@app.post("/twiml/voice")
async def twiml_voice(request: Request) -> Response:
    """Twilio Voice URL. Validate X-Twilio-Signature, pick a scenario (memory or rotation),
    return adapters.twilio.twiml.scenario_twiml(...) with Parameters scenario_id, call_kind."""
    settings = config.load()
    form = await _signed_form(request, settings)
    if form is None:
        return Response(status_code=403)
    kind = request.query_params.get("kind", "dial_in")
    kind = kind if kind in CALL_KINDS else "dial_in"
    # One token, one call: its identity may not dial again while the token lives (10 min), so the
    # Ring me limit on tokens is a limit on calls (D20).
    if kind == "browser" and _rate_limited(f"identity:{form.get('From', '')}", _now(), 1):
        return Response(
            content=twiml.say_and_hangup("This browser call was already used. Start a new one from the practice page."),
            media_type=XML,
        )
    if kind == "dial_in" and (
        _rate_limited(f"dial:{form.get('From', '')}", _now(), DIAL_IN_PER_CALLER)
        or _rate_limited("dial:*", _now(), DIAL_IN_TOTAL)
    ):
        # Reject, not Say: Twilio does not bill a rejected call (twilio.com/docs/voice/twiml/reject), and no new copy
        return Response(content=twiml.reject_busy(), media_type=XML)
    # The trainee's phone: From on a dial-in, To on a Ring me call. Hashed at once, never stored raw.
    # A browser call's From is a random client identity: no trainee, or every call would add one.
    phone = "" if kind == "browser" else form.get("To" if kind == "ring_me" else "From", "")
    tid = trainee_id(settings.server_salt, phone) if settings.server_salt and phone else None
    conn = db()
    # Ring me names one in its URL; a browser call in its device.connect params (sent as POST fields).
    scenario_id, weakest = _phone_id(request.query_params.get("scenario") or form.get("scenario_id"), kind), None
    if scenario_id is None:
        rotation = _phone_rotation(settings)
        weakest = repo.weakest_cue(conn, tid) if tid else None
        traps = {sid: load_scenario(sid).traps for sid in rotation} if weakest else None
        scenario_id = pick_scenario(next(_rotation), rotation, weakest_trap=weakest, traps_by_scenario=traps)
    call_id = repo.create_call(conn, scenario_id, kind, tid, form.get("CallSid") or None)
    if weakest and weakest in load_scenario(scenario_id).traps:  # the pick narrowed to scenarios with this trap
        repo.save_pick(conn, call_id, weakest)
    params = {"scenario_id": scenario_id, "call_kind": kind}
    base = settings.public_base_url.rstrip("/")
    try:
        body = twiml.scenario_twiml(
            _ws_url(settings),
            f"{base}/twiml/after",
            params,
            voice=_caller_voice(load_scenario(scenario_id), settings),
            tts_provider=settings.tts_provider,
            transcription_provider=settings.transcription_provider,
        )
    except ValueError:
        log.error("PUBLIC_WS_URL or PUBLIC_BASE_URL is not a wss/https URL")
        body = twiml.say_and_hangup("The training line is not set up yet. Please try again later.")
    return Response(content=body, media_type=XML)


@app.post("/twiml/after")
async def twiml_after(request: Request) -> Response:
    """<Connect action> URL: runs when the relay session ends (HandoffData, SessionStatus).
    Return <Say> voice debrief then <Hangup/>. If the session ended for break_character, say BREAK_CHARACTER again and hang up, no debrief (D19)."""
    settings = config.load()
    form = await _signed_form(request, settings)
    if form is None:
        return Response(status_code=403)
    try:
        reason = str(json.loads(form.get("HandoffData") or "{}").get("reason", ""))
    except (ValueError, AttributeError):
        reason = ""
    status = form.get("SessionStatus", "")
    conn = db()
    call = repo.call_by_sid(conn, form.get("CallSid", ""))
    if reason == "break_character" or (call is not None and call["end_reason"] == "break_character"):
        # A callback retry without HandoffData must not turn a safety exit into a scored call.
        return Response(content=twiml.say_and_hangup(BREAK_CHARACTER), media_type=XML)
    if call is None:
        log.warning("no stored call for this CallSid; plain goodbye")
        return Response(content=twiml.say_and_hangup(f"Scenario over. {NOT_A_PROTOCOL}"), media_type=XML)
    end_reason = "failed" if status == "failed" else (reason or "hangup")
    with _tx(conn):
        text = close_call(conn, call["id"], end_reason)
    return Response(content=twiml.say_and_hangup(text), media_type=XML)


@app.websocket("/ws/relay")
async def relay(ws: WebSocket) -> None:
    """ConversationRelay socket (#7). The handshake carries X-Twilio-Signature over our public wss URL.
    The loop lives in adapters/twilio/relay.serve; here: which stored call this is, and how it is saved."""
    settings = config.load()
    if not signature.validate(
        settings.twilio_auth_token, _ws_url(settings), None, ws.headers.get("x-twilio-signature")
    ):
        log.warning("refused unsigned relay handshake")
        await ws.close(code=1008)
        return
    await ws.accept()
    call_id = ""

    def start(setup: relay_frames.Setup) -> CallSession:
        """The call row /twiml/voice made for this CallSid; its scenario wins over the <Parameter>."""
        nonlocal call_id
        conn = db()
        row = repo.call_by_sid(conn, setup.callSid) if setup.callSid else None
        param = setup.customParameters.get("scenario_id", "")
        if row is not None:
            call_id, scenario_id = row["id"], row["scenario_id"]
        else:  # no /twiml/voice row (a test call, a restart): store it now
            scenario_id = param if param in PHONE_IDS else DEFAULT_ROTATION[0]
            kind = setup.customParameters.get("call_kind", "dial_in")
            call_id = repo.create_call(
                conn, scenario_id, kind if kind in CALL_KINDS else "dial_in", None, setup.callSid or None
            )
        s = load_scenario(scenario_id)
        return CallSession(
            scenario=s,
            card=load_card(card_path(s.call_type.value)),
            state=initial_state(s),
            seed=call_id,
            max_duration_ms=settings.max_call_s * 1000,
        )

    def finish(ses: CallSession) -> None:
        """Rewrite the call's transcript and events (heard_text may have changed), then score it.
        Runs before an `end` frame and again on close, so both writes must give the same rows."""
        with _tx(db()) as conn:  # a failure midway keeps the rows the last finish stored
            if ses.ended == "break_character":
                _finish_safety_exit(conn, call_id, ses)
                return
            conn.execute("DELETE FROM utterances WHERE call_id = ?", (call_id,))
            conn.execute("DELETE FROM events WHERE call_id = ?", (call_id,))
            for u in ses.transcript:
                repo.save_utterance(conn, call_id, u.speaker.value, u.t_ms, u.text, u.heard_text)
            repo.save_events(conn, call_id, ses.events)
            close_call(conn, call_id, ses.ended or "hangup")

    capture = relay_frames.capture_to(settings.relay_capture_dir) if settings.relay_capture_dir else None

    async def reply(ses: CallSession, a, t: int):
        """The caller's turn as spoken: on a v3/v4 voice each sentence gets the state's emotion tag, added after
        the guard and after caller_reply stored the plain line (D38). Fixed system lines are never tagged."""
        tags = speaks_tags(_caller_voice(ses.scenario, settings)) and not a.system
        cont = False
        async with contextlib.aclosing(caller_reply(ses, a, t, settings)) as chunks:
            async for chunk in chunks:
                yield tag_sentences(chunk, tag_for(ses.scenario, ses.state), cont) if tags else chunk
                cont = chunk.rstrip().endswith("...")

    def cue(ses: CallSession, a) -> str | None:
        """A background clip after the turn just spoken, by absolute URL (Twilio fetches it) (D38)."""
        turns = sum(u.speaker is Speaker.CALLER for u in ses.transcript)
        clip = cue_for(ses.scenario, ses.state, turns) if settings.public_base_url else None
        return f"{settings.public_base_url.rstrip('/')}/audio/{clip}.wav" if clip else None

    await relay_frames.serve(ws, start, reply, finish, capture=capture, cue=cue)


def _finish_safety_exit(conn: sqlite3.Connection, call_id: str, session: CallSession) -> None:
    """Keep the outcome only. Do not write dialogue, detected events, or timing values. Run inside _tx."""
    for statement in (
        "DELETE FROM contests WHERE call_id = ?",
        "DELETE FROM feedback WHERE call_id = ?",
        "DELETE FROM utterances WHERE call_id = ?",
        "DELETE FROM events WHERE call_id = ?",
    ):
        conn.execute(statement, (call_id,))
    repo.finish_call(conn, call_id, compute_intervals([], session.scenario.compressions_require), "break_character")


@app.get("/api/scenarios")
def scenarios() -> list[dict]:
    """Practice library cards. Never returns fact text: the caller hides it until the trainee asks."""
    out = []
    for f in sorted(SCENARIOS.glob("*.json")):
        s = load_scenario(f.stem)
        n = len(s.traps)
        out.append(
            {
                "id": s.id,
                "title": s.title,
                "call_type": s.call_type.value,
                "caller": {"name": s.caller.name, "relation": s.caller.relation},
                "hidden_facts": len(s.facts),
                "teaser": f"{n} trap{'s' if n != 1 else ''} on this call.",
                "phone": s.id in PHONE_IDS,  # the set /twiml/voice accepts (curveballs: simulator only, D22, D29)
            }
        )
    return out


@app.post("/api/ring-me")
async def ring_me(payload: dict, request: Request) -> dict:
    """{to, access_code, scenario_id?} -> places an outbound call. Access code + allowlist + rate limit."""
    settings = config.load()
    code = str(payload.get("access_code", ""))
    if refused := _gate(settings, request, code, allow_judge=True):
        return refused
    try:
        to = validate_ring_target(str(payload.get("to", "")), set(settings.ring_me_allowlist) or None)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    if _rate_limited(code, now := _now()):
        return JSONResponse({"error": "rate limited: 3 calls per 10 minutes"}, status_code=429)
    url = f"{settings.public_base_url.rstrip('/')}/twiml/voice?kind=ring_me"
    if picked := _phone_id(
        payload.get("scenario_id") if isinstance(payload.get("scenario_id"), str) else None, "ring_me"
    ):
        url += f"&scenario={picked}"  # a known id: letters, digits and underscores only
    voice = TwilioVoice(settings.twilio_account_sid, settings.twilio_auth_token, settings.twilio_phone_number)
    try:
        sid = await voice.ring(to, url)
    except Exception:  # noqa: BLE001  never echo Twilio's error body to the page
        log.exception("ring me failed")
        repo.drop_hit(db(), _key(code), now)  # a call that was never placed does not use up a slot
        return JSONResponse({"error": "the call could not be placed"}, status_code=502)
    finally:
        await voice.aclose()
    return {"ok": True, "call_sid_suffix": sid[-4:]}


@app.post("/api/voice-token")
async def browser_voice_token(payload: dict, request: Request) -> JSONResponse:
    """{access_code} -> {token, identity} for the Voice JS SDK (US12). Same code and limit as Ring me.
    NEEDS A LIVE CHECK: only the token format is tested offline."""
    settings = config.load()
    code = str(payload.get("access_code", ""))
    if refused := _gate(settings, request, code, allow_judge=True):
        return refused
    if not (
        settings.twilio_account_sid
        and settings.twilio_api_key_sid
        and settings.twilio_api_key_secret
        and settings.twilio_twiml_app_sid
    ):
        return _bad("the browser call is not set up yet", 503)
    if _rate_limited(code, _now()):
        return _bad("rate limited: 3 calls per 10 minutes", 429)
    identity = f"browser-{secrets.token_hex(4)}"
    token = voice_token(
        settings.twilio_account_sid,
        settings.twilio_api_key_sid,
        settings.twilio_api_key_secret,
        settings.twilio_twiml_app_sid,
        identity,
        ttl=600,
    )
    return JSONResponse({"token": token, "identity": identity})


@app.get("/api/calls/by-sid/{call_sid}")
async def call_id_by_sid(call_sid: str) -> JSONResponse:
    """The browser knows its CallSid, not our call id: this links it to its report.
    A break-character end has no report (D19), so no id."""
    row = repo.call_by_sid(db(), call_sid)
    if row is None:
        return _bad("no such call", 404)
    return JSONResponse(
        {"call_id": None if row["end_reason"] == "break_character" else row["id"], "end_reason": row["end_reason"]}
    )


SIM_BADGE = "Simulator, not a phone call"
MAX_TURN_CHARS = 500
MAX_HEARD_CHARS = 2000  # a caller turn (filler plus line) is far shorter
SCENARIO_IDS = frozenset(f.stem for f in SCENARIOS.glob("*.json"))
PHONE_IDS = frozenset(i for i in SCENARIO_IDS if not load_scenario(i).curveball)  # curveballs: simulator only (D22)


def _bad(msg: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": msg}, status_code=status)


def _ms(v: object) -> bool:
    return (
        isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 86_400_000
    )  # a day; SQLite INTEGER overflows past 2**63


def _new_sim(
    session_id: str, scenario_id: str, call_id: str, session: CallSession | None = None, **kw
) -> sim.SimCall | None:
    """A practice call on the real engine. seed=call id, so two calls sound different."""
    s = load_scenario(scenario_id)
    session = session or CallSession(
        scenario=s, card=load_card(card_path(s.call_type.value)), state=initial_state(s), seed=call_id
    )
    call = sim.SimCall(session=session, call_id=call_id, **kw)
    return call if sim.add(session_id, call, time.monotonic()) else None


NO_DRILL = frozenset({None, "failed", "no_speech", "break_character"})  # unscored or a safety exit (D19)


def _moment(conn: sqlite3.Connection, call: sqlite3.Row | None) -> tuple[Scenario, Moment, list[Utterance]] | None:
    """The first slip of a scored call (Drill the miss), or None. A drill is not drilled again."""
    if call is None or call["end_reason"] in NO_DRILL or call["kind"] == "drill":
        return None
    s = load_scenario(call["scenario_id"])
    events = [e for e in repo.load_events(conn, call["id"]) if e.detector.value != "llm"]
    m = pick_moment(s, events, compute_intervals(events, s.compressions_require))
    return (s, m, repo.load_utterances(conn, call["id"])) if m else None


def _card(conn: sqlite3.Connection, s: Scenario, card_id: str | None) -> dict:
    """The card a call is scored against: an uploaded one (confirmed lines only) or the default for its type."""
    return uploaded_card(conn, card_id) if card_id else load_card(card_path(s.call_type.value))


def _moment_json(s: Scenario, m: Moment, transcript: list[Utterance], card: dict) -> dict:
    ln = _line(card, m.target.value)
    cue = [u for u in upto(transcript, m.cue_t_ms) if u.speaker is Speaker.CALLER]
    return {
        "target": m.target.value,
        "cue_t_ms": m.cue_t_ms,
        "before_ms": m.before_ms,
        "protocol_line_id": ln.line_id if ln else None,
        "quoted_line": ln.text if ln else None,
        "step": ln.step if ln else None,
        "cue_line": (cue[-1].heard_text or cue[-1].text) if cue else None,
    }


def _drill_start(parent_id: object) -> JSONResponse | dict:
    """Replay the stored call up to the cue through a fresh session, then hand it to the simulator."""
    if not isinstance(parent_id, str) or len(parent_id) > 64:
        return _bad("no such report", 404)
    found = _moment(db(), repo.get_call(db(), parent_id))
    if found is None:
        return _bad("nothing to drill on this call", 404)
    s, m, transcript = found
    call_id, card_id = repo.new_call_id(), repo.call_card(db(), parent_id)
    card = _card(db(), s, card_id)
    session = replay(s, card, upto(transcript, m.cue_t_ms), seed=call_id)
    cue = m.cue_t_ms or 0
    who = s.curveball.bystander if session.state.speaker == "bystander" else s.caller  # s6: the neighbor has the phone
    call = _new_sim(
        call_id,
        s.id,
        call_id,
        session,
        drill={"parent_id": parent_id, "moment": m},
        t_offset=cue,
        last_t_ms=cue,
        card_id=card_id,
    )
    if call is None:
        return _bad("too many practice calls right now, try again in a few minutes", 503)
    return {
        "session_id": call_id,
        "badge": SIM_BADGE,
        "scenario_id": s.id,
        "panic": session.state.panic,
        "caller": {"name": who.name, "relation": who.relation},
        "hidden_facts": len(s.facts),
        "drill": _moment_json(s, m, transcript, card),
    }


@app.post("/api/sim/start")
async def sim_start(payload: dict):
    """{scenario_id} -> a new practice call. The session id is also the report id."""
    if "drill_of" in payload:
        return _drill_start(payload["drill_of"])
    scenario_id, card_id = payload.get("scenario_id"), payload.get("card_id")
    if not (
        isinstance(scenario_id, str) and scenario_id in SCENARIO_IDS
    ):  # also keeps a crafted id out of the scenario file path
        return _bad("no such scenario")
    if card_id is not None and not (isinstance(card_id, str) and repo.get_card(db(), card_id)):
        return _bad("no such card")
    call_id = repo.new_call_id()
    call = _new_sim(call_id, scenario_id, call_id)
    if call is None:
        return _bad("too many practice calls right now, try again in a few minutes", 503)
    call.card_id = card_id
    s = call.session.scenario
    return {
        "session_id": call_id,
        "badge": SIM_BADGE,
        "scenario_id": s.id,
        "panic": call.session.state.panic,
        "caller": {"name": s.caller.name, "relation": s.caller.relation},
        "hidden_facts": len(s.facts),
    }


def _pin(ses: CallSession, e: ProtocolEvent) -> dict:
    """A live pin. `answered` (when the event can bring out a fact): False while the caller has not given
    what was asked, so a dodged address does not read as done. Scoring is unchanged: it counts the ask."""
    pin = {"type": e.type.value, "t_ms": e.t_ms, "rule_id": e.rule_id}
    facts = [f.id for f in ses.scenario.facts if e.type in f.revealed_by]
    if facts:
        pin["answered"] = any(f in ses.state.revealed for f in facts)
    return pin


def _pin_updates(ses: CallSession, prev_revealed: set[str], before: int) -> list[dict]:
    """Earlier pins sent as answered: false whose fact came out this turn (a later ask, another question or a
    timed release): the same type, t_ms and rule_id, now answered: true. Each pin is updated once."""
    out = []
    for e in ses.events[:before]:
        facts = {f.id for f in ses.scenario.facts if e.type in f.revealed_by}
        if facts and not facts & prev_revealed and facts & ses.state.revealed:
            out.append({**_pin(ses, e), "answered": True})
    return out


def _heard_prefix(ses: CallSession, heard: str) -> bool:
    """The page's heard_text must be the start of the caller's last line, as ConversationRelay's is. Other text
    would put words in the caller's side of the LLM history and the detector's echo check; it is dropped."""
    last = next((u.text for u in reversed(ses.transcript) if u.speaker is Speaker.CALLER), "")
    return " ".join(last.split()).startswith(" ".join(heard.split()))


def _sim_settings(a) -> config.Settings:
    """The simulator needs no code, so its LLM use has one ceiling for all visitors, counted in the store so it
    holds across server instances (D44). Past it the key is withheld and the caller speaks her scripted lines."""
    s = config.load()
    if a.say or not (s.llm_api_key and s.sim_llm_turns):  # fixed copy or no LLM: nothing to count
        return s
    return dataclasses.replace(s, llm_api_key="") if _rate_limited("sim-llm:*", _now(), s.sim_llm_turns) else s


async def _sim_frames(call: sim.SimCall, text: str, t_ms: int, heard: str | None):
    """One trainee turn: a "turn" frame (events, clock, facts released) at once, then each "say" chunk
    of the caller's reply (a filler first only if the LLM is slow), then "done". If the browser drops the stream (the trainee cut
    in), the reply's own cleanup stores what was generated; heard_text arrives with the next turn."""
    async with call.lock:
        call.cut_in.clear()
        ses = call.session
        t_ms = call.last_t_ms = max(t_ms, call.last_t_ms + 1)  # one turn, one moment: reveal_times groups by t_ms
        if heard is not None and _heard_prefix(ses, heard):
            ses.on_interrupt(heard, t_ms)  # the last caller line: the trainee heard only this part
        before, prev_revealed = len(ses.events), set(ses.state.revealed)
        a = ses.on_prompt(text, t_ms)
        iv = compute_intervals(ses.events, ses.scenario.compressions_require)
        first = {
            "type": "turn",
            "badge": SIM_BADGE,
            "ended": a.kind == "end",
            "end": {"reason": a.reason, "say": a.say} if a.kind == "end" else None,
            "events": [_pin(ses, e) for e in ses.events[before:]],
            "pin_updates": _pin_updates(ses, prev_revealed, before),
            "clock": iv.model_dump(),
            "panic": ses.state.panic,
            "compressing": ses.state.compressing,
            "released": [{"id": f.id, "label": f.text} for f in ses.scenario.facts if f.text in a.released_facts],
        }
        if ses.state.speaker == "bystander":  # curveball: someone else holds the phone now
            first["caller_name"] = ses.scenario.curveball.bystander.name
        elif ses.scenario.caller.urgent_voice and not a.system:
            first["urgent_voice"] = True
        if a.system:
            first["system_line"] = True  # the `say` frames are a system line (the dropped call), not the caller
        if call.drill:
            first["drill_done"] = any(e.type in achieves(call.drill["moment"].target) for e in ses.events[before:])
        yield first
        said: list[str] = []
        n = len(ses.transcript)
        if a.kind == "speak":
            async with contextlib.aclosing(caller_reply(ses, a, t_ms, _sim_settings(a))) as reply:
                async for chunk in sim.until(reply, call.cut_in):
                    said.append(chunk)
                    yield {"type": "say", "text": chunk}
        stored = " ".join(u.text for u in ses.transcript[n:] if u.speaker is Speaker.CALLER) or None
        # replaced: the final whole-turn guard stored a fallback in place of what was streamed (fixed copy only now)
        yield {
            "type": "done",
            "caller": " ".join(said),
            "stored": stored,
            "replaced": bool(stored) and stored != " ".join(said),
        }


@app.post("/api/sim/turn")
async def sim_turn(payload: dict, request: Request):
    """Browser practice call, same engine, no Twilio: {session_id, text, t_ms, heard_text?} ->
    JSON per docs/API_CONTRACT.md, or NDJSON frames with Accept: application/x-ndjson."""
    sid, text, t_ms, heard = (payload.get(k) for k in ("session_id", "text", "t_ms", "heard_text"))
    if not (
        isinstance(sid, str)
        and 0 < len(sid) <= 64
        and isinstance(text, str)
        and 0 < len(text.strip()) <= MAX_TURN_CHARS
        and _ms(t_ms)
        and (heard is None or (isinstance(heard, str) and len(heard) <= MAX_HEARD_CHARS))
    ):
        return _bad(f"send {{session_id, text under {MAX_TURN_CHARS} characters, t_ms >= 0}}")
    call = sim.SESSIONS.get(sid)
    if call is None:  # no /start: the contract allows a session named by the client with its scenario
        if not (isinstance(payload.get("scenario_id"), str) and payload["scenario_id"] in SCENARIO_IDS):
            return _bad("no such practice call", 404)
        call = _new_sim(sid, payload["scenario_id"], repo.new_call_id())
        if call is None:
            return _bad("too many practice calls right now, try again in a few minutes", 503)
    if call.rate_limited(time.monotonic()):
        return _bad(f"slow down: {sim.TURNS_PER_MIN} turns a minute", 429)
    call.interrupt()  # a reply still being made for the last line stops now
    frames = _sim_frames(call, text.strip(), t_ms + call.t_offset, heard)
    if "application/x-ndjson" in request.headers.get("accept", ""):
        return StreamingResponse((json.dumps(f) + "\n" async for f in frames), media_type="application/x-ndjson")
    out: dict = {}
    async for f in frames:
        if f["type"] != "say":
            out.update(f)
    out.pop("type")
    return out


@app.post("/api/sim/end")
async def sim_end(payload: dict):
    """{session_id, t_ms, heard_text?} -> stores the call, scores it, returns the report id and the
    spoken debrief. A break_character end gets no scorecard."""
    sid, t_ms, heard = payload.get("session_id"), payload.get("t_ms"), payload.get("heard_text")
    call = sim.SESSIONS.get(sid) if isinstance(sid, str) else None
    if call is None:
        return _bad("no such practice call", 404)
    call.interrupt()
    async with call.lock:
        if sim.SESSIONS.get(sid) is not call:  # a second /end waited on the lock: the first one stored it
            return _bad("no such practice call", 404)
        ses = call.session
        t = max((t_ms if _ms(t_ms) else 0) + call.t_offset, call.last_t_ms)
        if isinstance(heard, str) and len(heard) <= MAX_HEARD_CHARS and not ses.ended and _heard_prefix(ses, heard):
            ses.on_interrupt(heard, t)
        ses.tick(t)  # past 6 minutes the call ended on max_duration
        ses.on_dtmf("*", t)  # otherwise the trainee hung up (star or the End button)
        try:
            with _tx(db()) as conn:  # the session is dropped only once its call is stored
                cid = repo.create_call(
                    conn, ses.scenario.id, "drill" if call.drill else "simulator", call_id=call.call_id
                )
                if ses.ended == "break_character":  # a safety exit keeps the outcome only: no card, no drill link
                    _finish_safety_exit(conn, cid, ses)
                else:
                    if call.card_id:
                        repo.save_call_card(conn, cid, call.card_id)
                    if call.drill:
                        m = call.drill["moment"]
                        repo.save_drill(conn, cid, call.drill["parent_id"], m.target.value, m.cue_t_ms, m.before_ms)
                    for u in ses.transcript:
                        repo.save_utterance(conn, cid, u.speaker.value, u.t_ms, u.text, u.heard_text)
                    repo.save_events(conn, cid, ses.events)
                    gaps: list[str] = []
                    debrief = close_call(conn, cid, ses.ended, call.card_id, gaps)
        except repo.DB_ERRORS:
            log.exception("practice call not saved; it stays live so /end can be retried")
            return _bad("the call could not be saved: end it again", 503)
        sim.SESSIONS.pop(sid, None)
    if ses.ended == "break_character":
        return {"badge": SIM_BADGE, "report_id": None, "reason": ses.ended, "debrief": None}
    # the page leads with its own "You hung up at 2:30." line, so it skips the phone's spoken end marker
    return {
        "badge": SIM_BADGE,
        "report_id": cid,
        "reason": ses.ended,
        "debrief": debrief.removeprefix(END_CUE),
        "uncited": gaps,
    }


@app.get("/api/report/{call_id}")
async def report(call_id: str):
    """The report payload (docs/API_CONTRACT.md). The 16-character call id is the only key."""
    conn = db()
    call = repo.get_call(conn, call_id)
    if call is None or call["end_reason"] == "break_character":
        return JSONResponse({"error": "no such report"}, status_code=404)
    r = repo.load_report(conn, call_id)
    s = load_scenario(r["scenario_id"])
    scored = [e for e in repo.load_events(conn, call_id) if e.detector.value != "llm"]
    when = reveal_times(s, scored)
    heard = {e.type for e in scored}  # asked but not given: a second ask needed, or the neighbor couldn't know
    r["facts"] = [
        {"id": f.id, "text": f.text, "revealed_ms": when[f.id], "asked": bool(heard & set(f.revealed_by))}
        for f in s.facts
    ]
    drill = repo.get_drill(conn, call_id)
    if drill is not None:
        start = drill["cue_t_ms"] if drill["cue_t_ms"] is not None else -1
        hits = [
            e["t_ms"]
            for e in r["events"]
            if e["t_ms"] > start
            and EventType(e["type"]) in achieves(EventType(drill["target"]))
            and e["detector"] != "llm"
        ]
        r["drill"] = {
            "parent_id": drill["parent_id"],
            "target": drill["target"],
            "cue_t_ms": drill["cue_t_ms"],
            "before_ms": drill["before_ms"],
            "after_ms": min(hits, default=None),
        }
    else:
        found = _moment(conn, call)
        r["drill_moment"] = (
            _moment_json(*found, _card(conn, found[0], repo.call_card(conn, call_id))) if found else None
        )
    return r


@app.get("/api/report/{call_id}/audio")
async def report_audio(call_id: str):
    """The Twilio recording, streamed through our server. Credentials never reach the page."""
    call = repo.get_call(db(), call_id)
    settings = config.load()
    if (
        call is None
        or call["end_reason"] == "break_character"
        or not call["call_sid"]
        or not settings.twilio_account_sid
    ):
        return JSONResponse({"error": "no recording"}, status_code=404)
    voice = TwilioVoice(settings.twilio_account_sid, settings.twilio_auth_token, settings.twilio_phone_number)
    try:
        media = await voice.recording_url(call["call_sid"])
    except Exception:  # noqa: BLE001
        log.exception("recording lookup failed")
        media = None
    if media is None:
        await voice.aclose()
        return JSONResponse({"error": "no recording"}, status_code=404)

    return _ClosingStream(
        voice.stream(media), voice.aclose, media_type="audio/mpeg", headers={"Cache-Control": "private, no-store"}
    )


class _ClosingStream(StreamingResponse):
    """Runs `close` however the response ends. A browser that leaves before the first byte never starts the
    body, so a `finally` inside the body generator would never run and the Twilio client would stay open."""

    def __init__(self, content, close, **kw) -> None:
        super().__init__(content, **kw)
        self._close = close

    async def __call__(self, scope, receive, send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            await self._close()


CONTESTS_PER_WINDOW = 20


@app.post("/api/report/{call_id}/contest")
async def contest(call_id: str, payload: dict, request: Request):
    """Trainer marks a detected event wrong. Logged; becomes an eval case (red-first loop):
    uv run python scripts/export_contests.py >> evals/contested_cases.jsonl"""
    conn = db()
    call = repo.get_call(conn, call_id)
    if call is None or call["end_reason"] == "break_character":
        return JSONResponse({"error": "no such report"}, status_code=404)
    idx, note = payload.get("event_index"), payload.get("note", "")
    if not isinstance(idx, int) or isinstance(idx, bool) or not isinstance(note, str) or len(note) > 500:
        return JSONResponse({"error": "send {event_index: int, note: text under 500 characters}"}, status_code=400)
    if _rate_limited(f"contest:{request.client.host if request.client else '?'}", _now(), CONTESTS_PER_WINDOW):
        return _bad(f"too many contests: {CONTESTS_PER_WINDOW} per 10 minutes", 429)
    try:
        repo.save_contest(conn, call_id, idx, note.strip() or "contested without a note")
    except IndexError:
        return JSONResponse({"error": "no such event on this call"}, status_code=400)
    return {"ok": True}


MAX_CARD_BYTES, MAX_CARD_LINES, CARDS_PER_WINDOW = 64_000, 200, 10


@app.post("/api/cards")
async def upload_card(request: Request, name: str = "Uploaded card"):
    """Body: CSV text (line_id,step,text,event,source). Parsed as data only; every line starts
    unconfirmed and gets a BM25 suggestion. Nothing is cited until POST /api/cards/{id}/confirm."""
    if int(request.headers.get("content-length") or 0) > MAX_CARD_BYTES:  # refuse before reading it into memory
        return JSONResponse({"error": "card too large"}, status_code=413)
    host = request.client.host if request.client else "?"
    if _rate_limited(f"card:{host}", _now(), CARDS_PER_WINDOW):
        return JSONResponse({"error": "too many uploads: 10 per 10 minutes"}, status_code=429)
    raw = await request.body()
    if len(raw) > MAX_CARD_BYTES:  # chunked bodies carry no content-length
        return JSONResponse({"error": "card too large"}, status_code=413)
    try:
        text = raw.decode("utf-8-sig")
        lines = parse_card(text)
    except (UnicodeDecodeError, ValueError, TypeError) as e:
        return JSONResponse({"error": f"not a protocol card: {str(e).splitlines()[0][:120]}"}, status_code=400)
    if len(lines) > MAX_CARD_LINES:
        return JSONResponse({"error": "too many lines"}, status_code=413)
    card_id = repo.save_card(db(), name[:80], text, lines)
    return {"card_id": card_id, "lines": len(lines), "suggestions": suggest_mapping(lines)}


@app.post("/api/cards/{card_id}/confirm")
async def confirm_card(card_id: str, payload: dict):
    """{mapping: {line_id: event}}: the trainer's one-time confirmation."""
    conn = db()
    card = repo.get_card(conn, card_id)
    if card is None:
        return JSONResponse({"error": "no such card"}, status_code=404)
    mapping = payload.get("mapping")
    if not isinstance(mapping, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in mapping.items()):
        return JSONResponse({"error": "mapping must be {line_id: event}"}, status_code=400)
    try:
        confirmed = apply_mapping(parse_card(card["csv"]), mapping)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    repo.confirm_card(conn, card_id, confirmed)
    return {"ok": True, "confirmed": len(confirmed)}


@app.get("/api/cards/{card_id}")
async def get_card(card_id: str):
    conn = db()
    card = repo.get_card(conn, card_id)
    if card is None:
        return JSONResponse({"error": "no such card"}, status_code=404)
    return {"card_id": card_id, "name": card["name"], "confirmed": repo.confirmed_lines(conn, card_id)}


def uploaded_card(conn: sqlite3.Connection, card_id: str) -> dict:
    """An uploaded card as the debrief sees it: confirmed lines only, so nothing else is ever cited."""
    card = repo.get_card(conn, card_id)
    if card is None:
        raise KeyError(card_id)
    return apply_mapping(parse_card(card["csv"]), repo.confirmed_lines(conn, card_id))


CARDIAC_IDS = sorted(i for i in SCENARIO_IDS if load_scenario(i).call_type is CallType.CARDIAC_ARREST)


@app.post("/api/trainer")
async def trainer(payload: dict, request: Request):
    """{access_code} -> the trainer view (store/repo.py trainer_view). Gated like Ring me: the page lists call
    ids, and a call id is the only key to a report and its recording."""
    if refused := _gate(config.load(), request, payload.get("access_code")):
        return refused
    return repo.trainer_view(db(), CARDIAC_IDS)


# File names carry no content hash, so scripts and styles get an hour, not a year, and pages revalidate every time
# (an ETag 304) so a deploy shows at once. API, TwiML and /ws/relay are routes above, never this mount.
CACHE_BY_SUFFIX = {
    ".html": "no-cache",
    ".json": "no-cache",
    ".js": "public, max-age=3600",
    ".css": "public, max-age=3600",
    ".webp": "public, max-age=86400",
    ".jpg": "public, max-age=86400",
}


class _WebFiles(StaticFiles):
    async def get_response(self, path: str, scope) -> Response:
        # Unknown machine paths keep a JSON 404 (scripts and smoke_live parse it); only page paths get web/404.html.
        if path.split("/", 1)[0] in {"api", "twiml", "ws"}:
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        return await super().get_response(path, scope)

    def file_response(self, full_path, *args, **kwargs) -> Response:
        response = super().file_response(full_path, *args, **kwargs)
        if cache := CACHE_BY_SUFFIX.get(Path(full_path).suffix.lower()):
            response.headers["Cache-Control"] = cache
        return response


if WEB.exists():
    _web = GZipMiddleware(_WebFiles(directory=WEB, html=True), minimum_size=500)

    async def _trainer_page(request: Request):
        """/trainer is web/trainer.html under a short name, with the same gzip and ETag treatment."""
        return lambda scope, receive, send: _web({**scope, "path": "/trainer.html"}, receive, send)

    app.add_route("/trainer", _trainer_page, methods=["GET", "HEAD"])
    app.mount("/", _web, name="web")
