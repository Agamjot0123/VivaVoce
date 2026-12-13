"""Spec 0 §4.5 adapted by Spec 3 §5.4 (D12–D14): transcribe() and synthesize()."""
import asyncio
import base64
import hashlib
import io
import json
import re
import shutil
import tempfile
import wave
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import structlog

from app import http
from app.config import settings

log = structlog.get_logger()

# Spec 3 §10.1 — applied before TTS. Extend after auditioning the chosen voice.
PRONUNCIATION = {
    "SSE": "S S E", "JWT": "J W T", "OTP": "O T P", "API": "A P I", "ETA": "E T A", "SQL": "sequel",
    "FastAPI": "Fast A P I", "UUID": "U U I D", "HTTP": "H T T P", "JSON": "jason", "CRUD": "crud",
    "tsx": "T S X", "py": "pie", "SQLAlchemy": "sequel alchemy", "PostgreSQL": "postgres", "Redis": "reddis",
}


@dataclass
class Transcript:
    text: str
    language: str = "en"
    provider: str = "mock"
    segments: list[dict] = field(default_factory=list)


def pronounce(text: str) -> str:
    for k, v in PRONUNCIATION.items():
        text = re.sub(rf"\b{re.escape(k)}\b", v, text)
    return re.sub(r"(?<=\w)_(?=\w)", " ", text)


def _replay_file(kind: str, key: str, ext: str) -> Path:
    return settings.replay_dir / kind / f"{key}.{ext}"


async def to_wav16k(audio: bytes, mime: str) -> tuple[bytes, str]:
    """D08: convert with ffmpeg if installed; otherwise pass through."""
    if not shutil.which("ffmpeg"):
        return audio, mime
    with tempfile.TemporaryDirectory() as d:
        src, dst = Path(d) / "in", Path(d) / "out.wav"
        src.write_bytes(audio)
        proc = await asyncio.create_subprocess_exec("ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ac", "1",
                                                    "-ar", "16000", str(dst))
        await proc.wait()
        if proc.returncode == 0 and dst.exists():
            return dst.read_bytes(), "audio/wav"
    return audio, mime


SARVAM_MAX_SECONDS = 30   # Sarvam's real-time STT rejects longer clips with a 400


def wav_chunks(wav: bytes, seconds: int = 25) -> list[bytes]:
    """D13: split a PCM WAV into pieces Sarvam accepts. Non-WAV input (no ffmpeg) is returned whole.
    shortcut: fixed-length cuts can split a word at a boundary; use silence detection if transcripts suffer."""
    try:
        with wave.open(io.BytesIO(wav)) as w:
            params, rate, frames = w.getparams(), w.getframerate(), w.getnframes()
            if frames <= rate * (SARVAM_MAX_SECONDS - 1):
                return [wav]
            step, out = rate * seconds, []
            while chunk := w.readframes(step):
                buf = io.BytesIO()
                with wave.open(buf, "wb") as o:
                    o.setparams(params)
                    o.writeframes(chunk)
                out.append(buf.getvalue())
            return out
    except (wave.Error, EOFError):
        return [wav]


def _filename(mime: str) -> str:
    return {"audio/wav": "a.wav", "audio/mp4": "a.m4a", "audio/mpeg": "a.mp3", "audio/ogg": "a.ogg"}.get(
        mime.split(";")[0], "a.webm")


async def _groq(audio: bytes, mime: str, language: str | None, prompt: str | None) -> Transcript:
    data = {"model": settings.groq_asr_model, "response_format": "verbose_json"}
    if language:
        data["language"] = language
    if prompt:
        data["prompt"] = prompt[:800]
    c = http.client(timeout=60)
    r = await c.post("https://api.groq.com/openai/v1/audio/transcriptions",
                     headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                     data=data, files={"file": (_filename(mime), audio, mime.split(";")[0])})
    r.raise_for_status()
    j = r.json()
    segs = [{"start": s["start"], "end": s["end"], "text": s["text"]} for s in j.get("segments", [])]
    return Transcript(j.get("text", "").strip(), j.get("language", language or "en"), "groq", segs)


