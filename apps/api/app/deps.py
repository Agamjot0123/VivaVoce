"""Spec 0 §3.4 — auth dependencies."""
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.errors import Forbidden, Unauthorized
from app.models.core import User

COOKIE = "session"
_hasher = PasswordHasher()


def hash_password(pw: str) -> str:
    return _hasher.hash(pw)


def verify_password(hashed: str, pw: str) -> bool:
    try:
        return _hasher.verify(hashed, pw)
    except (VerifyMismatchError, Exception):
        return False


def make_token(user: User) -> str:
    now = datetime.now(UTC)
    claims = {"sub": user.id, "role": user.role, "iat": now, "exp": now + timedelta(hours=settings.jwt_ttl_hours)}
    return jwt.encode(claims, settings.jwt_secret, algorithm="HS256")


async def current_user(request: Request, db: AsyncSession = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE)
    if not token:
        raise Unauthorized()
    try:
        claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as e:
        raise Unauthorized("Session expired") from e
    user = await db.get(User, claims["sub"])
    if not user:
        raise Unauthorized()
    request.state.user_id = user.id
    return user


def require_role(*roles: str):
    async def _dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise Forbidden()
        return user
    return _dep
