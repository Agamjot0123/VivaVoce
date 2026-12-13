from app.domain.viva.verify import apply_guards, build_covered, heuristic_assess, is_no_answer, verify_quote

T = ("so um assign token uses select for update to lock the counter row, so two orders "
     "at the same time can't get the same token number")


def test_exact_quote_verified():
    assert verify_quote("uses select for update to lock the counter row", T)


def test_paraphrased_quote_not_verified():
    assert not verify_quote("it relies on a redis atomic increment for safety", T)


def test_three_word_quote_rejected():
    assert not verify_quote("lock the row", T)


def test_filler_word_difference_verified():
    assert verify_quote("assign token uses select for update", T)       # transcript has "so um" before
    assert verify_quote("so assign token uses select for update to lock", T)


def test_build_covered_requires_verified_quote():
    kps = [{"id": "k1", "text": "row lock", "weight": 1}, {"id": "k2", "text": "redis", "weight": 1}]
    judg = [{"key_point_id": "k1", "covered": True, "quote": "select for update to lock the counter row"},
            {"key_point_id": "k2", "covered": True, "quote": "redis would be faster here"}]
    c = build_covered(kps, judg, T)
    assert c[0]["covered"] and c[0]["quote_verified"]
    assert not c[1]["covered"] and not c[1]["quote_verified"] and c[1]["quote"] is None


def test_no_answer_rule():
    assert is_no_answer("too short answer", 20_000, typed=False)
    assert is_no_answer(T, 4_000, typed=False)
    assert not is_no_answer(T, 4_000, typed=True)
    assert not is_no_answer(T, 12_000, typed=False)


def test_guards():
    assert apply_guards("specific", "a follow up?", "x") == ("specific", None)
    assert apply_guards("wrong", None, "no") == ("vague", None)
    assert apply_guards("wrong", None, "You said it returns zero but the code returns None.")[0] == "wrong"
    assert apply_guards("vague", "Which line?", "x") == ("vague", "Which line?")


def test_heuristic_assess_quotes_are_verifiable():
    kps = [{"id": "k1", "text": "Uses SELECT FOR UPDATE to lock the counter row", "weight": 1},
           {"id": "k2", "text": "Prevents duplicate token numbers for concurrent orders", "weight": 1}]
    out = heuristic_assess(kps, T)
    cov = build_covered(kps, out["points"], T)
    assert any(c["covered"] for c in cov)
    for c in cov:
        if c["covered"]:
            assert verify_quote(c["quote"], T)


def test_stacked_follow_up_trimmed_to_first_question():
    assert apply_guards("vague", "Which function? And why there?", None) == ("vague", "Which function?")
