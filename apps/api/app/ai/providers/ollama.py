"""Local Ollama (optional)."""

from app import http
from app.ai.providers.base import Usage
from app.config import settings


def available() -> bool:
    return bool(settings.ollama_url)


def model() -> str:
    return settings.ollama_model


async def generate_json(prompt: str, system: str, schema: dict, temperature: float, max_tokens: int) -> tuple[str, Usage]:
    body = {"model": settings.ollama_model, "stream": False, "format": schema,
            "options": {"temperature": temperature, "num_predict": max_tokens},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    c = http.client(timeout=settings.llm_timeout_s * 4)
    r = await c.post(f"{settings.ollama_url}/api/chat", json=body)
    r.raise_for_status()
    data = r.json()
    return data["message"]["content"], Usage(data.get("prompt_eval_count"), data.get("eval_count"))
