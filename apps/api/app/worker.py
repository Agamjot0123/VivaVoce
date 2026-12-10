"""arq worker (D03): `arq app.worker.WorkerSettings`. Used when JOBS_MODE=arq and REDIS_URL is set
(docker-compose). Runs exactly the same task functions as the in-process runner."""
from arq.connections import RedisSettings

import app.pipelines.viva  # noqa: F401 — registers job tasks
from app.config import settings
from app.jobs import run_job as _run_job
from app.logging import setup_logging


async def run_job(_ctx: dict, kind: str, job_id: str, **kwargs) -> None:
    await _run_job(kind, job_id, **kwargs)


async def startup(_ctx: dict) -> None:
    setup_logging(settings.log_level)


class WorkerSettings:
    functions = [run_job]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(settings.redis_url or "redis://localhost:6379/0")
    max_jobs = 10
    job_timeout = 300          # prepare_viva fetches a repo and plans with an LLM
    max_tries = 1              # tasks report their own failure events; a retry would duplicate them
