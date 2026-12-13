"""Real (non-demo) accounts: the startup admin, instructor-managed people, own password changes (D77)."""
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import SessionLocal
from app.deps import hash_password
from app.models.core import User

log = structlog.get_logger()
MIN_PASSWORD = 8


async def upsert_user(db: AsyncSession, *, email: str, name: str, role: str, password: str) -> tuple[User, bool]:
    """Create the account, or update name/role/password if the email exists. Returns (user, created)."""
    email = email.strip().lower()
    user = await db.scalar(select(User).where(User.email == email))
    created = user is None
    if created:
        user = User(email=email, name=name, role=role, password_hash=hash_password(password))
        db.add(user)
    else:
        user.name, user.role, user.password_hash = name, role, hash_password(password)
    await db.flush()
    return user, created


async def ensure_admin() -> None:
    """ADMIN_EMAIL/ADMIN_PASSWORD: create that instructor on startup if missing. An existing account is left alone,
    so a password changed in the app survives restarts."""
    if not (settings.admin_email and settings.admin_password):
        return
    async with SessionLocal() as db:
        email = settings.admin_email.strip().lower()
        if await db.scalar(select(User.id).where(User.email == email)):
            return
        db.add(User(email=email, name=settings.admin_name, role="instructor",
                    password_hash=hash_password(settings.admin_password)))
        await db.commit()
    log.info("admin_created", email=email)
