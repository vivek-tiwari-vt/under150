"""US11 (nice, gated on A2P 10DLC approval): the SMS scorecard is short and links the report."""
from under150.domain.debrief import sms_scorecard
from under150.domain.models import FeedbackItem, Intervals


def test_sms_is_short_with_link():
    fb = [FeedbackItem(kind="missed", message="Apartment never asked", protocol_line_id="L1", quoted_line="Get the address...")]
    body = sms_scorecard(Intervals(recognition_ms=112_000, first_compression_ms=151_000), fb, "https://example.test/r/abc")
    assert len(body) <= 320 and "1:52" in body and "https://example.test/r/abc" in body and "Training" in body
