"""Spec 0 §3.4 — /auth endpoints."""
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import get_db
from app.deps import COOKIE, current_user, make_token, verify_password
from app.errors import Forbidden, InvalidCredentials, NotFound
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


def _set_cookie(resp: Response, user: User) -> None:
    prod = settings.env == "prod"
    resp.set_cookie(COOKIE, make_token(user), httponly=True, path="/", max_age=settings.jwt_ttl_hours * 3600,
                    samesite="none" if prod else "lax", secure=settings.env not in ("dev", "test"))


def _out(u: User) -> UserOut:
    return UserOut(id=u.id, email=u.email, name=u.name, role=u.role, locale=u.locale)


@router.post("/login", response_model=UserOut)
async def login(body: LoginIn, response: Response, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(user.password_hash, body.password):
        raise InvalidCredentials()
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
