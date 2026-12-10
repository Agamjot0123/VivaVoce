import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="vivavoce-test-")
os.environ.update({
    # TEST_DATABASE_URL runs the suite on Postgres (CI); default is a throwaway SQLite file
    "DATABASE_URL": os.environ.get("TEST_DATABASE_URL") or f"sqlite+aiosqlite:///{_tmp}/test.db",
    "UPLOAD_DIR": f"{_tmp}/uploads",
    "JOBS_MODE": "inline",
    "AI_PROVIDER": "mock",
    "SPEECH_PROVIDER": "mock",
    "DEMO_MODE": "true",
    "ENV": "test",
    "GEMINI_API_KEY": "", "GROQ_API_KEY": "", "SARVAM_API_KEY": "", "OLLAMA_URL": "",
})

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.db import Base, create_all, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.seed_data import seed_all  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
async def seeded():
    if not engine.url.drivername.startswith("sqlite"):     # a reused Postgres DB: start clean
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
    await create_all()
    await seed_all()
    yield


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def login(c: AsyncClient, role: str) -> dict:
    r = await c.post("/api/v1/auth/demo", json={"role": role})
    assert r.status_code == 200, r.text
    return r.json()
