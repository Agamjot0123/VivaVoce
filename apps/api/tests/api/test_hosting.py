"""Safeguards for a shared deployment (D75)."""
import pytest

from app.config import DEFAULT_SECRET, Settings, settings
from app.routers import auth

STUDENT = {"email": "arjun@demo.vivavoce.app", "password": "demo1234"}


@pytest.mark.parametrize("secret", [DEFAULT_SECRET, "short"])
def test_hosted_env_refuses_weak_jwt_secret(secret):
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(env="prod", jwt_secret=secret)
    Settings(env="dev", jwt_secret=secret)                 # local dev keeps working
    Settings(env="prod", jwt_secret="x" * 40)


async def test_login_locks_after_repeated_failures(client):
    email = "limit@example.test"
    for _ in range(auth.MAX_FAILURES):
        r = await client.post("/api/v1/auth/login", json={"email": email, "password": "wrong"})
        assert r.status_code == 401
    r = await client.post("/api/v1/auth/login", json={"email": email.upper(), "password": "wrong"})
    assert r.status_code == 429 and r.json()["code"] == "auth.too_many_attempts"
    auth._failures.clear()


async def test_demo_accounts_cannot_sign_in_when_demo_mode_is_off(client, monkeypatch):
    monkeypatch.setattr(settings, "env", "prod")
    monkeypatch.setattr(settings, "demo_mode", False)
    r = await client.post("/api/v1/auth/login", json=STUDENT)
    assert r.status_code == 401
    monkeypatch.setattr(settings, "demo_mode", True)
    r = await client.post("/api/v1/auth/login", json=STUDENT)
    assert r.status_code == 200


async def test_create_user_script(client, monkeypatch):
    from scripts.create_user import main
    monkeypatch.setenv("VIVAVOCE_PASSWORD", "a-long-password")
    await main("New.Prof@Uni.test", "New Prof", "instructor")
    r = await client.post("/api/v1/auth/login", json={"email": "new.prof@uni.test", "password": "a-long-password"})
    assert r.status_code == 200 and r.json()["role"] == "instructor"


def test_neon_style_urls_become_asyncpg():
    from app.config import async_db_url
    assert async_db_url("postgresql://u:p@ep-x.neon.tech/db?sslmode=require&channel_binding=require") \
        == "postgresql+asyncpg://u:p@ep-x.neon.tech/db?ssl=require"
    assert async_db_url("postgres://u:p@h:5432/db").startswith("postgresql+asyncpg://u:p@h:5432/db")
    assert async_db_url("sqlite+aiosqlite:///x.db") == "sqlite+aiosqlite:///x.db"


async def test_files_live_in_the_database_and_serve_ranges(client):
    from tests.conftest import login
    await login(client, "student")
    pdf = (await client.post("/api/v1/vivas/sample-report")).json()
    again = (await client.post("/api/v1/vivas/sample-report")).json()       # same bytes: one blob, two documents
    assert again["report_document_id"] != pdf["report_document_id"]
    url = f"/api/v1/documents/{pdf['report_document_id']}/file"
    whole = await client.get(url)
    assert whole.status_code == 200 and whole.content.startswith(b"%PDF") and len(whole.content) == pdf["bytes"]
    part = await client.get(url, headers={"Range": "bytes=0-3"})
    assert part.status_code == 206 and part.content == b"%PDF"
    assert part.headers["content-range"] == f"bytes 0-3/{pdf['bytes']}"
    tail = await client.get(url, headers={"Range": "bytes=-5"})
    assert tail.content == whole.content[-5:]
    assert (await client.get(url, headers={"Range": f"bytes={pdf['bytes']}-"})).status_code == 416


