"""Stretch S3 — Hinglish (code-mixed Hindi-English) answers."""
from app.ai import gateway, speech
from app.config import settings
from tests.conftest import login

VARS = {"question": "Q", "passage": "P", "key_points": "k1: x", "previous_answer": None, "transcript": "T"}


async def test_language_is_stored_and_kept_on_retake(client):
    await login(client, "student")
    sample = (await client.post("/api/v1/vivas/sample-report")).json()
    r = await client.post("/api/v1/vivas", json={"repo_url": sample["repo_url"], "language": "hinglish",
                                                 "report_document_id": sample["report_document_id"]})
    assert r.status_code == 202, r.text
    viva_id = r.json()["viva_id"]
    assert (await client.get(f"/api/v1/vivas/{viva_id}")).json()["language"] == "hinglish"
    retake = (await client.post(f"/api/v1/vivas/{viva_id}/retake", json={"mode": "practice"})).json()
    assert (await client.get(f"/api/v1/vivas/{retake['viva_id']}")).json()["language"] == "hinglish"
    bad = await client.post("/api/v1/vivas", json={"repo_url": sample["repo_url"], "language": "klingon",
                                                   "report_document_id": sample["report_document_id"]})
    assert bad.status_code == 422


def test_prompt_mentions_hinglish_only_when_asked():
    english = gateway.render("assess_answer", {**VARS, "hinglish": False})
    assert "Hinglish" not in english.user
    hinglish = gateway.render("assess_answer", {**VARS, "hinglish": True})
    assert "Hinglish" in hinglish.user and "copied exactly" in hinglish.user


async def test_hinglish_asr_uses_sarvam_codemix_and_whisper_autodetect(monkeypatch):
    seen = {}

    async def fake_wav(audio, mime):
        return audio, "audio/wav"

    async def fake_sarvam(audio, mime, language):
        seen["sarvam"] = language
        raise RuntimeError("down")             # fall through to Whisper

    async def fake_groq(audio, mime, language, prompt):
        seen["groq"] = language
        return speech.Transcript("haan, assign token row lock karta hai", "hi", "groq")

    monkeypatch.setattr(speech, "to_wav16k", fake_wav)
    monkeypatch.setattr(speech, "_sarvam", fake_sarvam)
    monkeypatch.setattr(speech, "_groq", fake_groq)
    monkeypatch.setattr(settings, "speech_provider", "sarvam")
    monkeypatch.setattr(settings, "sarvam_api_key", "k")
    monkeypatch.setattr(settings, "groq_api_key", "k")
    t = await speech.transcribe(b"unique-hinglish-audio", "audio/wav", "hinglish", providers=["sarvam", "groq", "mock"])
    assert seen == {"sarvam": "hinglish", "groq": None} and t.provider == "groq"
