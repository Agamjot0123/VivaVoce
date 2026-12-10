from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import settings
from app.db import SessionLocal

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz():
    db_ok = True
    try:
        async with SessionLocal() as db:
            await db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False
    redis_ok: bool | None = None
    if settings.redis_url:
        try:
            import redis.asyncio as aioredis
            async with aioredis.from_url(settings.redis_url) as r:   # healthchecks run every few seconds: close it
                redis_ok = bool(await r.ping())
        except Exception:  # noqa: BLE001
            redis_ok = False
    body = {"status": "ok" if db_ok and redis_ok is not False else "degraded", "db": db_ok, "redis": redis_ok,
            "ai_provider": settings.ai_provider, "speech_provider": settings.speech_provider,
            "demo_mode": settings.demo_mode, "jobs_mode": settings.jobs_mode, "version": "0.1.0"}
    return JSONResponse(body, status_code=200 if body["status"] == "ok" else 503)
