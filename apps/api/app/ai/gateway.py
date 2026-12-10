"""Spec 0 §4.1 — the single AI interface. No other module calls an LLM provider.

complete(): load prompt → redact → hash → replay → budget → providers in order (one repair call each)
→ circuit breaker → log ai_calls → (record) → return validated model.
The final fallback is a task-specific deterministic mock supplied by the caller (D11).
"""
import asyncio
import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

import httpx
import structlog
import yaml
from jinja2 import Environment, StrictUndefined
from pydantic import BaseModel, ValidationError

from app.ai.providers import gemini, groq, ollama
from app.ai.redact import redact
from app.config import settings
from app.errors import BudgetExceeded, ProviderError

log = structlog.get_logger()
PROMPTS_DIR = Path(__file__).parent / "prompts"
PROVIDERS = {"gemini": gemini, "groq": groq, "ollama": ollama}
_jinja = Environment(undefined=StrictUndefined, autoescape=False, keep_trailing_newline=True)
_budget: dict[str, int] = {}
_cb: dict[str, dict] = {}


@dataclass
class Prompt:
    task: str
    version: str
    system: str
    user: str


TRANSIENT = {429, 500, 502, 503, 504}


async def _with_retry(call, wait: float = 2.0):
    """Retry once after a short wait when the provider is briefly overloaded or rate-limited (503/429)."""
    try:
        return await call()
    except httpx.HTTPStatusError as e:
        if e.response.status_code not in TRANSIENT:
            raise
        retry_after = e.response.headers.get("retry-after", "")
        await asyncio.sleep(min(float(retry_after), 10.0) if retry_after.replace(".", "", 1).isdigit() else wait)
        return await call()


@lru_cache
def load_prompt(task: str) -> tuple[str, str, str]:
    """Return (version, system_template, user_template) from the highest <task>.v<N>.md."""
    files = sorted(PROMPTS_DIR.glob(f"{task}.v*.md"), key=lambda p: int(re.search(r"\.v(\d+)\.md$", p.name).group(1)))
    if not files:
        raise FileNotFoundError(f"No prompt file for task {task!r}")
    raw = files[-1].read_text()
    meta: dict = {}
    if raw.startswith("---"):
        _, fm, raw = raw.split("---", 2)
        meta = yaml.safe_load(fm) or {}
    system, _, user = raw.partition("USER:")
    system = system.replace("SYSTEM:", "", 1).strip()
    return str(meta.get("version", 1)), system, user.strip()


def render(task: str, variables: dict) -> Prompt:
    version, sys_t, user_t = load_prompt(task)
    clean = {k: (redact(v) if isinstance(v, str) and not k.endswith("_raw_ok") else v) for k, v in variables.items()}
    return Prompt(task, version, _template(sys_t).render(**clean).strip(), _template(user_t).render(**clean).strip())


@lru_cache
def _template(source: str):
    return _jinja.from_string(source)


def input_hash(p: Prompt, schema: type[BaseModel]) -> str:
    h = hashlib.sha256()
    for part in (p.task, p.version, p.system, p.user, json.dumps(schema.model_json_schema(), sort_keys=True)):
        h.update(part.encode())
    return h.hexdigest()


def _system_with_schema(system: str, schema: type[BaseModel]) -> str:
    return (f"{system}\n\nReturn only JSON that validates against this JSON schema:\n"
            f"{json.dumps(schema.model_json_schema())}")


def _extract_json(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    return text


def _cb_open(name: str) -> bool:
    st = _cb.get(name)
    return bool(st and st.get("open_until", 0) > time.time())


def _cb_record(name: str, ok: bool) -> None:
    st = _cb.setdefault(name, {"fails": [], "open_until": 0})
    if ok:
        st["fails"] = []
        return
    now = time.time()
    st["fails"] = [t for t in st["fails"] if now - t < 60] + [now]
    if len(st["fails"]) >= 3:
        st["open_until"] = now + 120


async def _log_call(task: str, version: str, provider: str, model: str, ihash: str, latency_ms: int, ok: bool,
                    error: str | None = None, replayed: bool = False, usage=None) -> None:
    try:
        from app.db import SessionLocal
        from app.models.core import AiCall
        async with SessionLocal() as db:
            db.add(AiCall(task=task, prompt_version=version, provider=provider, model=model, input_hash=ihash,
                          input_tokens=getattr(usage, "input_tokens", None),
                          output_tokens=getattr(usage, "output_tokens", None),
                          latency_ms=latency_ms, ok=ok, error=error, replayed=replayed))
            await db.commit()
    except Exception as e:  # noqa: BLE001 — logging must never break a request
        log.warning("ai_call_log_failed", error=str(e))


def replay_path(ihash: str) -> Path:
    return settings.replay_dir / f"{ihash}.json"


def write_replay(ihash: str, task: str, version: str, provider: str, model: str, output: dict) -> None:
    p = replay_path(ihash)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"task": task, "version": version, "provider": provider, "model": model,
                             "output": output}, indent=1))


