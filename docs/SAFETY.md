# Safety and design laws

The rules every change to Under150 must keep. Each one names the code and the test that enforce it.

## The Safety Law (above every other rule)
This is a **training line**. Teresa is a fictional caller in a synthetic scenario. She never gives medical advice to anyone, and the line never acts as 911.
- A spoken disclaimer plays before every scenario (`domain/safety.py: DISCLAIMER`, `adapters/twilio/twiml.py`, `tests/test_twiml.py`).
- Any real-emergency or reality-check phrase makes the line break character, say "hang up and dial 9 1 1", and end (`safety.needs_break_character`, `tests/test_us8_safety_break.py`). For a phone call, the fixed notice is spoken by the signed TwiML callback after leaving Relay, not by the model (`tests/test_relay_ws.py`).
- Every caller line passes the advice and role guards before it is spoken (`safety.caller_line_violation`, `tests/test_safety.py`). A failed guard sends a fixed fallback line.
- Every debrief carries `safety.NOT_A_PROTOCOL`. `Scorecard.training_only` must be `True`; `Scenario.synthetic` must be `True` (`tests/test_models.py`).
- Ring me never calls emergency numbers or short codes (`safety.validate_ring_target`).
Any change to caller prompts, guards, disclaimers or debrief copy starts with a failing test.

## Three laws, each enforced by code
1. **Traceability to protocol and call moment:** every feedback item a trainee hears or reads cites a protocol card line (`data/protocol_card.csv`, `line_id`) and a call moment (`t_ms` + the trainee's own words). Enforced by `FeedbackItem` in `src/under150/domain/models.py` (non-missed items need evidence) and `tests/test_us6_debrief.py`. No feedback without a line.
2. **Hybrid intelligence:** the LLM writes Teresa's words only. Deterministic code decides everything scored: the event detector (`domain/detector.py`, rules first), the clock (`domain/clock.py`), the scenario state machine that holds the hidden truth (`domain/scenario.py`), and citations (`domain/citations.py`). The LLM never scores, never decides what Teresa knows, never sees unrevealed facts. Enforced by `tests/test_no_llm_in_domain.py`, `tests/test_us3_hidden_truth.py` and the release bar.
3. **Easier to demo than to explain:** a phone on speaker, a clock with lines at 90 s and 150 s, a caller who counts compressions out loud, a report that quotes the protocol line. Ring me and the browser simulator mean a judge never has to dial. Enforced by `tests/test_us2_ring_me.py`, `tests/test_us9_simulator.py` and `docs/DEMO_SCRIPT.md`.
