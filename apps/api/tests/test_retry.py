"""Providers get one retry on a transient error (503/429) before the gateway falls back."""
import httpx
import pytest

from app.ai import gateway


def _err(status: int, headers: dict | None = None) -> httpx.HTTPStatusError:
    req = httpx.Request("POST", "https://x")
    return httpx.HTTPStatusError("e", request=req, response=httpx.Response(status, headers=headers, request=req))


async def test_transient_error_is_retried_once():
    calls = []

    async def call():
        calls.append(1)
        if len(calls) == 1:
            raise _err(503, {"retry-after": "0"})
        return "ok"

    assert await gateway._with_retry(call, wait=0) == "ok" and len(calls) == 2


async def test_permanent_error_is_not_retried():
    calls = []

    async def call():
        calls.append(1)
        raise _err(413)

    with pytest.raises(httpx.HTTPStatusError):
        await gateway._with_retry(call, wait=0)
    assert len(calls) == 1


async def test_too_large_prompt_is_retried_trimmed(monkeypatch):
    """Groq rejects an over-size request with 413: the gateway resends the caller's smaller prompt to it."""
    from app.ai.providers import groq
    from app.config import settings
    from app.schemas.product import Assessment
    sent = []

    async def fake(prompt, *a):
        sent.append(prompt)
        if "LONG" in prompt:
            raise _err(413)
        return '{"classification": "specific", "points": [], "follow_up_question": null, "feedback": "ok"}', None

    vars_ = {"question": "Q", "passage": "P", "key_points": "k1: x", "previous_answer": None, "hinglish": False}
    monkeypatch.setattr(settings, "ai_provider", "groq")
    monkeypatch.setattr(settings, "ai_fallbacks", [])
    monkeypatch.setattr(settings, "groq_api_key", "k")
    monkeypatch.setattr(groq, "generate_json", fake)
    out = await gateway.complete("assess_answer", Assessment, {**vars_, "transcript": "LONG trim-test"},
                                 smaller={**vars_, "transcript": "short trim-test"})
    assert out.classification == "specific" and len(sent) == 2 and "short trim-test" in sent[1]
