"""Shared helpers: loading, access control, ORM → schema mapping, scoring views, report assembly."""
from dataclasses import replace

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import aware
from app.domain.viva import repo as R
from app.domain.viva.clock import seconds_left
from app.domain.viva.pointer import mentioned
from app.domain.viva.scoring import AnswerView, QuestionView, question_score, score_all
from app.domain.viva.symbols import DISPLAY_LANGUAGE, ext_of
from app.errors import NotFound
from app.models.core import Document, Job, User
from app.models.product import Answer, Question, RepoFile, RepoSnapshot, Viva
from app.schemas.product import (
    AssessmentOut,
    CoveredOut,
    KeyPointOut,
    QuestionOut,
    QuestionReport,
    ReportInfoOut,
    ReportOut,
    RevisionItem,
    SnapshotOut,
    SourceOut,
    VivaDetail,
    VivaSummary,
)

SHIKI_LANG = {"Python": "python", "TypeScript": "tsx", "JavaScript": "jsx", "Java": "java", "Kotlin": "kotlin",
              "Go": "go", "Rust": "rust", "C": "c", "C++": "cpp", "C#": "csharp", "Ruby": "ruby", "PHP": "php",
              "SQL": "sql", "Markdown": "markdown"}


async def load_viva(db: AsyncSession, id_or_code: str) -> Viva:
    """D23: accept the UUID or the viva code."""
    viva = await db.scalar(select(Viva).where(or_(Viva.id == id_or_code, Viva.code == id_or_code.upper())))
    if not viva:
        raise NotFound("Viva not found")
    return viva


def can_read(user: User, viva: Viva) -> bool:
    return user.role == "instructor" or viva.student_id == user.id


async def viva_for(db: AsyncSession, id_or_code: str, user: User, *, write: bool = False) -> Viva:
    viva = await load_viva(db, id_or_code)
    allowed = viva.student_id == user.id if write else can_read(user, viva)
    if not allowed:
        raise NotFound("Viva not found")          # another student gets 404, not 403 (§9.2)
    return viva


def source_out(q: Question) -> SourceOut:
    if q.source_kind == "code":
        return SourceOut(kind="code", path=q.source_path, start=q.source_start, end=q.source_end,
                         label=f"{q.source_path} · L{q.source_start}–{q.source_end}")
    return SourceOut(kind="report", page=q.source_page, label=f"Report · p.{q.source_page}")


def clock_left(viva: Viva) -> int:
    return seconds_left(viva.clock_seconds_used)


def _shiki_lang(q: Question) -> str:
    lang = DISPLAY_LANGUAGE.get(ext_of(q.source_path or "")) if q.source_kind == "code" else None
    return SHIKI_LANG.get(lang or "", "text")


def question_out(q: Question, viva: Viva, *, show_key_points: bool = False) -> QuestionOut:
    practice = viva.mode == "practice"
    return QuestionOut(
        id=q.id, ordinal=q.ordinal, is_follow_up=q.parent_id is not None, category=q.category, text=q.text,
        audio_url=f"/api/v1/questions/{q.id}/audio" if q.audio_document_id else None,
        source=source_out(q),
        hint=q.hint if practice else None,
        hint_code=q.source_quote if practice else None,
        hint_language=_shiki_lang(q) if practice else None,
        clock_seconds_left=clock_left(viva),
        key_points=[KeyPointOut(id=k["id"], text=k["text"]) for k in q.key_points] if show_key_points else None,
    )


def show_notes(viva: Viva, notes: bool) -> bool:
    """D28: key points only for completed vivas, or demo-mode Examiner's notes."""
    return viva.status == "completed" or (settings.demo_mode and notes)


def assessment_out(ans: Answer, q: Question, *, will_follow_up: bool) -> AssessmentOut:
    return AssessmentOut(
        classification=ans.classification or "no_answer", transcript=ans.transcript or "",
        covered=[CoveredOut(key_point_id=c["key_point_id"], text=c.get("text", ""), covered=c["covered"],
                            quote=c.get("quote")) for c in ans.covered],
        score=ans.score or 0, will_follow_up=will_follow_up, feedback=ans.feedback)


async def questions_and_answers(db: AsyncSession, viva_id: str) -> tuple[list[Question], dict[str, Answer]]:
    qs = (await db.scalars(select(Question).where(Question.viva_id == viva_id)
                           .order_by(Question.ordinal, Question.created_at))).all()
    ids = [q.id for q in qs]
    answers = (await db.scalars(select(Answer).where(Answer.question_id.in_(ids)).order_by(Answer.created_at))).all() \
        if ids else []
    by_q: dict[str, Answer] = {}
    for a in answers:
        by_q[a.question_id] = a           # latest answer wins
    return list(qs), by_q


