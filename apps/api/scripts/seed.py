"""python -m scripts.seed — create tables (SQLite), demo users, sample caches, report, replays, VIVA-DEMO-01."""
import asyncio
import sys

from app.config import settings
from app.db import create_all
from app.seed_data import dump, seed_all


async def main() -> None:
    if settings.is_sqlite or "--create" in sys.argv:
        await create_all()
    print(dump(await seed_all()))


if __name__ == "__main__":
    asyncio.run(main())
