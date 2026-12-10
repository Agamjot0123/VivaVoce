from concurrent.futures import ThreadPoolExecutor

from app.db import SessionLocal
from app.models import Order
from app.queue.service import assign_token


def place(counter_id: int) -> int:
    db = SessionLocal()
    try:
        order = Order(counter_id=counter_id, phone="9876500000", total_paise=5000)
        db.add(order)
        db.flush()
        token = assign_token(order, db)
        db.commit()
        return token.number
    finally:
        db.close()


def test_twenty_concurrent_orders_get_unique_tokens():
    with ThreadPoolExecutor(max_workers=20) as pool:
        numbers = list(pool.map(place, [1] * 20))
    assert sorted(numbers) == list(range(numbers and min(numbers), min(numbers) + 20))
    assert len(set(numbers)) == 20
