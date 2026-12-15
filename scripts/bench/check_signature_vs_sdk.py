"""Cross-check src/under150/adapters/twilio/signature.py against the official twilio-python
RequestValidator. Needs the `twilio` package (not a runtime dependency):

    uv run --with twilio python scripts/bench/check_signature_vs_sdk.py
"""

from __future__ import annotations

import random
import string
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from twilio.request_validator import RequestValidator  # noqa: E402

from under150.adapters.twilio.signature import compute_signature, validate  # noqa: E402

rng = random.Random(150)
urls = [
    "wss://example.test/ws/relay",
    "https://example.test/twiml/voice?scenario=s1",
    "https://example.test:443/twiml/after",
    "wss://abc.example.test/ws/relay?k=1&b=2",
]
agree = 0
total = 0
for i in range(200):
    token = "".join(rng.choices(string.ascii_letters + string.digits, k=32))
    url = urls[i % len(urls)]
    params = (
        {}
        if url.startswith("wss")
        else {
            "CallSid": "CA" + "".join(rng.choices("0123456789abcdef", k=32)),
            "From": "+13125550100",
            "To": "+13125550199",
            "SessionStatus": rng.choice(["ended", "completed", "failed"]),
        }
    )
    sdk = RequestValidator(token)
    ours = compute_signature(token, url, params)
    total += 2
    agree += sdk.compute_signature(url, params) == ours
    agree += sdk.validate(url, params, ours) == validate(token, url, params, ours)
    assert not validate(token, url, params, ours[:-2] + "AA")
print(f"agreement with twilio-python RequestValidator: {agree}/{total}")
sys.exit(0 if agree == total else 1)
