"""Stretch S1/S2/S5 — the instructor's view across every completed viva."""
import csv
import io
from collections import defaultdict
from statistics import median

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import aware
from app.domain.viva import repo as R
from app.domain.viva.scoring import CATEGORIES
from app.models.core import User
from app.models.product import Answer, Question, RepoSnapshot, Viva
from app.schemas.product import CohortGap, CohortOut, CohortRow, CohortStats
from app.services.viva import commit_share

GAP_MIN_SHARE = 0.3          # a key point missed by at least 30% of the vivas that asked it
GAP_MIN_ASKED = 2


def ownership_note(share: float | None, username: str | None, contributors: list[dict]) -> str | None:
    """Wording per the spec: context for the examiner, never an accusation."""
    if not username or not contributors:
        return None
    if share == 0:
        return "Worth a closer look: not among the repo's recent committers"
    return f"Context for your examiner: {share:.0%} of recent commits" if share is not None else None


def _pattern(q: Question) -> str:
    if q.source_kind == "code" and q.source_path:
        return f"*/{q.source_path.rsplit('/', 1)[-1]}"
    return "Report"


async def build_cohort(db: AsyncSession) -> CohortOut:
    vivas = (await db.scalars(select(Viva).where(Viva.status == "completed", Viva.is_quick.is_(False))
                              .order_by(Viva.total_score.desc(), Viva.code))).all()
    ids = [v.id for v in vivas]
    names = dict((await db.execute(select(User.id, User.name).where(User.id.in_({v.student_id for v in vivas}))))
                 .all()) if vivas else {}
    snaps = {s.id: s for s in (await db.scalars(select(RepoSnapshot).where(
        RepoSnapshot.id.in_({v.snapshot_id for v in vivas if v.snapshot_id})))).all()} if vivas else {}
    qs = (await db.scalars(select(Question).where(Question.viva_id.in_(ids)))).all() if ids else []
    answers = (await db.scalars(select(Answer).where(Answer.question_id.in_([q.id for q in qs])))).all() if qs else []

    covered: dict[str, set[str]] = defaultdict(set)          # main question id → key point ids covered
    for a in answers:
        covered[a.question_id] |= {c["key_point_id"] for c in a.covered or [] if c.get("covered")}
    for q in qs:
        if q.parent_id:
            covered[q.parent_id] |= covered.get(q.id, set())

    tally: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0])     # (pattern, key point) → [missed, asked]
    for q in qs:
        if q.parent_id or q.status not in ("answered", "skipped"):
            continue
        for kp in q.key_points:
            if kp.get("open"):
                continue
            t = tally[(_pattern(q), kp["text"])]
            t[1] += 1
            t[0] += kp["id"] not in covered[q.id]
    gaps = sorted((CohortGap(pattern=p, key_point=k, missed=m, asked=n) for (p, k), (m, n) in tally.items()
                   if n >= GAP_MIN_ASKED and m / n >= GAP_MIN_SHARE), key=lambda g: (-g.missed / g.asked, g.pattern))

    rows = []
    for v in vivas:
        snap = snaps.get(v.snapshot_id)
        contributors = snap.contributors if snap else []
        share = commit_share(contributors, v.github_username)
        owner, name = R.parse_repo_url(v.repo_url)
        ended = aware(v.ended_at)
        rows.append(CohortRow(
            viva_id=v.id, code=v.code, student_name=names.get(v.student_id, ""), repo=f"{owner}/{name}",
            total_score=v.total_score or 0, band=v.band or "", seconds=v.clock_seconds_used,
            criteria={c: (v.criterion_scores or {}).get(c) for c in CATEGORIES},
            completed_at=ended.isoformat() if ended else "", commit_share=share,
            ownership_note=ownership_note(share, v.github_username, contributors)))

    scores = [r.total_score for r in rows]
    stats = CohortStats(
        completed=len(rows), median_score=median(scores) if scores else None,
        viva_ready_pct=round(sum(r.band == "Viva-ready" for r in rows) / len(rows), 3) if rows else None,
        median_seconds=median(r.seconds for r in rows) if rows else None)
    return CohortOut(stats=stats, rows=rows, gaps=gaps[:8])


def _cell(v) -> str:
    """Neutralise spreadsheet formulas in user-entered text (CSV injection)."""
    v = "" if v is None else str(v)
    return "'" + v if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def cohort_csv(c: CohortOut) -> str:
    """S5 — one row per completed viva, ready for an LMS gradebook import."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["student", "viva_code", "repo", "total_score_of_16", "band", *CATEGORIES, "minutes", "completed_at",
                "commit_share", "context"])
    for r in c.rows:
        w.writerow([_cell(r.student_name), r.code, _cell(r.repo), r.total_score, r.band,
                    *("" if r.criteria[k] is None else f"{r.criteria[k]:.2f}" for k in CATEGORIES),
                    f"{r.seconds / 60:.1f}", r.completed_at, "" if r.commit_share is None else r.commit_share,
                    r.ownership_note or ""])
    return buf.getvalue()
