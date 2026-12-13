import asyncio
import os

from sqlalchemy.ext.asyncio import create_async_engine

from alembic import context
from app.config import async_db_url, settings
from app.db import Base
from app.models import core, product  # noqa: F401

CORE = {"users", "documents", "file_blobs", "jobs", "job_events", "audit_log", "ai_calls"}
SCOPE = os.getenv("MIGRATION_SCOPE")      # used only when autogenerating: "core" | "product"
target_metadata = Base.metadata


def include_object(obj, name, type_, reflected, compare_to):
    if type_ != "table" or not SCOPE:
        return True
    return (name in CORE) == (SCOPE == "core")


def do_run(connection):
    context.configure(connection=connection, target_metadata=target_metadata, include_object=include_object,
                      render_as_batch=connection.dialect.name == "sqlite")
    with context.begin_transaction():
        context.run_migrations()


async def run_online():
    engine = create_async_engine(async_db_url(os.getenv("DATABASE_URL") or settings.database_url))
    async with engine.connect() as conn:
        await conn.run_sync(do_run)
    await engine.dispose()


asyncio.run(run_online())
