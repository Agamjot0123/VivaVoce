from app.domain.viva.passages import Passage
from app.domain.viva.plan import check_plan, fill_with_fallbacks, merge_checks, mock_plan, order_questions


def passages():
    ps = {}
    kinds = ["function", "class", "route", "function", "function", "class", "function", "route", "function", "function"]
    for i, k in enumerate(kinds, 1):
        pid = f"P{i:02d}"
        ps[pid] = Passage(id=pid, kind="code", text=f"def f{i}(order, db):\n    total_amount = order.price_value\n    return db.commit_change(total_amount)",
                          path=f"src/m{i}.py", start=1, end=10, symbol=f"f{i}", symbol_kind=k, params=["order"])
    for i in range(1, 5):
        pid = f"R{i:02d}"
        ps[pid] = Passage(id=pid, kind="report", text="words " * 100, page=i, title=f"{i} Section")
    return ps


def q(cat, sid, text="Why does this exist in the code?", kps=2):
    return {"category": cat, "source_id": sid, "text": text,
            "key_points": [{"id": f"k{i}", "text": "a short point", "weight": 1} for i in range(1, kps + 1)],
            "hint": "look"}


def good_plan():
    return [q("design", "P01"), q("walkthrough", "P02"), q("tradeoff", "P03"), q("failure", "P04"),
            q("design", "P05"), q("walkthrough", "P06"), q("tradeoff", "P07"), q("failure", "R01")]


def test_good_plan_ok_and_ordered():
    c = check_plan(good_plan(), passages())
    assert c.ok and c.code_count == 7
    order = [x["category"] for x in order_questions(c.by_category)]
    assert order == ["design", "walkthrough", "tradeoff", "failure"] * 2


def test_three_design_one_failure_trimmed_and_retry_requested():
    plan = [q("design", "P01"), q("design", "P02"), q("design", "P03"), q("walkthrough", "P04"),
            q("walkthrough", "P05"), q("tradeoff", "P06"), q("tradeoff", "P07"), q("failure", "P08")]
    c = check_plan(plan, passages())
    assert len(c.by_category["design"]) == 2
    assert c.missing == ["failure"] and not c.ok
    assert "failure" in c.retry_message()


def test_unknown_source_rejected():
    plan = good_plan()
    plan[0] = q("design", "P99")
    c = check_plan(plan, passages())
    assert c.missing == ["design"]
    assert c.rejected[0][1] == "unknown source_id"


def test_four_report_questions_rejected():
    plan = [q("design", "R01"), q("walkthrough", "R02"), q("tradeoff", "R03"), q("failure", "R04"),
            q("design", "P01"), q("walkthrough", "P02"), q("tradeoff", "P03"), q("failure", "P04")]
    c = check_plan(plan, passages())
    assert not c.missing and c.code_count == 4 and not c.ok
    filled = fill_with_fallbacks(c, passages())
    assert filled.code_count >= 5 and filled.ok


def test_duplicate_symbol_rejected():
    plan = good_plan()
    plan[4] = q("design", "P01")
    c = check_plan(plan, passages())
    assert ("duplicate symbol" in [why for _, why in c.rejected]) and c.missing == ["design"]


def test_length_rules():
    plan = good_plan()
    plan[0] = q("design", "P01", text="word " * 36)
    plan[1] = q("walkthrough", "P02", kps=5)
    c = check_plan(plan, passages())
    assert sorted(c.missing) == ["design", "walkthrough"]


def test_retry_merge_fills_gaps():
    ps = passages()
    first = check_plan(good_plan()[:7], ps)            # missing one failure
    second = check_plan([q("failure", "P08")], ps)
    assert merge_checks(first, second, ps).ok


def test_fallback_templates_fill_missing_category():
    ps = passages()
    c = check_plan(good_plan()[:7], ps)
    filled = fill_with_fallbacks(c, ps)
    assert filled.ok
    fb = [x for x in filled.by_category["failure"] if x.get("fallback")][0]
    assert fb["text"].startswith("What happens in ") and "order" in fb["text"]


def test_mock_plan_is_valid():
    ps = passages()
    plan = mock_plan(ps)
    assert len(plan) == 8 and check_plan(plan, ps).ok


def test_stacked_questions_rejected():
    plan = good_plan()
    plan[0] = q("design", "P01", text="Why a queue here? And what happens when it is full?")
    c = check_plan(plan, passages())
    assert "asks more than one question" in [why for _, why in c.rejected] and c.missing == ["design"]