async def test_instructor_adds_people_who_can_sign_in_and_change_password(client):
    from app.db import SessionLocal
    from app.services.accounts import upsert_user
    from tests.conftest import login
    await login(client, "instructor")
    probe = {"email": "x@uni.test", "name": "X", "role": "student", "password": "long-enough"}
    assert (await client.post("/api/v1/people", json=probe)).status_code == 403       # demo instructor
    async with SessionLocal() as db:
        await upsert_user(db, email="prof@uni.test", name="Prof", role="instructor", password="prof-pass-1")
        await upsert_user(db, email="colleague@uni.test", name="Colleague", role="instructor", password="their-pass")
        await db.commit()
    r = await client.post("/api/v1/auth/login", json={"email": "prof@uni.test", "password": "prof-pass-1"})
    assert r.status_code == 200
    colleague = {**probe, "email": "colleague@uni.test", "role": "instructor"}
    assert (await client.post("/api/v1/people", json=colleague)).status_code == 403    # can't reset a colleague
    myself = {**probe, "email": "prof@uni.test", "role": "student"}
    assert (await client.post("/api/v1/people", json=myself)).status_code == 422       # can't demote yourself
    new = {"email": "Riya@Uni.test", "name": "Riya", "role": "student", "password": "first-pass"}
    r = await client.post("/api/v1/people", json=new)
    assert r.status_code == 201 and r.json()["email"] == "riya@uni.test"
    assert (await client.post("/api/v1/people", json={**new, "password": "short"})).status_code == 422
    assert (await client.post("/api/v1/people", json={**new, "email": "nope"})).status_code == 422
    demo = {**new, "email": "arjun@demo.vivavoce.app"}
    assert (await client.post("/api/v1/people", json=demo)).status_code == 403
    assert any(p["email"] == "riya@uni.test" for p in (await client.get("/api/v1/people")).json())

    r = await client.post("/api/v1/auth/login", json={"email": "riya@uni.test", "password": "first-pass"})
    assert r.status_code == 200
    assert (await client.get("/api/v1/people")).status_code == 403                    # students can't list
    bad = await client.post("/api/v1/auth/password", json={"current": "wrong", "new": "second-pass"})
    assert bad.status_code == 401
    ok = await client.post("/api/v1/auth/password", json={"current": "first-pass", "new": "second-pass"})
    assert ok.status_code == 204
    r = await client.post("/api/v1/auth/login", json={"email": "riya@uni.test", "password": "second-pass"})
    assert r.status_code == 200


async def test_admin_is_created_once_from_settings(client, monkeypatch):
    from app.services.accounts import ensure_admin
    monkeypatch.setattr(settings, "admin_email", "Boss@Uni.test")
    monkeypatch.setattr(settings, "admin_password", "admin-pass")
    await ensure_admin()
    monkeypatch.setattr(settings, "admin_password", "ignored-now")
    await ensure_admin()                                         # existing account: password left alone
    r = await client.post("/api/v1/auth/login", json={"email": "boss@uni.test", "password": "admin-pass"})
    assert r.status_code == 200 and r.json()["role"] == "instructor"


async def test_restart_fails_orphaned_jobs_and_frees_their_vivas():
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models.core import Job
    from app.models.product import Viva
    from app.pipelines.viva import recover_interrupted
    async with SessionLocal() as db:
        viva = await db.scalar(select(Viva).where(Viva.code == "VIVA-DEMO-01"))
        old_status = viva.status
        job = Job(kind="prepare_viva", subject_type="viva", subject_id=viva.id, status="running")
        db.add(job)
        viva.status = "scoring"
        await db.commit()
    assert await recover_interrupted() >= 1
    async with SessionLocal() as db:
        assert (await db.get(Job, job.id)).status == "failed"
        viva = await db.get(Viva, viva.id)
        assert viva.status == "in_progress"
        viva.status = old_status
        await db.commit()


async def test_demo_reset_drops_visitor_files_and_unused_bytes(client):
    from sqlalchemy import exists, func, select

    from app.db import SessionLocal
    from app.models.core import Document, FileBlob
    from app.seed_data import reset_demo
    from tests.conftest import login
    await login(client, "student")
    doc_id = (await client.post("/api/v1/vivas/sample-report")).json()["report_document_id"]
    async with SessionLocal() as db:                       # bytes from a visitor's own upload
        from app.storage import store_document
        me = (await client.get("/api/v1/auth/me")).json()["id"]
        own = await store_document(db, owner_id=me, data=b"%PDF-visitor-upload", mime="application/pdf",
                                   filename="mine.pdf", kind="report")
        await db.commit()
    await reset_demo()
    assert (await client.get(f"/api/v1/documents/{doc_id}")).status_code == 404
    async with SessionLocal() as db:
        assert await db.get(Document, own.id) is None
        assert await db.get(FileBlob, own.sha256) is None
        orphans = await db.scalar(select(func.count()).select_from(FileBlob).where(
            ~exists().where(Document.sha256 == FileBlob.sha256)))
        assert orphans == 0
    r = await client.get("/api/v1/vivas/VIVA-DEMO-01/report")           # the seeded demo is back, PDF included
    assert r.status_code == 200


async def test_demo_is_idle_only_without_recent_active_vivas():
    from sqlalchemy import select

    from app.db import SessionLocal
    from app.models.product import Viva
    from app.seed_data import demo_is_idle
    assert await demo_is_idle()
    async with SessionLocal() as db:
        viva = await db.scalar(select(Viva).where(Viva.code == "VIVA-DEMO-01"))
        viva.status = "in_progress"
        await db.commit()
    assert not await demo_is_idle()
    async with SessionLocal() as db:
        (await db.get(Viva, viva.id)).status = "completed"
        await db.commit()
