"""Gemini via REST (D37: httpx instead of the SDK)."""

from app import http
from app.ai.providers.base import Usage
from app.config import settings


def available() -> bool:
    return bool(settings.gemini_api_key)


def model() -> str:
    return settings.gemini_model


async def generate_json(prompt: str, system: str, schema: dict, temperature: float, max_tokens: int) -> tuple[str, Usage]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens,
                             "responseMimeType": "application/json"},
    }
    c = http.client(timeout=settings.llm_timeout_s)
    r = await c.post(url, json=body, headers={"x-goog-api-key": settings.gemini_api_key})
    r.raise_for_status()
    data = r.json()
    text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
    um = data.get("usageMetadata", {})
    return text, Usage(um.get("promptTokenCount"), um.get("candidatesTokenCount"))
