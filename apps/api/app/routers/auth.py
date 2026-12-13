"""Spec 0 §3.4 — /auth endpoints."""
import time
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.deps import COOKIE, current_user, make_token, verify_password
from app.errors import Forbidden, InvalidCredentials, NotFound, TooManyAttempts
from app.models.core import User

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str
    password: str


class DemoIn(BaseModel):
    role: Literal["student", "instructor"]


class UserOut(BaseModel):
    id: str
    email: str
    name: str
    role: str
    locale: str
    is_demo: bool


def _set_cookie(resp: Response, user: User) -> None:
    # the browser always reaches the API through the web app's /api proxy, so the cookie is first-party: Lax
    resp.set_cookie(COOKIE, make_token(user), httponly=True, path="/", max_age=settings.jwt_ttl_hours * 3600,
                    samesite="lax", secure=settings.env not in ("dev", "test"))


MAX_FAILURES, WINDOW_S = 10, 15 * 60
_failures: dict[str, list[float]] = {}   # shortcut: per process, resets on restart; move to Redis if the API scales out


def _check_attempts(email: str) -> None:
    now = time.monotonic()
    recent = [t for t in _failures.get(email, []) if now - t < WINDOW_S]
    _failures[email] = recent
    if len(recent) >= MAX_FAILURES:
        raise TooManyAttempts("Too many wrong passwords for this account. Try again in 15 minutes.")


def _out(u: User) -> UserOut:
    return UserOut(id=u.id, email=u.email, name=u.name, role=u.role, locale=u.locale, is_demo=u.is_demo)


@router.post("/login", response_model=UserOut)
async def login(body: LoginIn, response: Response, db: AsyncSession = Depends(get_db)):
    email = body.email.strip().lower()
    _check_attempts(email)
    user = await db.scalar(select(User).where(User.email == email))
    # demo accounts share a published password: on a hosted server they only work while demo mode is on
    # (local `make record` signs in as a demo user with demo mode off)
    hosted_no_demo = settings.env in ("demo", "prod") and not settings.demo_mode
    if not user or (user.is_demo and hosted_no_demo) or not verify_password(user.password_hash, body.password):
        _failures[email].append(time.monotonic())
        raise InvalidCredentials()
    _failures.pop(email, None)
    _set_cookie(response, user)
    return _out(user)


@router.post("/demo", response_model=UserOut)
async def demo_login(body: DemoIn, response: Response, db: AsyncSession = Depends(get_db)):
    if not settings.demo_mode:
        raise Forbidden("Demo login is off")
    user = await db.scalar(select(User).where(User.is_demo.is_(True), User.role == body.role).order_by(User.created_at))
    if not user:
        raise NotFound("No demo user for that role — run the seed script")
    _set_cookie(response, user)
    return _out(user)


@router.post("/logout", status_code=204)
async def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    response.status_code = 204
    return response


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)):
    return _out(user)
