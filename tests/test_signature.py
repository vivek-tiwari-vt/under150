"""Green now: X-Twilio-Signature check. Matched twilio-python 9.14.0 on 400/400 cases (DECISIONS D8)."""

from under150.adapters.twilio.signature import compute_signature, validate

TOKEN = "test_auth_token_not_real"


def test_round_trip_ws_and_form():
    url = "wss://example.test/ws/relay"
    assert validate(TOKEN, url, None, compute_signature(TOKEN, url))
    params = {"CallSid": "CA1", "From": "+13125550100"}
    url2 = "https://example.test/twiml/voice"
    assert validate(TOKEN, url2, params, compute_signature(TOKEN, url2, params))


def test_port_variant_accepted():
    sig = compute_signature(TOKEN, "https://example.test:443/twiml/voice", {"a": "1"})
    assert validate(TOKEN, "https://example.test/twiml/voice", {"a": "1"}, sig)


def test_rejects_tampering_and_missing():
    sig = compute_signature(TOKEN, "https://example.test/twiml/voice", {"a": "1"})
    assert not validate(TOKEN, "https://example.test/twiml/voice", {"a": "2"}, sig)
    assert not validate(TOKEN, "https://example.test/twiml/voice", {"a": "1"}, None)
    assert not validate("", "https://example.test/twiml/voice", {"a": "1"}, sig)
