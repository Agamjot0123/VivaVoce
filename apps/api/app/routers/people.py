"""Accounts for a real class (D77): instructors list and add people; everyone can change their own password."""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.deps import current_user, hash_password, require_role, verify_password
from app.errors import Forbidden, InvalidCredentials, InvalidInput
from app.models.core import AuditLog, User
from app.services.accounts import MIN_PASSWORD, upsert_user

router = APIRouter(prefix="/api/v1", tags=["people"])
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class PersonIn(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=255)
    name: str = Field(min_length=1, max_length=120)
    role: Literal["student", "instructor"]
    password: str = Field(min_length=MIN_PASSWORD, max_length=200)


class PersonOut(BaseModel):
    id: str
    email: str
    name: str
    role: str
    is_demo: bool
    created_at: datetime


class PasswordIn(BaseModel):
    current: str
    new: str = Field(min_length=MIN_PASSWORD, max_length=200)


def _out(u: User) -> PersonOut:
    return PersonOut(id=u.id, email=u.email, name=u.name, role=u.role, is_demo=u.is_demo, created_at=u.created_at)


@router.get("/people", response_model=list[PersonOut])
async def list_people(db: AsyncSession = Depends(get_db), _: User = Depends(require_role("instructor"))):
    return [_out(u) for u in (await db.scalars(select(User).order_by(User.role, User.name))).all()]


@router.post("/people", response_model=PersonOut)
async def add_person(body: PersonIn, response: Response, db: AsyncSession = Depends(get_db),
                     me: User = Depends(require_role("instructor"))):
    """Add an account, or (same email) update its name/role and set a new password."""
    if me.is_demo:     # anyone can be the demo instructor on a public demo
        raise Forbidden("Sign in with a real instructor account to add people")
    email = body.email.strip().lower()
    if email == me.email and body.role != me.role:
        raise InvalidInput("You can't change your own role", field="role")
    existing = await db.scalar(select(User).where(User.email == email))
    if existing and existing.is_demo:
        raise Forbidden("Demo accounts can't be edited")
    if existing and existing.role == "instructor" and existing.id != me.id:
        raise Forbidden("Another instructor's account can only be changed by them (Change password)")
    user, created = await upsert_user(db, email=email, name=body.name.strip(), role=body.role, password=body.password)
    db.add(AuditLog(actor_id=me.id, actor_kind="user", action="person.created" if created else "person.updated",
                    subject_type="user", subject_id=user.id, after={"email": email, "role": body.role}))
    await db.commit()
    response.status_code = 201 if created else 200
    return _out(user)


@router.post("/auth/password", status_code=204)
async def change_password(body: PasswordIn, db: AsyncSession = Depends(get_db), me: User = Depends(current_user)):
    if me.is_demo:
        raise Forbidden("Demo accounts keep their shared password")
    if not verify_password(me.password_hash, body.current):
        raise InvalidCredentials("Your current password is wrong")
    me.password_hash = hash_password(body.new)
    db.add(AuditLog(actor_id=me.id, actor_kind="user", action="password.changed", subject_type="user", subject_id=me.id))
    await db.commit()
    return Response(status_code=204)
