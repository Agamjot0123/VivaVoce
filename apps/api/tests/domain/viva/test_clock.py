from datetime import UTC, datetime, timedelta

from app.domain.viva.clock import VIVA_SECONDS, apply_tick, out_of_time, seconds_left

T0 = datetime(2026, 12, 9, 10, 0, tzinfo=UTC)


def test_tick_capped_at_15():
    used, last = apply_tick(0, T0, T0 + timedelta(seconds=40), status="in_progress", assessing=False)
    assert used == 15 and last == T0 + timedelta(seconds=40)
    used, _ = apply_tick(used, last, last + timedelta(seconds=10), status="in_progress", assessing=False)
    assert used == 25


def test_paused_during_assessment():
    used, last = apply_tick(100, T0, T0 + timedelta(seconds=10), status="in_progress", assessing=True)
    assert used == 100 and last == T0 + timedelta(seconds=10)    # last_tick reset so the gap isn't counted


def test_not_counted_unless_in_progress():
    assert apply_tick(5, T0, T0 + timedelta(seconds=10), status="ready", assessing=False)[0] == 5


def test_reaching_zero():
    used, _ = apply_tick(VIVA_SECONDS - 5, T0, T0 + timedelta(seconds=10), status="in_progress", assessing=False)
    assert used == VIVA_SECONDS and seconds_left(used) == 0 and out_of_time(used)
