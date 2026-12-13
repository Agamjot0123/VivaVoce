"""python -m scripts.create_user EMAIL "Full Name" student|instructor — add a real account (or reset its password).

The password is read from the VIVAVOCE_PASSWORD env var, or prompted for, so it never lands in shell history.
In Docker: docker compose exec api python -m scripts.create_user ...
"""
import asyncio
import getpass
import os
import sys

from app.db import SessionLocal
from app.services.accounts import MIN_PASSWORD, upsert_user


async def main(email: str, name: str, role: str) -> None:
    if role not in ("student", "instructor"):
        sys.exit("role must be student or instructor")
    password = os.environ.get("VIVAVOCE_PASSWORD") or getpass.getpass(f"Password ({MIN_PASSWORD}+ characters): ")
    if len(password) < MIN_PASSWORD:
        sys.exit(f"password must be at least {MIN_PASSWORD} characters")
    async with SessionLocal() as db:
        _, created = await upsert_user(db, email=email, name=name, role=role, password=password)
        await db.commit()
    print(f"{'created' if created else 'updated'} {role} {email}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    asyncio.run(main(*sys.argv[1:]))
