"""VivaVoce API — app factory (Spec 0 §2, §3)."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import app.pipelines.viva  # noqa: F401 — registers job tasks
from app.config import settings
from app.db import create_all
from app.errors import install_handlers
from app.jobs import drain
from app.logging import RequestIdMiddleware, setup_logging
from app.routers import auth, documents, health, jobs, product


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.is_sqlite:            # D01: local dev convenience; Postgres uses `alembic upgrade head`
        await create_all()
    yield
    await drain()


def create_app() -> FastAPI:
    setup_logging(settings.log_level)
    app = FastAPI(title="VivaVoce API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Request-ID"])
    install_handlers(app)
    for r in (health.router, auth.router, documents.router, jobs.router, product.router):
        app.include_router(r)
    return app


app = create_app()
