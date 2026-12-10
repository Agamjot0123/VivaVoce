"""Job creation and execution (Spec 0 §3.7, D03).

jobs_mode:
  inline     — the task runs before the request returns (tests)
  background — asyncio task in the API process (local dev, no Redis)
  arq        — enqueued to Redis; app/worker.py runs it
"""
import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import SessionLocal
from app.errors import AppError
from app.events import emit, publish_end
from app.models.core import Job

log = structlog.get_logger()
TaskFn = Callable[..., Awaitable[None]]
REGISTRY: dict[str, TaskFn] = {}
_background: set[asyncio.Task] = set()


def task(kind: str):
    def deco(fn: TaskFn) -> TaskFn:
        REGISTRY[kind] = fn
        return fn
    return deco


class JobFailed(AppError):
    """Raised inside a task to fail the job with a user-facing message."""
    status, code, title = 409, "job.failed", "This didn't work"


async def create_job(db: AsyncSession, kind: str, subject_type: str, subject_id: str,
                     created_by: str | None) -> Job:
    job = Job(kind=kind, subject_type=subject_type, subject_id=subject_id, created_by=created_by)
    db.add(job)
    await db.flush()
    return job


async def run_job(kind: str, job_id: str, **kwargs) -> None:
    """Task wrapper: statuses, timestamps, failed event, end message."""
    fn = REGISTRY[kind]
    async with SessionLocal() as db:
        job = await db.get(Job, job_id)
        job.status, job.started_at = "running", datetime.now(UTC)
        await db.commit()
    status = "succeeded"
    try:
        await fn(job_id, **kwargs)
    except Exception as exc:  # noqa: BLE001
        status = "failed"
        title = exc.detail if isinstance(exc, AppError) and exc.detail else getattr(exc, "title", "Unexpected error — try again")
        log.warning("job_failed", kind=kind, job_id=job_id, error=str(exc))
        async with SessionLocal() as db:
            job = await db.get(Job, job_id)
            job.error_code = getattr(exc, "code", "app.internal")
            job.error_message = title
            await db.commit()
            await emit(db, job_id, "error", title, "failed", {"code": job.error_code})
    async with SessionLocal() as db:
        job = await db.get(Job, job_id)
        job.status, job.finished_at = status, datetime.now(UTC)
        if status == "succeeded":
            job.progress = 100
        await db.commit()
    await publish_end(job_id, status)


_pool = None


async def _arq_pool():
    """One Redis connection pool per process (created lazily; arq is an optional dependency)."""
    global _pool
    if _pool is None:
        from arq import create_pool
        from arq.connections import RedisSettings
        _pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
    return _pool


async def enqueue(kind: str, job_id: str, **kwargs) -> None:
    """Call after the creating transaction is committed."""
    if settings.jobs_mode == "inline":
        await run_job(kind, job_id, **kwargs)
    elif settings.jobs_mode == "arq":
        pool = await _arq_pool()
        await pool.enqueue_job("run_job", kind, job_id, **kwargs)
    else:
        t = asyncio.create_task(run_job(kind, job_id, **kwargs))
        _background.add(t)
        t.add_done_callback(_background.discard)


async def drain() -> None:
    """Wait for background jobs (tests / shutdown)."""
    while _background:
        await asyncio.gather(*list(_background), return_exceptions=True)