def _answer_view(a: Answer | None) -> AnswerView | None:
    if a is None:
        return None
    ids = {c["key_point_id"] for c in a.covered if c.get("covered")}
    quotes = {c["key_point_id"]: c["quote"] for c in a.covered if c.get("covered") and c.get("quote")}
    return AnswerView(a.classification, ids, quotes, a.feedback)


def build_views(qs: list[Question], answers: dict[str, Answer]) -> list[QuestionView]:
    mains = [q for q in qs if q.parent_id is None]
    follow = {q.parent_id: q for q in qs if q.parent_id}
    views = []
    for q in mains:
        fu = follow.get(q.id)
        views.append(QuestionView(
            ordinal=q.ordinal, category=q.category, key_points=q.key_points, status=q.status,
            answer=_answer_view(answers.get(q.id)),
            follow_up=_answer_view(answers.get(fu.id)) if fu else None, follow_up_asked=fu is not None,
            source={"kind": q.source_kind, "path": q.source_path, "start": q.source_start, "end": q.source_end,
                    "page": q.source_page},
            text=q.text, override=q.override_score))
    return views


async def rescore(db: AsyncSession, viva: Viva, qs: list[Question], answers: dict[str, Answer]) -> dict:
    """Score every question and store the results on the viva (and each main answer). Caller commits."""
    out = score_all(build_views(qs, answers), await repo_info(db, viva))
    for q in qs:
        if q.parent_id is None and q.id in answers:
            answers[q.id].score = out["question_scores"].get(q.ordinal)
    viva.criterion_scores = out["criterion_scores"]
    viva.total_score, viva.band = out["total_score"], out["band"]
    viva.revision_items = out["revision_items"]
    return out


async def repo_info(db: AsyncSession, viva: Viva) -> dict:
    snap = await db.get(RepoSnapshot, viva.snapshot_id) if viva.snapshot_id else None
    if snap:
        return {"owner": snap.owner, "name": snap.name, "commit_sha": snap.commit_sha}
    owner, name = R.parse_repo_url(viva.repo_url)
    return {"owner": owner, "name": name, "commit_sha": "0" * 40}


def commit_share(contributors: list[dict], username: str | None) -> float | None:
    """S2: the student's share of the repo's recent commits (None when unknown). Context, never a verdict."""
    total = sum(c.get("commits", 0) for c in contributors)
    if not username or not total:
        return None
    mine = sum(c.get("commits", 0) for c in contributors if c["login"].lower() == username.lower())
    return round(mine / total, 3)


async def _student_name(db: AsyncSession, viva: Viva) -> str:
    student = await db.get(User, viva.student_id)
    return student.name if student else ""


def summary(viva: Viva, student_name: str) -> VivaSummary:
    owner, name = R.parse_repo_url(viva.repo_url)
    created = aware(viva.created_at)
    return VivaSummary(id=viva.id, code=viva.code, mode=viva.mode, language=viva.language or "en", status=viva.status, repo_url=viva.repo_url,
                       owner=owner, name=name, student_name=student_name, total_score=viva.total_score, band=viva.band,
                       is_quick=viva.is_quick, created_at=created.isoformat() if created else "")


async def detail(db: AsyncSession, viva: Viva, *, notes: bool = False) -> VivaDetail:
    base = summary(viva, await _student_name(db, viva))
    snap_out = None
    if viva.snapshot_id:
        snap = await db.get(RepoSnapshot, viva.snapshot_id)
        paths = (await db.scalars(select(RepoFile.path).where(RepoFile.snapshot_id == snap.id)
                                  .order_by(RepoFile.priority, RepoFile.path))).all()
        share = commit_share(snap.contributors, viva.github_username)
        snap_out = SnapshotOut(files_read=snap.files_read, bytes_read=snap.bytes_read, languages=snap.languages,
                               commit_count=snap.commit_count, contributors=snap.contributors,
                               commit_sha=snap.commit_sha, default_branch=snap.default_branch,
                               description=snap.description, files=list(paths), student_share=share)
    report_out = None
    if viva.report_document_id:
        doc = await db.get(Document, viva.report_document_id)
        report_out = ReportInfoOut(page_count=doc.page_count, sections=viva.report_sections, filename=doc.filename)
    qs, _ = await questions_and_answers(db, viva.id)
    mains = [q for q in qs if q.parent_id is None]
    show_q = viva.mode == "practice" or viva.status == "completed"
    kp = show_notes(viva, notes)
    current = next((q for q in qs if q.status == "asked"), None)
    error = None
    if viva.status == "failed" and viva.last_job_id:
        job = await db.get(Job, viva.last_job_id)
        error = job.error_message if job else None
    return VivaDetail(**base.model_dump(), snapshot=snap_out, report=report_out,
                      questions=[question_out(q, viva, show_key_points=kp) for q in mains] if show_q else None,
                      question_count=len(mains), last_job_id=viva.last_job_id, error_message=error,
                      clock_seconds_left=clock_left(viva),
                      current_question=question_out(current, viva, show_key_points=kp)
                      if current and viva.status == "in_progress" else None)


