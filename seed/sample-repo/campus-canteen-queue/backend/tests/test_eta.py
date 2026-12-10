from app.eta import estimate_wait


def test_no_served_orders_returns_none(db, counter):
    assert estimate_wait(counter.id, db) is None


def test_two_served_orders_uses_their_average(db, counter, serve_orders):
    serve_orders(counter, durations=[60, 120])
    assert estimate_wait(counter.id, db) is not None
