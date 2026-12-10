"""GET /jobs/{id} and the SSE stream /jobs/{id}/events (Spec 0 §3.7–3.8)."""
import asyncio
import json

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.config import settings
from app.db import SessionLocal, get_db
from app.deps import current_user
from app.errors import NotFound
from app.events import broker, event_to_dict
from app.models.core import Job, JobEvent, User

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


async def _job_for(db: AsyncSession, job_id: str, user: User) -> Job:
    """Only the job's creator (or an instructor) may see it; others get 404, like vivas (§9.2)."""
    job = await db.get(Job, job_id)
    if not job or (job.created_by != user.id and user.role != "instructor"):
        raise NotFound()
    return job


async def _events_after(db: AsyncSession, job_id: str, seq: int) -> list[JobEvent]:
    return list((await db.scalars(select(JobEvent).where(JobEvent.job_id == job_id, JobEvent.seq > seq)
                                  .order_by(JobEvent.seq))).all())


@router.get("/{job_id}")
async def get_job(job_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    job = await _job_for(db, job_id, user)
    events = await _events_after(db, job_id, 0)
    return {"id": job.id, "kind": job.kind, "status": job.status, "progress": job.progress,
            "error_code": job.error_code, "error_message": job.error_message,
            "events": [event_to_dict(e) for e in events]}


@router.get("/{job_id}/events")
async def job_events(job_id: str, user: User = Depends(current_user)):
    async with SessionLocal() as db:
        await _job_for(db, job_id, user)

    async def stream():
        # The database is the source of truth, so this works when the job runs in another process
        # (arq worker, polled every second). In-process jobs wake the loop through the broker, so the
        # poll there is only a slow safety net.
        poll = 1.0 if settings.jobs_mode == "arq" else 5.0
        channel = f"job:{job_id}"
        q = broker.subscribe(channel)
        last_seq, idle = 0, 0.0
        try:
            while True:
                async with SessionLocal() as db:
                    # status first: once a job is finished, every event it emitted is already stored
                    status = (await db.get(Job, job_id)).status
                    new = await _events_after(db, job_id, last_seq)
                for ev in new:
                    last_seq = ev.seq
                    yield {"event": "step", "data": json.dumps(event_to_dict(ev))}
                if status in ("succeeded", "failed"):
                    yield {"event": "end", "data": json.dumps({"status": status})}
                    return
                try:
                    await asyncio.wait_for(q.get(), timeout=poll)
                    idle = 0.0
                except TimeoutError:
                    idle += poll
                    if idle >= 15:
                        idle = 0.0
                        yield {"comment": "heartbeat"}
        finally:
            broker.unsubscribe(channel, q)

    return EventSourceResponse(stream(), ping=None)
