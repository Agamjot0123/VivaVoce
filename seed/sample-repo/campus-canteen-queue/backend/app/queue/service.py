from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import MenuItem, Order, Token


class QueueError(Exception):
    pass


def order_total(db: Session, lines: list) -> int:
    """Sum the price of every line; unknown or unavailable items are rejected."""
    total = 0
    for line in lines:
        item = db.get(MenuItem, line.menu_item_id)
        if item is None or not item.available:
            raise QueueError(f"Item {line.menu_item_id} is not available")
        total += item.price_paise * line.quantity
    return total


def assign_token(order: Order, db: Session) -> Token:
    """Give the order the next token number for its counter.

    The last token row for the counter is locked with SELECT ... FOR UPDATE, so two
    orders placed at the same moment are serialised and can never get the same number.
    The token is inserted in the same transaction as the order.
    """
    last = db.execute(
        select(Token)
        .where(Token.counter_id == order.counter_id)
        .order_by(Token.number.desc())
        .limit(1)
        .with_for_update()
    ).scalar_one_or_none()
    number = 1 if last is None else last.number + 1
    token = Token(counter_id=order.counter_id, order_id=order.id, number=number)
    db.add(token)
    db.flush()
    return token


def serve_token(token_id: int, db: Session) -> Token:
    """Mark a token as served and close its order; serving twice is an error."""
    token = db.get(Token, token_id)
    if token is None:
        raise QueueError("Unknown token")
    if token.served_at is not None:
        raise QueueError("Token already served")
    token.served_at = datetime.utcnow()
    token.order.status = "served"
    db.commit()
    return token


def current_token(counter_id: int, db: Session) -> Token | None:
    """The most recently served token at a counter, shown on the board."""
    return db.execute(
        select(Token)
        .where(Token.counter_id == counter_id, Token.served_at.is_not(None))
        .order_by(Token.served_at.desc())
        .limit(1)
    ).scalar_one_or_none()
