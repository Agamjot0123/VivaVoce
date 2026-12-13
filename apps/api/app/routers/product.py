"""Spec 3 §4.1 — VivaVoce endpoints under /api/v1."""
import asyncio
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.db import aware, get_db
from app.deps import current_user, require_role
from app.domain.viva import new_viva_code
from app.domain.viva import repo as R
from app.domain.viva.clock import apply_tick
from app.errors import DomainError, Forbidden, InvalidInput, NotFound, TooLarge, Unavailable
from app.jobs import create_job, enqueue
from app.models.core import AuditLog, Document, User
from app.models.product import Answer, Question, Viva
from app.pipelines.viva import advance
from app.schemas.product import (
    AnswerTextIn,
    CohortOut,
    CreateVivaIn,
    JobStarted,
    NextOut,
    OverrideIn,
    QuickVivaIn,
    RepoPreviewOut,
    ReportOut,
    RetakeIn,
    StartOut,
    TickIn,
    TickOut,
    VivaDetail,
    VivaSummary,
)
from app.services import viva as S
from app.services.cohort import build_cohort, cohort_csv
from app.services.pdf import pdf_available, render_html, render_pdf
from app.storage import base_mime, file_response, store_document

router = APIRouter(prefix="/api/v1", tags=["vivas"])
AUDIO_MIMES = {"audio/webm", "audio/mp4", "audio/ogg", "audio/wav", "audio/mpeg", "video/webm"}


# ------------------------------------------------------------------ repos

@router.get("/repos/preview", response_model=RepoPreviewOut)
async def repo_preview(url: str = Query(...), user: User = Depends(current_user)):
    return await R.preview(url)


@router.get("/repos/cached")
async def cached_repos(user: User = Depends(current_user)):
    """Pre-cached repos (the sample project and quick-viva fallbacks — 'Try one of these instead')."""
    return R.cached_repo_list()


# ------------------------------------------------------------------ create

async def _unique_code(db: AsyncSession) -> str:
    while True:
        code = new_viva_code()
        if not await db.scalar(select(Viva.id).where(Viva.code == code)):
            return code


async def _start_prepare(db: AsyncSession, user: User, **fields) -> JobStarted:
    """Create the viva and queue its prepare_viva job."""
    viva = Viva(code=await _unique_code(db), student_id=user.id, **fields)
    db.add(viva)
    await db.flush()
    if viva.report_document_id:                    # D24: the upload is claimed by its viva
        doc = await db.get(Document, viva.report_document_id)
        doc.parent_type, doc.parent_id, doc.kind = "viva", viva.id, "report"
    job = await create_job(db, "prepare_viva", "viva", viva.id, user.id)
    viva.last_job_id = job.id
    await db.commit()
    await enqueue("prepare_viva", job.id, viva_id=viva.id)
    return JobStarted(viva_id=viva.id, job_id=job.id)


@router.post("/vivas", status_code=202, response_model=JobStarted)
async def create_viva(body: CreateVivaIn, db: AsyncSession = Depends(get_db),
                      user: User = Depends(require_role("student"))):
    R.parse_repo_url(body.repo_url)
    doc = await db.get(Document, body.report_document_id)
    if not doc or doc.owner_id != user.id or doc.mime != "application/pdf":
        raise InvalidInput("Upload your project report as a PDF first")
    return await _start_prepare(db, user, mode=body.mode, language=body.language, repo_url=body.repo_url.rstrip("/"),
                                github_username=body.github_username or None, report_document_id=doc.id)


