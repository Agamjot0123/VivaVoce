"""AI_PROVIDER=mock / SPEECH_PROVIDER=mock never call a real service, even when API keys are set."""
from app.ai import gateway, speech
from app.ai.providers import groq
from app.config import settings
from app.schemas.product import Assessment

VARS = {"question": "Q", "passage": "P", "key_points": "k1: x", "previous_answer": None, "transcript": "T",
        "hinglish": False}
MOCK = {"classification": "vague", "points": [], "follow_up_question": None, "feedback": "f"}


async def test_mock_ai_ignores_fallback_keys(monkeypatch):
    calls = []

    async def spy(*a, **k):                     # the gateway swallows provider errors, so count calls instead
        calls.append(1)
        raise RuntimeError("down")

    monkeypatch.setattr(settings, "groq_api_key", "k")
    monkeypatch.setattr(groq, "generate_json", spy)
    out = await gateway.complete("assess_answer", Assessment, {**VARS, "transcript": "offline check"}, mock=lambda: MOCK)
    assert out.classification == "vague" and calls == []


async def test_mock_speech_ignores_keys_and_provider_list(monkeypatch):
    calls = []

    async def spy(*a, **k):                     # transcribe also falls back on errors, so count calls
        calls.append(1)
        raise RuntimeError("down")

    async def fake_wav(audio, mime):
        return audio, "audio/wav"

    monkeypatch.setattr(settings, "groq_api_key", "k")
    monkeypatch.setattr(speech, "_groq", spy)
    monkeypatch.setattr(speech, "to_wav16k", fake_wav)
    t = await speech.transcribe(b"offline-audio", "audio/wav", "en", providers=["groq", "sarvam", "mock"])
    assert t.provider == "mock" and t.text == "" and calls == []
