"""Spec 3 §5.4 steps 5–8 and §5.5 — deterministic scoring, bands, reasons, revision items.

Decisions: D19 (vague without follow-up), D20 (follow-up combinations), D21 (round half up), D22 (revision
order), D30 (open key points).
"""
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

CATEGORIES = ("design", "walkthrough", "tradeoff", "failure")
BANDS = ((13, "Viva-ready"), (9, "Solid, polish a few areas"), (5, "Revise before your viva"), (0, "Not ready yet"))


def half_up(x: float) -> int:
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def band_for(total: int) -> str:
    for floor, label in BANDS:
        if total >= floor:
            return label
    return BANDS[-1][1]


@dataclass
class AnswerView:
    classification: str | None                 # specific|vague|wrong|no_answer|skipped
    covered_ids: set[str] = field(default_factory=set)
    quotes: dict[str, str] = field(default_factory=dict)
    feedback: str | None = None


@dataclass
class QuestionView:
    ordinal: int
    category: str
    key_points: list[dict]
    status: str                                 # pending|asked|answered|skipped|not_asked
    answer: AnswerView | None = None
    follow_up: AnswerView | None = None         # the follow-up's answer, if one was asked and answered
    follow_up_asked: bool = False
    source: dict = field(default_factory=dict)  # {kind, path, start, end, page}
    text: str = ""
    override: int | None = None                 # D68: instructor's mark wins


def base_score(key_points: list[dict], covered: set[str]) -> int:
    total = sum(k.get("weight", 1) for k in key_points) or 1
    got = sum(k.get("weight", 1) for k in key_points if k["id"] in covered)
    return half_up(4 * got / total)


def _is_open(key_points: list[dict]) -> bool:
    return bool(key_points) and all(k.get("open") for k in key_points)


def _from_classification(cls: str | None, base: int, key_points: list[dict]) -> int:
    if _is_open(key_points):                    # D30
        return {"specific": 4, "vague": 2}.get(cls or "", 0)
    if cls == "specific":
        return base
    if cls == "vague":
        return min(base, 2)
    return 0                                    # wrong, no_answer, skipped


def question_score(q: QuestionView) -> int | None:
    """None = not_asked (excluded). Otherwise 0..4."""
    if q.override is not None and q.status != "not_asked":
        return q.override
    if q.status == "not_asked" or (q.status in ("pending", "asked") and q.answer is None):
        return None
    if q.status == "skipped" or q.answer is None or q.answer.classification == "skipped":
        return 0
    if q.follow_up is not None:                 # D20: union of points, follow-up's classification decides
        union = q.answer.covered_ids | q.follow_up.covered_ids
        base = base_score(q.key_points, union)
        cls = q.follow_up.classification
        if cls == "wrong":
            return 0
        if cls == "specific":
            return base if not _is_open(q.key_points) else 4
        return min(base, 2) if not _is_open(q.key_points) else 2
    base = base_score(q.key_points, q.answer.covered_ids)
    return _from_classification(q.answer.classification, base, q.key_points)   # D19 for vague


def provisional_score(key_points: list[dict], covered: set[str], cls: str, follow_up_pending: bool) -> int:
    """Score shown in the live assessment event (vague before its follow-up = base, provisional)."""
    base = base_score(key_points, covered)
    if cls == "vague" and follow_up_pending:
        return base if not _is_open(key_points) else 2
    return _from_classification(cls, base, key_points)


def criterion_scores(questions: list[QuestionView]) -> dict[str, float | None]:
    out: dict[str, float | None] = {}
    for cat in CATEGORIES:
        scores = [s for q in questions if q.category == cat for s in [question_score(q)] if s is not None]
        out[cat] = (sum(scores) / len(scores)) if scores else None
    return out


def total_score(criteria: dict[str, float | None]) -> int:
    assessed = [v for v in criteria.values() if v is not None]
    if not assessed:
        return 0
    if len(assessed) == len(CATEGORIES):
        return half_up(sum(assessed))
    return half_up(sum(assessed) * 4 / len(assessed))


def criterion_reason(cat: str, questions: list[QuestionView]) -> str:
    qs = [q for q in questions if q.category == cat and question_score(q) is not None]
    if not qs:
        return "Not assessed"
    n_points = sum(len(q.key_points) for q in qs)
    covered: set[tuple[int, str]] = set()
    best_quote, best_rank = None, (-1, -1)
    for q in qs:
        answers = [a for a in (q.answer, q.follow_up) if a]
        ids = set().union(*(a.covered_ids for a in answers)) if answers else set()
        covered |= {(q.ordinal, i) for i in ids}
        for a in answers:
            for quote in a.quotes.values():
                rank = (question_score(q) or 0, len(quote))
                if quote and rank > best_rank:
                    best_quote, best_rank = quote, rank
    if not covered:
        return "No key points covered."
    return f"{len(covered)} of {n_points} key points covered across {len(qs)} questions; strongest: '{best_quote}'."


def revision_items(questions: list[QuestionView], repo: dict) -> list[dict]:
    """3 lowest-scoring questions (ties → earlier ordinal). repo: {owner, name, commit_sha}."""
    scored = [(question_score(q), q) for q in questions]
    scored = [(s, q) for s, q in scored if s is not None]
    scored.sort(key=lambda t: (t[0], t[1].ordinal))
    items = []
    for _s, q in scored[:3]:
        answers = [a for a in (q.answer, q.follow_up) if a]
        covered = set().union(*(a.covered_ids for a in answers)) if answers else set()
        first_missing = next((k for k in q.key_points if k["id"] not in covered and not k.get("open")), None)
        title = first_missing["text"] if first_missing else q.text
        last = q.follow_up or q.answer
        why = "Skipped" if q.status == "skipped" else ((last.feedback if last else None) or "Not answered")
        src = q.source or {}
        if src.get("kind") == "code" and src.get("path"):
            start, end = src.get("start") or 1, src.get("end") or src.get("start") or 1
            url = (f"https://github.com/{repo['owner']}/{repo['name']}/blob/{repo['commit_sha']}/"
                   f"{src['path']}#L{start}-L{end}")
            items.append({"title": title, "why": why, "path": src["path"], "start": start, "end": end, "url": url,
                          "label": f"{src['path']} · L{start}–{end}", "ordinal": q.ordinal})
        else:
            items.append({"title": title, "why": why, "path": None, "start": None, "end": None, "url": None,
                          "label": f"Report · p.{src.get('page')}", "ordinal": q.ordinal})
    return items


def score_all(questions: list[QuestionView], repo: dict) -> dict:
    crit = criterion_scores(questions)
    total = total_score(crit)
    return {
        "question_scores": {q.ordinal: question_score(q) for q in questions},
        "criterion_scores": crit,
        "criterion_reasons": {c: criterion_reason(c, questions) for c in CATEGORIES},
        "total_score": total,
        "band": band_for(total),
        "revision_items": revision_items(questions, repo),
    }
