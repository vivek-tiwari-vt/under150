"""SMS scorecard (nice-to-have). US 10DLC traffic must be A2P registered or it is blocked
(Twilio changelog, verified Dec 13, 2026). Ship only after registration is approved (DECISIONS D7)."""
from __future__ import annotations


async def send_scorecard(to_e164: str, body: str) -> str:
    raise NotImplementedError("Phase 5, only if A2P 10DLC or toll-free verification is approved")
