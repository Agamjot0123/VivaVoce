from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import ETA_WINDOW
from app.models import Token


def recent_service_times(counter_id: int, db: Session, window: int = ETA_WINDOW) -> list[float]:
    """Seconds between issue and service for the last `window` served tokens."""
    rows = db.execute(
        select(Token.issued_at, Token.served_at)
        .where(Token.counter_id == counter_id, Token.served_at.is_not(None))
        .order_by(Token.served_at.desc())
        .limit(window)
    ).all()
    return [(served - issued).total_seconds() for issued, served in rows]


def estimate_wait(counter_id: int, db: Session) -> float | None:
    """Estimated minutes until a new order is served at this counter.

    Moving average of the last 20 service times, multiplied by the number of tokens
    still waiting. Until 20 orders have been served the average uses fewer samples,
    and with no served orders at all it returns None (shown as "estimating…").
    """
    times = recent_service_times(counter_id, db)
    if not times:
        return None
    average = sum(times) / len(times)
    waiting = db.execute(
        select(Token).where(Token.counter_id == counter_id, Token.served_at.is_(None))
    ).scalars().all()
    return round(average * len(waiting) / 60, 1)
