from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import MAX_OPEN_ORDERS_PER_PHONE
from app.models import Order


def open_order_count(phone: str, db: Session) -> int:
    """Orders for this phone number that have not been served or cancelled yet."""
    return db.execute(
        select(func.count())
        .select_from(Order)
        .where(Order.phone == phone, Order.status == "open")
    ).scalar_one()


def check_order_limit(phone: str, db: Session) -> None:
    """Abuse control: a phone number may hold at most 3 open orders.

    Without accounts, this is what stops one person flooding a counter with
    fake orders. The fourth order gets HTTP 429 until one is served.
    """
    count = open_order_count(phone, db)
    if count >= MAX_OPEN_ORDERS_PER_PHONE:
        raise HTTPException(
            status_code=429,
            detail=f"You already have {count} open orders. Collect one before ordering again.",
        )
