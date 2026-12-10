"""Groq via its OpenAI-compatible endpoint."""

from app import http
from app.ai.providers.base import Usage
from app.config import settings

BASE = "https://api.groq.com/openai/v1"


def available() -> bool:
    return bool(settings.groq_api_key)


def model() -> str:
    return settings.groq_model


async def generate_json(prompt: str, system: str, schema: dict, temperature: float, max_tokens: int) -> tuple[str, Usage]:
    body = {"model": settings.groq_model, "temperature": temperature, "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    c = http.client(timeout=settings.llm_timeout_s)
    r = await c.post(f"{BASE}/chat/completions", json=body,
                     headers={"Authorization": f"Bearer {settings.groq_api_key}"})
    r.raise_for_status()
    data = r.json()
    u = data.get("usage", {})
    return data["choices"][0]["message"]["content"], Usage(u.get("prompt_tokens"), u.get("completion_tokens"))
