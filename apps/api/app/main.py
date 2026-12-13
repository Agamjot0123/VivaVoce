"""VivaVoce API — app factory (Spec 0 §2, §3)."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.pipelines.viva  # noqa: F401 — registers job tasks
from app.config import settings
from app.db import create_all
from app.errors import install_handlers
from app.jobs import drain
from app.logging import RequestIdMiddleware, setup_logging
from app.pipelines.viva import recover_interrupted
from app.routers import auth, documents, health, jobs, people, product
from app.seed_data import demo_reset_loop
from app.services.accounts import ensure_admin


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.is_sqlite:            # D01: local dev convenience; Postgres uses `alembic upgrade head`
        await create_all()
    if settings.jobs_mode != "arq":   # in-process jobs can't outlive the process that ran them
        # shortcut: assumes one API process; with several, run jobs on arq (the worker owns them)
        await recover_interrupted()
    await ensure_admin()
    resetter = None
    if settings.demo_mode and settings.env in ("demo", "prod") and settings.demo_reset_hours > 0:
        resetter = asyncio.create_task(demo_reset_loop())
    yield
    if resetter:
        resetter.cancel()
    await drain()


def create_app() -> FastAPI:
    setup_logging(settings.log_level)
    app = FastAPI(title="VivaVoce API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Request-ID"])
    install_handlers(app)
    for r in (health.router, auth.router, documents.router, jobs.router, people.router, product.router):
        app.include_router(r)
    return app


app = create_app()
