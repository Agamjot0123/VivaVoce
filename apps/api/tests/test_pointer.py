"""Stretch S4 — identifiers named in an answer point at their lines in the cited code."""
from app.domain.viva.pointer import mentioned

CODE = """def place_order(body):
    verify_otp(body.phone, body.otp)
    check_order_limit(db, body.phone)
    return assign_token(db)
    es = new EventSource(url)"""


def test_spoken_snake_case_and_camel_case_are_found():
    names, lines = mentioned(CODE, 16, ["First verify otp runs, then check order limit. The EventSource reconnects."])
    assert names == ["verify_otp", "check_order_limit", "EventSource"]
    assert lines == [17, 18, 20]


def test_follow_up_answers_count_and_single_words_do_not():
    names, _ = mentioned(CODE, 1, ["we return the body", "assign token gives the number"])
    assert names == ["assign_token"]


def test_no_answer_points_at_nothing():
    assert mentioned(CODE, 1, ["", None]) == ([], [])
