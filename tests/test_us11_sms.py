"""US11 (nice, gated on A2P 10DLC approval): the SMS scorecard is short and links the report."""

import json
import logging

import httpx
import pytest

from under150.adapters.twilio.messaging import send_scorecard
from under150.config import Settings
from under150.domain.debrief import sms_scorecard
from under150.domain.models import FeedbackItem, Intervals
from under150.domain.safety import NOT_A_PROTOCOL


def test_sms_is_short_with_link():
    fb = [
        FeedbackItem(
            kind="missed", message="Apartment never asked", protocol_line_id="L1", quoted_line="Get the address..."
        )
    ]
    body = sms_scorecard(
        Intervals(recognition_ms=112_000, first_compression_ms=151_000), fb, "https://example.test/r/abc"
    )
    assert len(body) <= 320 and "1:52" in body and "https://example.test/r/abc" in body and "Training" in body


def test_both_sms_times_say_practice_target_like_the_voice_debrief():
    body = sms_scorecard(Intervals(recognition_ms=80_000, first_compression_ms=140_000), [], "https://example.test/r/x")
    assert "(practice target 1:30)" in body and "(practice target 2:30)" in body and "(target" not in body


# --- #23 offline part: the text carries the full disclaimer, and the sender is gated and safe ---

_SHORT_FORM = "Not a certified protocol."  # the training-line-safety skill's short form (rule 5)
_LINK = "https://under150.onrender.com/report.html?id=c_0123456789abcdef"


def _fb(msg="Apartment never asked"):
    return [FeedbackItem(kind="missed", message=msg, protocol_line_id="L1", quoted_line="Get the address...")]


def test_sms_carries_the_full_not_a_protocol_line_and_the_link():
    body = sms_scorecard(Intervals(recognition_ms=112_000, first_compression_ms=151_000), _fb(), _LINK)
    assert len(body) <= 320 and NOT_A_PROTOCOL in body and _LINK in body and "Apartment never asked" in body


def test_a_long_miss_is_dropped_before_the_disclaimer_or_the_link():
    body = sms_scorecard(Intervals(recognition_ms=None, first_compression_ms=None), _fb("x" * 300), _LINK)
    assert len(body) <= 320 and NOT_A_PROTOCOL in body and _LINK in body and "xxx" not in body


def test_a_long_link_keeps_the_short_form_and_a_link_too_long_is_refused():
    link = "https://example.test/r/" + "a" * 120
    body = sms_scorecard(Intervals(recognition_ms=80_000, first_compression_ms=140_000), [], link)
    assert len(body) <= 320 and link in body and _SHORT_FORM in body
    with pytest.raises(ValueError):
        sms_scorecard(Intervals(recognition_ms=80_000, first_compression_ms=140_000), [], "https://x.test/" + "a" * 300)


def test_sms_is_plain_gsm_text():
    """More than 160 GSM-7 characters splits into segments; one non-GSM character drops the limit to 70
    (twilio.com/docs/messaging/api/message-resource, read Dec 15, 2026)."""
    body = sms_scorecard(Intervals(recognition_ms=112_000, first_compression_ms=None), _fb(), _LINK)
    assert body.isascii()


def _settings(enabled: bool, allow: frozenset[str] = frozenset()) -> Settings:
    blank = {f: "" for f in Settings.__dataclass_fields__}
    return Settings(
        **{
            **blank,
            "twilio_account_sid": "AC" + "0" * 32,
            "twilio_auth_token": "tok",
            "twilio_phone_number": "+13125550100",
            "ring_me_allowlist": allow,
            "sms_enabled": enabled,
        }
    )


def _no_network():
    def handler(request):
        raise AssertionError(f"no request expected, got {request.url}")

    return httpx.MockTransport(handler)


async def test_sms_is_off_unless_enabled():
    assert await send_scorecard(_settings(False), "+13125550199", "hi", transport=_no_network()) is None


@pytest.mark.parametrize("to", ["911", "+1911", "112", "988", "55555", "+44 999", "3125550199"])
async def test_sms_never_goes_to_emergency_numbers_short_codes_or_partial_numbers(to):
    with pytest.raises(ValueError):
        await send_scorecard(_settings(True), to, "hi", transport=_no_network())


async def test_sms_respects_the_tester_allowlist_like_ring_me():
    with pytest.raises(ValueError):
        await send_scorecard(
            _settings(True, frozenset({"+13125550111"})), "+13125550199", "hi", transport=_no_network()
        )


async def test_sms_body_over_320_is_refused():
    with pytest.raises(ValueError):
        await send_scorecard(_settings(True), "+13125550199", "x" * 321, transport=_no_network())


async def test_sms_posts_to_messages_and_never_logs_the_number(caplog):
    seen = {}

    def handler(request):
        seen["path"], seen["form"] = request.url.path, dict(httpx.QueryParams(request.content.decode()))
        return httpx.Response(201, json={"sid": "SM" + "1" * 32, "to": "+13125550199"})

    caplog.set_level(logging.DEBUG)
    sid = await send_scorecard(
        _settings(True), "+1 (312) 555-0199", "Training call.", transport=httpx.MockTransport(handler)
    )
    assert sid == "SM" + "1" * 32
    assert seen["path"] == f"/2010-04-01/Accounts/AC{'0' * 32}/Messages.json"
    assert seen["form"] == {"To": "+13125550199", "From": "+13125550100", "Body": "Training call."}
    assert "5550199" not in caplog.text and "5550199" not in json.dumps(sid)