async def _sarvam(audio: bytes, mime: str, language: str | None) -> Transcript:
    lang = {"en": "en-IN", "hi": "hi-IN", "ta": "ta-IN", "hinglish": "hi-IN"}.get(language or "", "unknown")
    # D69: "translit" keeps Hinglish in Latin script; "codemix" returned Devanagari, which never matches key points
    mode = "translit" if language == "hinglish" else "transcribe"
    c = http.client(timeout=60)

    async def one(piece: bytes) -> dict:
        r = await c.post("https://api.sarvam.ai/speech-to-text",
                         headers={"api-subscription-key": settings.sarvam_api_key},
                         data={"model": settings.sarvam_stt_model, "language_code": lang, "mode": mode},
                         files={"file": (_filename(mime), piece, mime.split(";")[0])})
        r.raise_for_status()
        return r.json()

    pieces = wav_chunks(audio) if mime.startswith("audio/wav") else [audio]
    parts = await asyncio.gather(*(one(p) for p in pieces))
    text = " ".join(j.get("transcript", "").strip() for j in parts).strip()
    return Transcript(text, parts[0].get("language_code", lang), "sarvam")


async def transcribe(audio: bytes, mime: str, language: str | None = "en", *, prompt: str | None = None,
                     providers: list[str] | None = None) -> Transcript:
    key = hashlib.sha256(audio).hexdigest()
    rf = _replay_file("asr", key, "json")
    if rf.exists():
        j = json.loads(rf.read_text())
        return Transcript(j["text"], j.get("language", "en"), j.get("provider", "replay"))
    # SPEECH_PROVIDER=mock means no server speech-to-text, whatever keys or provider list the caller has
    order = ["mock"] if settings.speech_provider == "mock" else providers or [settings.speech_provider, "groq", "mock"]
    wav, wav_mime = await to_wav16k(audio, mime)
    for name in dict.fromkeys(order):
        try:
            if name == "groq" and settings.groq_api_key:
                t = await _groq(wav, wav_mime, None if language == "hinglish" else language, prompt)   # Whisper auto-detects
            elif name == "sarvam" and settings.sarvam_api_key:
                t = await _sarvam(wav, wav_mime, language)
            elif name == "mock":
                t = Transcript("", language or "en", "mock")          # D14
            else:
                continue
        except Exception as e:  # noqa: BLE001
            log.warning("asr_failed", provider=name, error=str(e)[:300])
            continue
        if settings.ai_record and t.provider != "mock":
            rf.parent.mkdir(parents=True, exist_ok=True)
            rf.write_text(json.dumps({"text": t.text, "language": t.language, "provider": t.provider}))
        return t
    return Transcript("", language or "en", "mock")


def _split(text: str, limit: int = 450) -> list[str]:
    sents = re.split(r"(?<=[.!?])\s+", text)
    out, cur = [], ""
    for s in sents:
        if len(cur) + len(s) + 1 > limit and cur:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    return [*out, cur] if cur else out


def sniff_audio_mime(data: bytes) -> str:
    return "audio/wav" if data[:4] == b"RIFF" else "audio/mpeg"


async def synthesize(text: str, language: str = "en", voice: str | None = None) -> bytes | None:
    """Returns audio bytes (MP3 or WAV), or None → client uses speechSynthesis (D14)."""
    voice = voice or settings.sarvam_en_voice
    spoken = pronounce(text)
    key = hashlib.sha256(f"{voice}|{spoken}".encode()).hexdigest()
    for ext in ("mp3", "wav"):
        rf = _replay_file("tts", key, ext)
        if rf.exists():
            return rf.read_bytes()
    if settings.speech_provider != "sarvam" or not settings.sarvam_api_key:
        return None
    chunks: list[bytes] = []
    try:
        c = http.client(timeout=30)
        for part in _split(spoken):
            r = await c.post("https://api.sarvam.ai/text-to-speech",
                             headers={"api-subscription-key": settings.sarvam_api_key},
                             json={"text": part, "language_code": "en-IN", "speaker": voice,
                                   "model": settings.sarvam_tts_model, "pace": 1.0})
            r.raise_for_status()
            chunks.extend(base64.b64decode(a) for a in r.json().get("audios", []))
    except Exception as e:  # noqa: BLE001
        body = e.response.text[:300] if isinstance(e, httpx.HTTPStatusError) else ""   # Sarvam says what was wrong
        log.warning("tts_failed", error=str(e)[:300], body=body)
        return None
    if not chunks:
        return None
    audio = chunks[0] if len(chunks) == 1 else b"".join(chunks)
    if settings.ai_record:
        rf = _replay_file("tts", key, "wav" if sniff_audio_mime(audio) == "audio/wav" else "mp3")
        rf.parent.mkdir(parents=True, exist_ok=True)
        rf.write_bytes(audio)
    return audio
