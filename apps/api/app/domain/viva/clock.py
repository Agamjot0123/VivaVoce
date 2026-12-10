"""Spec 3 §5.6 + §5.4 step 6 — the server-held viva clock and the follow-up policy (D17)."""
from datetime import datetime

VIVA_SECONDS = 420
TICK_CAP_SECONDS = 15
MAX_FOLLOW_UPS = 4
FOLLOW_UP_MIN_SECONDS_LEFT = 60


def seconds_left(used: int) -> int:
    return max(0, VIVA_SECONDS - used)


def apply_tick(used: int, last_tick_at: datetime | None, now: datetime, *, status: str,
               assessing: bool) -> tuple[int, datetime]:
    """Add min(15, now - last_tick) only while in_progress and not assessing. Returns (used, new_last_tick)."""
    if status != "in_progress" or assessing or last_tick_at is None:
        return used, now
    delta = max(0.0, (now - last_tick_at).total_seconds())
    return min(VIVA_SECONDS, used + int(min(TICK_CAP_SECONDS, delta))), now


def follow_up_allowed(classification: str, follow_ups_so_far: int, left: int) -> bool:
    return classification == "vague" and follow_ups_so_far < MAX_FOLLOW_UPS and left >= FOLLOW_UP_MIN_SECONDS_LEFT


def out_of_time(used: int) -> bool:
    return seconds_left(used) <= 0
