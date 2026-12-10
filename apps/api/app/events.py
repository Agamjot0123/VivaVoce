"""Spec 0 §3.7 — job progress events.

emit() stores a job_events row (the source of truth) and pokes the in-process broker so an SSE
stream in the same process wakes immediately; streams poll the table otherwise (D56).
"""
import asyncio
import json
from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.core import Job, JobEvent


class MemoryBroker:
    def __init__(self) -> None:
        self._subs: dict[str, set[asyncio.Queue]] = defaultdict(set)

    async def publish(self, channel: str, message: str) -> None:
        for q in list(self._subs.get(channel, ())):
            q.put_nowait(message)

    def subscribe(self, channel: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subs[channel].add(q)
        return q

    def unsubscribe(self, channel: str, q: asyncio.Queue) -> None:
        self._subs[channel].discard(q)


broker = MemoryBroker()


async def publish(channel: str, payload: dict) -> None:
    await broker.publish(channel, json.dumps(payload, default=str))


def event_to_dict(ev: JobEvent) -> dict:
    at = ev.at if ev.at and ev.at.tzinfo else (ev.at.replace(tzinfo=UTC) if ev.at else None)
    return {"job_id": ev.job_id, "seq": ev.seq, "step": ev.step, "label": ev.label, "status": ev.status,
            "detail": ev.detail or {}, "at": at.isoformat() if at else None}


async def emit(db: AsyncSession, job_id: str, step: str, label: str, status: str,
               detail: dict | None = None) -> dict:
    seq = (await db.scalar(select(func.coalesce(func.max(JobEvent.seq), 0)).where(JobEvent.job_id == job_id))) + 1
    ev = JobEvent(job_id=job_id, seq=seq, step=step, label=label, status=status, detail=detail or {},
                  at=datetime.now(UTC))
    db.add(ev)
    progress = (detail or {}).get("progress")
    if progress is not None:
        job = await db.get(Job, job_id)
        if job:
            job.progress = int(progress)
    await db.commit()
    payload = event_to_dict(ev)
    await publish(f"job:{job_id}", payload)
    return payload


async def publish_end(job_id: str, status: str) -> None:
    await publish(f"job:{job_id}", {"__end__": True, "status": status})