async def complete(task: str, schema: type[BaseModel], variables: dict, *, temperature: float = 0.0,
                   max_output_tokens: int = 2048, mock: Callable[[], dict] | None = None,
                   smaller: dict | None = None) -> BaseModel:
    """smaller: variables for a trimmed prompt, sent to a provider that rejects the full one as too large (413)."""
    p = render(task, variables)
    ihash = input_hash(p, schema)
    start = time.perf_counter()

    # Replay
    rp = replay_path(ihash)
    if rp.exists() and (settings.ai_provider == "mock" or settings.demo_mode or task in settings.ai_replay_tasks):
        obj = schema.model_validate(json.loads(rp.read_text())["output"])
        ms = int((time.perf_counter() - start) * 1000)
        await _log_call(task, p.version, "replay", "replay", ihash, ms, True, replayed=True)
        return obj

    # Budget
    key = date.today().isoformat()
    _budget[key] = _budget.get(key, 0) + (len(p.system) + len(p.user)) // 4
    over_budget = _budget[key] > settings.llm_daily_token_budget
    if over_budget and not settings.demo_mode:
        raise BudgetExceeded()

    # mock means offline: fallbacks only back up a real provider (else a Groq key would be called in mock mode)
    real = not over_budget and settings.ai_provider != "mock"
    order = list(dict.fromkeys([settings.ai_provider, *settings.ai_fallbacks])) if real else []
    system = _system_with_schema(p.system, schema)
    small = render(task, smaller) if smaller else None

    async def ask(mod, user: str, system: str):
        text, usage = await _with_retry(lambda: mod.generate_json(user, system, schema.model_json_schema(),
                                                                  temperature, max_output_tokens))
        try:
            return schema.model_validate_json(_extract_json(text)), usage
        except ValidationError as ve:
            repair = (f"Return only JSON that validates against this schema. Errors: {ve.errors()[:5]} "
                      f"Previous output: {text[:4000]}")
            text, usage = await mod.generate_json(repair, system, schema.model_json_schema(), 0.0, max_output_tokens)
            return schema.model_validate_json(_extract_json(text)), usage

    errors: list[str] = []
    for name in order:
        mod = PROVIDERS.get(name)
        if mod is None or not mod.available() or _cb_open(name):
            continue
        t0 = time.perf_counter()
        try:
            try:
                obj, usage = await ask(mod, p.user, system)
            except httpx.HTTPStatusError as e:
                if e.response.status_code != 413 or small is None:
                    raise
                log.info("ai_prompt_trimmed", task=task, provider=name)
                obj, usage = await ask(mod, small.user, _system_with_schema(small.system, schema))
        except Exception as e:  # noqa: BLE001
            ms = int((time.perf_counter() - t0) * 1000)
            _cb_record(name, False)
            errors.append(f"{name}: {e}")
            await _log_call(task, p.version, name, mod.model(), ihash, ms, False, error=str(e)[:500])
            continue
        _cb_record(name, True)
        ms = int((time.perf_counter() - t0) * 1000)
        await _log_call(task, p.version, name, mod.model(), ihash, ms, True, usage=usage)
        if settings.ai_record:
            write_replay(ihash, task, p.version, name, mod.model(), obj.model_dump())
        return obj

    # Task mock (D11) — always last
    if mock is not None:
        obj = schema.model_validate(mock())
        ms = int((time.perf_counter() - start) * 1000)
        await _log_call(task, p.version, "mock", "task-mock", ihash, ms, True)
        return obj
    raise ProviderError(detail="All AI providers failed", task=task, errors=errors[:3])

