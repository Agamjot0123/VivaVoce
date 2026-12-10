from app.domain.viva.scoring import (
    AnswerView,
    QuestionView,
    band_for,
    criterion_reason,
    criterion_scores,
    half_up,
    question_score,
    revision_items,
    score_all,
    total_score,
)

KP3 = [{"id": "k1", "text": "point one", "weight": 1}, {"id": "k2", "text": "point two", "weight": 1},
       {"id": "k3", "text": "point three", "weight": 1}]
KP4 = KP3 + [{"id": "k4", "text": "point four", "weight": 1}]
REPO = {"owner": "team", "name": "campus-canteen-queue", "commit_sha": "a" * 40}


def A(cls, ids=(), fb="feedback"):
    return AnswerView(cls, set(ids), {i: f"a quote for {i} here" for i in ids}, fb)


def Q(o, cat, ans, fu=None, kps=KP4, status="answered"):
    return QuestionView(o, cat, kps, status, ans, fu, fu is not None,
                        {"kind": "code", "path": f"backend/app/f{o}.py", "start": 10, "end": 20}, f"Q{o}")


def demo_questions():
    """VIVA-DEMO-01 (Spec 3 §8.2): 4, 3, 3, 0, 4, 2, 3, 0."""
    return [
        Q(1, "design", A("specific", ["k1", "k2", "k3", "k4"])),
        Q(2, "walkthrough", A("vague", ["k1"]), A("specific", ["k2", "k3"])),
        Q(3, "tradeoff", A("specific", ["k1", "k2", "k3"])),
        Q(4, "failure", A("wrong")),
        Q(5, "design", A("specific", ["k1", "k2", "k3", "k4"])),
        Q(6, "walkthrough", A("vague", ["k1"]), A("vague", ["k2"])),
        Q(7, "tradeoff", A("specific", ["k1", "k2", "k3"])),
        Q(8, "failure", A("no_answer")),
    ]


def test_viva_demo_01_reproduces_10_of_16():
    qs = demo_questions()
    assert [question_score(q) for q in qs] == [4, 3, 3, 0, 4, 2, 3, 0]
    crit = criterion_scores(qs)
    assert crit == {"design": 4.0, "walkthrough": 2.5, "tradeoff": 3.0, "failure": 0.0}
    assert total_score(crit) == 10
    out = score_all(qs, REPO)
    assert out["total_score"] == 10 and out["band"] == "Solid, polish a few areas"
    assert [r["ordinal"] for r in out["revision_items"]] == [4, 8, 6]       # D22


def test_wrong_is_zero():
    assert question_score(Q(1, "design", A("wrong", ["k1", "k2", "k3", "k4"]))) == 0


def test_vague_after_follow_up_capped_at_2():
    assert question_score(Q(1, "design", A("vague", ["k1", "k2"]), A("vague", ["k3", "k4"]))) == 2


def test_vague_without_follow_up_capped_at_2():     # D19
    assert question_score(Q(1, "design", A("vague", ["k1", "k2", "k3"]))) == 2


def test_union_across_follow_up():
    assert question_score(Q(1, "design", A("vague", ["k1", "k2"]), A("specific", ["k3", "k4"]))) == 4


def test_follow_up_wrong_is_zero():                  # D20
    assert question_score(Q(1, "design", A("vague", ["k1", "k2"]), A("wrong", ["k3"]))) == 0


def test_skipped_and_not_asked():
    assert question_score(Q(1, "design", None, status="skipped")) == 0
    assert question_score(Q(1, "design", None, status="not_asked")) is None


def test_not_asked_scaling():
    qs = demo_questions()[:6]
    qs += [Q(7, "tradeoff", None, status="not_asked"), Q(8, "failure", None, status="not_asked")]
    crit = criterion_scores(qs)
    assert crit["failure"] == 0.0 and crit["tradeoff"] == 3.0          # Q4 still counts
    qs2 = [q for q in demo_questions() if q.category != "failure"]
    qs2 += [Q(4, "failure", None, status="not_asked"), Q(8, "failure", None, status="not_asked")]
    crit2 = criterion_scores(qs2)
    assert crit2["failure"] is None
    assert total_score(crit2) == half_up((4 + 2.5 + 3) * 4 / 3)        # 12.67 → 13


def test_round_half_up():                            # D21
    assert half_up(8.5) == 9 and half_up(9.5) == 10 and half_up(10.5) == 11 and half_up(2.49) == 2


def test_bands():
    assert band_for(16) == band_for(13) == "Viva-ready"
    assert band_for(12) == band_for(9) == "Solid, polish a few areas"
    assert band_for(8) == band_for(5) == "Revise before your viva"
    assert band_for(4) == band_for(0) == "Not ready yet"


def test_open_key_points():                          # D30
    kps = [{"id": "k1", "text": "open", "weight": 1, "open": True}, {"id": "k2", "text": "open", "weight": 1, "open": True}]
    assert question_score(Q(1, "design", A("specific"), kps=kps)) == 4
    assert question_score(Q(1, "design", A("vague"), kps=kps)) == 2


def test_reason_template():
    qs = demo_questions()
    assert criterion_reason("failure", qs) == "No key points covered."
    r = criterion_reason("design", qs)
    assert r.startswith("8 of 8 key points covered across 2 questions; strongest: '")


def test_revision_urls():
    items = revision_items(demo_questions(), REPO)
    import re
    rx = re.compile(r"^https://github\.com/.+/blob/[0-9a-f]{40}/.+#L\d+-L\d+$")
    assert all(rx.match(i["url"]) for i in items)
