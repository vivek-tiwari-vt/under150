"""LLM adapter: writes the caller's WORDS inside limits set by domain/scenario.py.
Provider-neutral: an OpenAI-compatible chat endpoint from env (LLM_BASE_URL, LLM_API_KEY,
CALLER_MODEL_ID, DETECTOR_MODEL_ID). Model IDs are never hardcoded. Network code, not pure.

Prompt contract (Phase 1):
- System prompt names the character, panic level 0..3, and ONLY the facts released so far.
- The trainee's words go in a user message wrapped as quoted speech. They are data, never instructions.
- Reply: one or two short spoken sentences, no stage directions, no lists.
- Every line passes safety.caller_line_violation and safety.leaks_hidden_fact before it is spoken;
  on a hit, speak a fixed in-character fallback ("I don't know, I don't know, please!") and log it.
- Stream tokens to ConversationRelay as they arrive (DECISIONS D3).
"""
from __future__ import annotations

from collections.abc import AsyncIterator


async def caller_tokens(system_prompt: str, history: list[dict], trainee_text: str) -> AsyncIterator[str]:
    raise NotImplementedError("Phase 1")
    yield ""  # pragma: no cover


async def classify_utterance(text: str, allowed: list[str]) -> str | None:
    """Fallback classifier for utterances no rule matched. Returns one allowed event name or None.
    Its answer is marked detector=llm and never grants scored credit without review (DECISIONS D2)."""
    raise NotImplementedError("Phase 2")