@router.post("/vivas/quick", status_code=202, response_model=JobStarted)
async def create_quick(body: QuickVivaIn, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    R.parse_repo_url(body.repo_url)
    return await _start_prepare(db, user, mode="exam", repo_url=body.repo_url.rstrip("/"), is_quick=True)


@router.post("/vivas/sample-report")
async def sample_report(db: AsyncSession = Depends(get_db), user: User = Depends(require_role("student"))):
    """'Use the sample project': gives the caller their own copy of the seeded report document."""
    from app.seed_data import SAMPLE_REPO_URL, sample_report_bytes
    data = sample_report_bytes()
    if data is None:
        raise NotFound("Sample report missing — run the seed script")
    doc = await store_document(db, owner_id=user.id, data=data, mime="application/pdf",
                               filename="canteen_report.pdf", kind="report", parent_type="viva")
    await db.commit()
    return {"repo_url": SAMPLE_REPO_URL, "report_document_id": doc.id, "filename": doc.filename,
            "page_count": doc.page_count, "bytes": doc.bytes}


@router.post("/vivas/{viva_id}/retake", status_code=202, response_model=JobStarted)
async def retake(viva_id: str, body: RetakeIn, db: AsyncSession = Depends(get_db),
                 user: User = Depends(require_role("student"))):
    """D32: a new viva on the same repo + report."""
    old = await S.viva_for(db, viva_id, user, write=True)
    return await _start_prepare(db, user, mode=body.mode, language=old.language, repo_url=old.repo_url,
                                github_username=old.github_username, report_document_id=old.report_document_id)


# ------------------------------------------------------------------ read

@router.get("/vivas", response_model=list[VivaSummary])
async def list_vivas(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    q = select(Viva).where(Viva.is_quick.is_(False)).order_by(Viva.created_at.desc())
    if user.role != "instructor":
        q = q.where(Viva.student_id == user.id)
    vivas = (await db.scalars(q)).all()
    names = dict((await db.execute(select(User.id, User.name).where(User.id.in_({v.student_id for v in vivas})))).all())
    return [S.summary(v, names.get(v.student_id, "")) for v in vivas]


@router.get("/vivas/{viva_id}", response_model=VivaDetail)
async def get_viva(viva_id: str, notes: bool = False, db: AsyncSession = Depends(get_db),
                   user: User = Depends(current_user)):
    return await S.detail(db, await S.viva_for(db, viva_id, user), notes=notes)


# ------------------------------------------------------------------ the viva

async def _current(db: AsyncSession, viva: Viva, qid: str) -> Question:
    q = await db.get(Question, qid)
    if not q or q.viva_id != viva.id:
        raise NotFound("Question not found")
    if viva.status != "in_progress" or q.status != "asked":       # D18
        raise DomainError("That isn't the current question")
    return q


def _tick(viva: Viva) -> None:
    viva.clock_seconds_used, viva.last_tick_at = apply_tick(
        viva.clock_seconds_used, aware(viva.last_tick_at), datetime.now(UTC), status=viva.status,
        assessing=viva.assessing)


@router.post("/vivas/{viva_id}/start", response_model=StartOut)
async def start(viva_id: str, notes: bool = False, db: AsyncSession = Depends(get_db),
                user: User = Depends(current_user)):
    viva = await S.viva_for(db, viva_id, user, write=True)
    if viva.status != "ready":
        raise DomainError("This viva isn't ready to start")
    viva.status, viva.started_at, viva.last_tick_at = "in_progress", datetime.now(UTC), datetime.now(UTC)
    first = await advance(db, viva)
    if first is None:
        raise DomainError("No questions were planned")
    await db.commit()
    return StartOut(clock_seconds_left=S.clock_left(viva),
                    question=S.question_out(first, viva, show_key_points=S.show_notes(viva, notes)))


@router.post("/vivas/{viva_id}/tick", response_model=TickOut)
async def tick(viva_id: str, body: TickIn, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    viva = await S.viva_for(db, viva_id, user, write=True)
    if not viva.is_quick:
        _tick(viva)
        await db.commit()
    return TickOut(clock_seconds_left=S.clock_left(viva))


@router.post("/vivas/{viva_id}/questions/{qid}/answer", status_code=202)
async def answer(viva_id: str, qid: str, request: Request, db: AsyncSession = Depends(get_db),
                 user: User = Depends(current_user)):
    viva = await S.viva_for(db, viva_id, user, write=True)
    q = await _current(db, viva, qid)
    ctype = request.headers.get("content-type", "")
    if ctype.startswith("multipart/"):
        form = await request.form()
        f = form.get("audio")
        if f is None or not hasattr(f, "read"):
            raise InvalidInput("Attach the recording as 'audio'")
        data = await f.read()
        if len(data) > settings.max_audio_mb * 1024 * 1024:
            raise TooLarge(f"Recordings are limited to {settings.max_audio_mb} MB")
        mime = base_mime(f.content_type or "audio/webm")
        if mime not in AUDIO_MIMES:
            raise InvalidInput("Unsupported audio format")
        try:
            duration_ms = min(int(float(form.get("duration_ms") or 0)), 90_000) or None
        except (ValueError, OverflowError):          # "inf" overflows int()
            duration_ms = None
        doc = await store_document(db, owner_id=user.id, data=data, mime=mime, filename=f"answer-{q.ordinal}.webm",
                                   kind="answer_audio", parent_type="viva", parent_id=viva.id)
        ans = Answer(question_id=q.id, audio_document_id=doc.id, typed=False, duration_ms=duration_ms)
        browser = str(form.get("browser_transcript") or "")[:4000] or None     # D45
    else:
        try:
            body = AnswerTextIn.model_validate(await request.json())
        except (ValueError, ValidationError) as e:     # bad JSON or wrong shape → the usual 422, not a 500
            raise RequestValidationError(e.errors() if isinstance(e, ValidationError) else
                                         [{"loc": ("body",), "msg": "Invalid JSON", "type": "json_invalid"}]) from e
        ans = Answer(question_id=q.id, typed=True, transcript=body.text.strip(), asr_provider="typed")
        browser = None
    # claim the viva atomically: a second answer sent while one is being checked must not advance it twice
    claimed = await db.execute(update(Viva).where(Viva.id == viva.id, Viva.assessing.is_(False))
                               .values(assessing=True))
    if claimed.rowcount != 1:
        raise DomainError("Still checking your previous answer")
    db.add(ans)
    if not viva.is_quick:
        _tick(viva)
    job = await create_job(db, "assess_answer", "question", q.id, user.id)
    await db.commit()
    await enqueue("assess_answer", job.id, question_id=q.id, answer_id=ans.id, browser_transcript=browser)
    return {"job_id": job.id}


@router.post("/vivas/{viva_id}/questions/{qid}/skip", response_model=NextOut)
async def skip(viva_id: str, qid: str, notes: bool = False, db: AsyncSession = Depends(get_db),
               user: User = Depends(current_user)):
    viva = await S.viva_for(db, viva_id, user, write=True)
    q = await _current(db, viva, qid)
    if viva.assessing:
        raise DomainError("Still checking your previous answer")
    _tick(viva)
    q.status = "skipped"
    db.add(Answer(question_id=q.id, classification="skipped", score=0, feedback="Skipped"))
    nxt = await advance(db, viva)            # a skipped follow-up also moves on to the next main question
    await db.commit()
    return NextOut(next=S.question_out(nxt, viva, show_key_points=S.show_notes(viva, notes)) if nxt else None,
                   clock_seconds_left=S.clock_left(viva))


@router.post("/vivas/{viva_id}/end", status_code=202)
async def end(viva_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    viva = await S.viva_for(db, viva_id, user, write=True)
    if viva.is_quick:
        viva.status, viva.ended_at = "completed", datetime.now(UTC)
        await db.commit()
        return {"job_id": None}
    if viva.status == "completed":
        return {"job_id": viva.last_job_id}
    if viva.status not in ("in_progress", "scoring"):
        raise DomainError("This viva hasn't started")
    _tick(viva)
    viva.status, viva.ended_at = "scoring", datetime.now(UTC)
    job = await create_job(db, "score_viva", "viva", viva.id, user.id)
    viva.last_job_id = job.id
    await db.commit()
    await enqueue("score_viva", job.id, viva_id=viva.id)
    return {"job_id": job.id}


# ------------------------------------------------------------------ report

@router.get("/vivas/{viva_id}/report", response_model=ReportOut)
async def report(viva_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    viva = await S.viva_for(db, viva_id, user)
    if viva.status != "completed":
        raise DomainError("The report is ready once the viva is scored")
    return await S.build_report(db, viva)


@router.put("/vivas/{viva_id}/questions/{qid}/override", response_model=ReportOut)
async def override_mark(viva_id: str, qid: str, body: OverrideIn, db: AsyncSession = Depends(get_db),
                        user: User = Depends(require_role("instructor"))):
    """D68: an instructor adjusts one question's mark (or clears the adjustment); totals are recomputed."""
    viva = await S.viva_for(db, viva_id, user)
    if viva.status != "completed":
        raise DomainError("Marks can be adjusted once the viva is scored")
    q = await db.get(Question, qid)
    if not q or q.viva_id != viva.id or q.parent_id is not None or q.status == "not_asked":
        raise NotFound("Question not found")
    note = body.note.strip()
    if body.score is not None and not note:
        raise InvalidInput("Give a reason for the adjustment — the student sees it")
    before = {"score": q.override_score, "note": q.override_note, "total": viva.total_score}
    q.override_score, q.override_note = body.score, (note if body.score is not None else None)
    qs, answers = await S.questions_and_answers(db, viva.id)
    out = await S.rescore(db, viva, qs, answers)
    db.add(AuditLog(actor_id=user.id, actor_kind="user", action="question.override", subject_type="question",
                    subject_id=q.id, before=before,
                    after={"score": body.score, "note": q.override_note, "total": out["total_score"]}))
    await db.commit()
    return await S.build_report(db, viva)


@router.get("/vivas/{viva_id}/report.pdf")
async def report_pdf(viva_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    if not pdf_available():
        raise Unavailable("PDF export isn't installed on this server — use Print instead")
    rep = await report(viva_id, db, user)
    pdf = await asyncio.to_thread(render_pdf, rep)          # WeasyPrint layout is CPU-bound
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{rep.viva.code}.pdf"'})


@router.get("/vivas/{viva_id}/report.html", response_class=HTMLResponse)
async def report_html(viva_id: str, db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    return HTMLResponse(render_html(await report(viva_id, db, user)))


@router.get("/questions/{qid}/audio")
async def question_audio(qid: str, request: Request, db: AsyncSession = Depends(get_db),
                         user: User = Depends(current_user)):
    q = await db.get(Question, qid)
    if not q:
        raise NotFound()
    viva = await db.get(Viva, q.viva_id)
    if not S.can_read(user, viva) or not q.audio_document_id:
        raise NotFound()
    doc = await db.get(Document, q.audio_document_id)
    return await file_response(request, db, doc)


# ------------------------------------------------------------------ cohort (stretch S1, S5)

@router.get("/cohort", response_model=CohortOut)
async def cohort(db: AsyncSession = Depends(get_db), user: User = Depends(require_role("instructor"))):
    return await build_cohort(db)


@router.get("/cohort.csv")
async def cohort_export(db: AsyncSession = Depends(get_db), user: User = Depends(require_role("instructor"))):
    return Response(cohort_csv(await build_cohort(db)), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="vivavoce-cohort.csv"'})


# ------------------------------------------------------------------ demo

@router.post("/demo/reset", status_code=204)
async def demo_reset(user: User = Depends(current_user)):
    if not settings.demo_mode:
        raise Forbidden("Demo reset is only available in demo mode")
    from app.seed_data import reset_demo
    await reset_demo()
    return Response(status_code=204)