def _covered_lists(q: Question, a: Answer | None) -> tuple[list[CoveredOut], list[CoveredOut]]:
    covered_map = {c["key_point_id"]: c for c in (a.covered if a else [])}
    cov, missed = [], []
    for kp in q.key_points:
        c = covered_map.get(kp["id"])
        item = CoveredOut(key_point_id=kp["id"], text=kp["text"], covered=bool(c and c.get("covered")),
                          quote=c.get("quote") if c else None)
        (cov if item.covered else missed).append(item)
    return cov, missed


def _question_report(q: Question, a: Answer | None, score: int | None, fu: QuestionReport | None) -> QuestionReport:
    cov, missed = _covered_lists(q, a)
    return QuestionReport(
        id=q.id, ordinal=q.ordinal, category=q.category, text=q.text, source=source_out(q), status=q.status,
        source_code=q.source_quote, source_language=_shiki_lang(q),
        answer_audio_url=f"/api/v1/documents/{a.audio_document_id}/file" if a and a.audio_document_id else None,
        transcript=a.transcript if a else None, typed=bool(a and a.typed), covered=cov, missed=missed,
        classification=(a.classification if a else ("skipped" if q.status == "skipped" else None)),
        score=score, feedback=(a.feedback if a else ("Skipped" if q.status == "skipped" else None)), follow_up=fu,
        override_note=q.override_note if q.override_score is not None else None)


async def _ownership(db: AsyncSession, viva: Viva) -> str | None:
    from app.services.cohort import ownership_note
    snap = await db.get(RepoSnapshot, viva.snapshot_id) if viva.snapshot_id else None
    if not snap:
        return None
    return ownership_note(commit_share(snap.contributors, viva.github_username), viva.github_username, snap.contributors)


async def build_report(db: AsyncSession, viva: Viva) -> ReportOut:
    qs, answers = await questions_and_answers(db, viva.id)
    views = build_views(qs, answers)
    repo = await repo_info(db, viva)
    scored = score_all(views, repo)
    views_by_ordinal = {v.ordinal: v for v in views}
    follow = {q.parent_id: q for q in qs if q.parent_id}
    items = []
    for q in (q for q in qs if q.parent_id is None):
        fu_q = follow.get(q.id)
        fu = None
        if fu_q:
            fa = answers.get(fu_q.id)
            fu = _question_report(fu_q, fa, fa.score if fa else None, None)
        item = _question_report(q, answers.get(q.id), scored["question_scores"].get(q.ordinal), fu)
        if q.override_score is not None:
            item.computed_score = question_score(replace(views_by_ordinal[q.ordinal], override=None))
        if q.source_kind == "code" and q.source_quote:
            said = [item.transcript or "", fu.transcript or "" if fu else ""]
            item.mentioned, item.mentioned_lines = mentioned(q.source_quote, q.source_start or 1, said)
        items.append(item)
    started, ended = aware(viva.started_at), aware(viva.ended_at)
    duration = int((ended - started).total_seconds()) if started and ended else viva.clock_seconds_used
    return ReportOut(
        viva=summary(viva, await _student_name(db, viva)), total_score=viva.total_score if viva.total_score is not None else scored["total_score"],
        band=viva.band or scored["band"],
        criterion_scores=viva.criterion_scores or scored["criterion_scores"],
        criterion_reasons=scored["criterion_reasons"], questions=items,
        revision_items=[RevisionItem(**{k: r[k] for k in ("title", "why", "url", "path", "start", "end", "label")})
                        for r in (viva.revision_items or scored["revision_items"])],
        duration_seconds=duration, repo=repo, ownership_note=await _ownership(db, viva))
