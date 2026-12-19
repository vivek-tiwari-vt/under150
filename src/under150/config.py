"""All env reads live here. Domain code never reads env."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_phone_number: str
    public_base_url: str
    public_ws_url: str
    llm_base_url: str
    llm_api_key: str
    caller_model_id: str
    caller_voice_id: str
    caller_voice_id_2: str
    tts_provider: str
    transcription_provider: str
    ring_me_access_code: str
    ring_me_allowlist: frozenset[str]
    server_salt: str
    database_path: str
    sms_enabled: bool
    judge_access_code: str = ""  # optional, calls only
    relay_capture_dir: str = ""  # set for the first real call: saves one redacted frame per type
    twilio_api_key_sid: str = ""  # browser call (US12): an API key signs the access token
    twilio_api_key_secret: str = ""
    twilio_twiml_app_sid: str = ""  # TwiML App whose Voice URL is /twiml/voice?kind=browser
    phone_rotation: str = ""  # comma list of scenario ids a plain dial-in rotates through; empty: s1, s2, s3
    turso_database_url: str = ""  # with turso_auth_token: the store is this Turso database, not database_path (D39)
    turso_auth_token: str = ""
    sim_llm_turns: int = 150  # simulator LLM replies per 10 minutes, all visitors; then scripted lines (D44). 0: no cap
    max_call_s: int = 360  # a phone call ends here; Vercel Hobby needs it under the 300 s function limit (D39)
    retention_days: int = (
        0  # 0 keeps everything (the default through judging, D27); N purges calls older than N days at startup
    )


def load() -> Settings:
    load_dotenv()
    g = lambda k, d="": os.environ.get(k, d)  # noqa: E731
    allow = frozenset(n.strip() for n in g("RING_ME_ALLOWLIST").split(",") if n.strip())
    return Settings(
        twilio_account_sid=g("TWILIO_ACCOUNT_SID"),
        twilio_auth_token=g("TWILIO_AUTH_TOKEN"),
        twilio_phone_number=g("TWILIO_PHONE_NUMBER"),
        public_base_url=g("PUBLIC_BASE_URL"),
        public_ws_url=g("PUBLIC_WS_URL"),
        llm_base_url=g("LLM_BASE_URL"),
        llm_api_key=g("LLM_API_KEY"),
        caller_model_id=g("CALLER_MODEL_ID"),
        caller_voice_id=g("CALLER_VOICE_ID"),
        caller_voice_id_2=g("CALLER_VOICE_ID_2"),
        tts_provider=g("TTS_PROVIDER", "ElevenLabs"),
        transcription_provider=g("TRANSCRIPTION_PROVIDER", "Deepgram"),
        ring_me_access_code=g("RING_ME_ACCESS_CODE"),
        judge_access_code=g("JUDGE_ACCESS_CODE"),
        ring_me_allowlist=allow,
        server_salt=g("SERVER_SALT"),
        database_path=g("DATABASE_PATH", "./under150.db"),
        sms_enabled=g("SMS_ENABLED", "false").lower() == "true",
        phone_rotation=g("PHONE_ROTATION"),
        relay_capture_dir=g("RELAY_CAPTURE_DIR"),
        twilio_api_key_sid=g("TWILIO_API_KEY_SID"),
        twilio_api_key_secret=g("TWILIO_API_KEY_SECRET"),
        twilio_twiml_app_sid=g("TWILIO_TWIML_APP_SID"),
        turso_database_url=g("TURSO_DATABASE_URL"),
        turso_auth_token=g("TURSO_AUTH_TOKEN"),
        sim_llm_turns=int(g("SIM_LLM_TURNS_PER_10_MIN", "150") or 0),
        max_call_s=int(g("MAX_CALL_S", "360") or 360),
        retention_days=int(g("RETENTION_DAYS", "0") or 0),
    )
