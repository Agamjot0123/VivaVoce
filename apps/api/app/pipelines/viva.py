"""Spec 3 §7 — prepare_viva, assess_answer, score_viva."""
import asyncio
import time
from datetime import UTC, datetime

import structlog
from sqlalchemy import func, select, update

from app.ai import gateway, speech
from app.ai.ocr import ocr_pdf
from app.db import SessionLocal
from app.domain.viva import passages as P
from app.domain.viva import plan as PL
from app.domain.viva import repo as R
from app.domain.viva.clock import follow_up_allowed, out_of_time, seconds_left
from app.domain.viva.scoring import provisional_score, question_score
from app.domain.viva.verify import apply_guards, build_covered, heuristic_assess, is_no_answer
from app.errors import AppError
from app.events import emit
from app.jobs import JobFailed, task
from app.models.core import Document, Job
from app.models.product import Answer, Question, RepoFile, RepoSnapshot, Viva
from app.schemas.product import Assessment, QuestionPlan, QuickQuestion
from app.services.viva import (
    assessment_out,
    build_views,
    question_out,
    questions_and_answers,
    rescore,
)
from app.storage import read_document, store_document

log = structlog.get_logger()
QUICK_TOP_PASSAGES = 10
TTS_CONCURRENCY = 4


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)


async def _fail(db, viva: Viva, message: str):
    viva.status = "failed"
    await db.commit()
    raise JobFailed(message)


async def _upsert_snapshot(db, snap: dict) -> RepoSnapshot:
    existing = await db.scalar(select(RepoSnapshot).where(
        RepoSnapshot.owner == snap["owner"], RepoSnapshot.name == snap["name"],
        RepoSnapshot.commit_sha == snap["commit_sha"]))
    if existing:
        return existing
    files = snap["files"]
    row = RepoSnapshot(owner=snap["owner"], name=snap["name"], default_branch=snap["default_branch"],
                       commit_sha=snap["commit_sha"], description=snap.get("description"), stars=snap.get("stars"),
                       languages=snap.get("languages") or {}, commit_count=snap.get("commit_count"),
                       contributors=snap.get("contributors") or [], files_read=len(files),
                       bytes_read=sum(f["bytes"] for f in files))
    db.add(row)
    await db.flush()
    for f in files:
        db.add(RepoFile(snapshot_id=row.id, path=f["path"], language=f.get("language"), bytes=f["bytes"],
                        line_count=f["line_count"], content=f["content"], symbols=f.get("symbols") or [],
                        priority=f["priority"]))
    await db.flush()
    return row


async def load_files(db, snapshot_id: str) -> list[dict]:
    rows = (await db.scalars(select(RepoFile).where(RepoFile.snapshot_id == snapshot_id)
                             .order_by(RepoFile.priority, RepoFile.path))).all()
    return [{"path": r.path, "content": r.content, "symbols": r.symbols, "priority": r.priority,
             "language": r.language} for r in rows]


_ASR_IDS: dict[str, list[str]] = {}     # snapshots are immutable (one per commit), so cache per process


async def _asr_identifiers(db, snapshot_id: str | None) -> list[str]:
    """Code identifiers that prime Whisper; computed once per snapshot instead of on every answer."""
    if not snapshot_id:
        return []
    if snapshot_id not in _ASR_IDS:
        _ASR_IDS[snapshot_id] = P.top_identifiers(await load_files(db, snapshot_id))
    return _ASR_IDS[snapshot_id]


def _question_row(viva_id: str, ordinal: int, pq: dict, p: P.Passage) -> Question:
    kps = []
    for i, k in enumerate(pq["key_points"], 1):
        item = {"id": f"k{i}", "text": k["text"], "weight": int(k.get("weight") or 1)}
        if k.get("open"):
            item["open"] = True
        kps.append(item)
    return Question(viva_id=viva_id, ordinal=ordinal, category=pq["category"], text=pq["text"].strip(),
                    source_kind=p.kind, source_path=p.path, source_start=p.start, source_end=p.end,
                    source_page=p.page, source_quote=p.text, key_points=kps, hint=pq.get("hint"))


async def _voice(db, viva: Viva, questions: list[Question]) -> int:
    sem = asyncio.Semaphore(TTS_CONCURRENCY)

    async def one(q: Question):
        async with sem:
            return q, await speech.synthesize(q.text, "en")

    made = 0
    for q, audio in await asyncio.gather(*(one(q) for q in questions)):
        if audio:
            doc = await store_document(db, owner_id=viva.student_id, data=audio, mime=speech.sniff_audio_mime(audio),
                                       filename=f"question-{q.ordinal}.mp3", kind="question_audio",
                                       parent_type="viva", parent_id=viva.id)
            q.audio_document_id = doc.id
            made += 1
    return made


async def recover_interrupted() -> int:
    """On startup with in-process jobs: anything still queued/running died with the previous process (a deploy or
    a free host's restart). Fail those jobs and put their vivas back where the student can retry."""
    async with SessionLocal() as db:
        n = (await db.execute(update(Job).where(Job.status.in_(("queued", "running"))).values(
            status="failed", error_code="job.interrupted", finished_at=datetime.now(UTC),
            error_message="The server restarted while this was running. Please try again."))).rowcount
        await db.execute(update(Viva).where(Viva.status == "preparing").values(status="failed"))
        await db.execute(update(Viva).where(Viva.status == "scoring").values(status="in_progress"))
        await db.commit()
    return n


# ====================================================================== prepare_viva

async def _reset_status(viva_id: str, current: str, to: str) -> None:
    """Safety net for unexpected errors: never leave a viva stuck in a transient status."""
    async with SessionLocal() as db:
        await db.execute(update(Viva).where(Viva.id == viva_id, Viva.status == current).values(status=to))
        await db.commit()


@task("prepare_viva")
async def prepare_viva(job_id: str, viva_id: str) -> None:
    try:
        await _prepare_viva(job_id, viva_id)
    except Exception:
        await _reset_status(viva_id, "preparing", "failed")      # prep page then offers "Try again"
        raise


async def _prepare_viva(job_id: str, viva_id: str) -> None:
    async with SessionLocal() as db:
        viva = await db.get(Viva, viva_id)

        # 1 fetch_repo
        t0 = time.perf_counter()
        await emit(db, job_id, "fetch_repo", "Fetching repository", "started", {"progress": 5})
        try:
            snap, warnings = await R.fetch_snapshot(viva.repo_url)
        except AppError as e:
            await _fail(db, viva, e.detail or e.title)
        snapshot = await _upsert_snapshot(db, snap)
        viva.snapshot_id = snapshot.id
        await db.commit()
        await emit(db, job_id, "fetch_repo", "Fetching repository", "done",
                   {"ms": _ms(t0), "progress": 15, "commit_sha": snapshot.commit_sha})

        # 2 read_files
        t0 = time.perf_counter()
        n = snapshot.files_read
        await emit(db, job_id, "read_files", f"Reading {n} files", "started", {"progress": 20})
        for w in warnings:
            await emit(db, job_id, "read_files", w, "warning")
        files = await load_files(db, snapshot.id)
        await emit(db, job_id, "read_files", f"Reading {n} files", "done",
                   {"ms": _ms(t0), "files": n, "progress": 30})

        # 3 read_report
        sections: list[dict] = []
        if viva.report_document_id:
            t0 = time.perf_counter()
            doc = await db.get(Document, viva.report_document_id)
            pages_n = doc.page_count or 0
            label = f"Reading your report ({pages_n} pages)"
            await emit(db, job_id, "read_report", label, "started", {"progress": 35})
            try:
                ocr = await asyncio.to_thread(ocr_pdf, await read_document(db, doc))   # CPU-bound: keep the loop free
                doc.ocr_text, doc.ocr_engine, doc.ocr_confidence, doc.status = ocr.text, ocr.engine, 1.0, "ready"
                doc.page_count = len(ocr.pages)
                sections = P.detect_sections(ocr.pages)
                viva.report_sections = [{"title": s["title"], "page": s["page"]} for s in sections]
                await db.commit()
                await emit(db, job_id, "read_report", f"Reading your report ({len(ocr.pages)} pages)", "done",
                           {"ms": _ms(t0), "pages": len(ocr.pages), "sections": len(sections), "progress": 45})
            except Exception as e:  # noqa: BLE001
                log.warning("report_read_failed", error=str(e))
                await emit(db, job_id, "read_report", "Couldn't read the report; using code only", "warning")

        # 4 map
        t0 = time.perf_counter()
        await emit(db, job_id, "map", "Mapping your project", "started", {"progress": 50})
        code = P.code_candidates(files)
        report = [] if viva.is_quick else P.report_candidates(sections)
        for p in code + report:
            clean, removed = P.strip_injection(p.text)
            if removed:
                p.text = clean
                await emit(db, job_id, "map", f"Removed suspicious text from {p.path or 'your report'}", "warning")
        if len(code) < 4:
            await _fail(db, viva, "We need a bit more code to ask good questions (at least 4 functions or classes).")
        pmap = P.project_map(snap, files)
        await emit(db, job_id, "map", "Mapping your project", "done",
                   {"ms": _ms(t0), "code_passages": len(code), "report_passages": len(report), "progress": 60})

        # 5 plan
        t0 = time.perf_counter()
        label = "Planning 1 question" if viva.is_quick else "Planning 8 questions"
        await emit(db, job_id, "plan", label, "started", {"progress": 65})
        if viva.is_quick:
            questions = await _plan_quick(db, viva, code, pmap)
        else:
            questions = await _plan_full(db, viva, code, report, pmap)
        await db.commit()
        await emit(db, job_id, "plan", label, "done", {"ms": _ms(t0), "questions": len(questions), "progress": 80})

        # 6 voice
        t0 = time.perf_counter()
        await emit(db, job_id, "voice", "Recording the examiner's voice", "started", {"progress": 85})
        made = await _voice(db, viva, questions)
        viva.status = "ready"
        await db.commit()
        await emit(db, job_id, "voice", "Recording the examiner's voice", "done",
                   {"ms": _ms(t0), "audio": made, "browser_voice": made < len(questions), "progress": 100})


async def _plan_full(db, viva: Viva, code: list[P.Passage], report: list[P.Passage], pmap: str) -> list[Question]:
    passages = {p.id: p for p in code + report}
    variables = {"project_map": pmap, "passages": P.format_passages(code + report), "retry_note": ""}
    # Groq free tier caps a request (prompt + max_tokens) at 8k tokens: this trimmed prompt is ~3.5k
    smaller = {**variables, "project_map": pmap[:1500], "passages": P.compact_passages(code + report, 7000)}
    plan = await gateway.complete("plan_questions", QuestionPlan, variables, temperature=0.2, max_output_tokens=4096,
                                  mock=lambda: {"questions": PL.mock_plan(passages)}, smaller=smaller)
    check = PL.check_plan([q.model_dump() for q in plan.questions], passages)
    if not check.ok:
        variables["retry_note"] = check.retry_message()
        smaller["retry_note"] = variables["retry_note"]
        retry = await gateway.complete("plan_questions", QuestionPlan, variables, temperature=0.2,
                                       max_output_tokens=4096, mock=lambda: {"questions": PL.mock_plan(passages)},
                                       smaller=smaller)
        check = PL.merge_checks(check, PL.check_plan([q.model_dump() for q in retry.questions], passages), passages)
    if not check.ok:
        check = PL.fill_with_fallbacks(check, passages)
    rows = [_question_row(viva.id, i, pq, passages[pq["source_id"]])
            for i, pq in enumerate(PL.order_questions(check.by_category), 1)]
    for r in rows:
        db.add(r)
    await db.flush()
    return rows


async def _plan_quick(db, viva: Viva, code: list[P.Passage], pmap: str) -> list[Question]:
    top = code[:QUICK_TOP_PASSAGES]
    passages = {p.id: p for p in top}
    best = next((p for p in top if p.symbol_kind in ("function", "route")), top[0])
    out = await gateway.complete("quick_question", QuickQuestion,
                                 {"project_map": pmap, "passages": P.format_passages(top)}, temperature=0.2,
                                 mock=lambda: {"question": PL.fallback_question("walkthrough", best)},
                                 smaller={"project_map": pmap[:1500], "passages": P.compact_passages(top, 7000)})
    pq = out.question.model_dump()
    pq["category"] = "walkthrough"
    check = PL.check_plan([pq], passages)
    if not check.by_category["walkthrough"]:
        pq = PL.fallback_question("walkthrough", best)
    row = _question_row(viva.id, 1, pq, passages[pq["source_id"]])
    db.add(row)
    await db.flush()
    return [row]


# ====================================================================== assess_answer

@task("assess_answer")
async def assess_answer(job_id: str, question_id: str, answer_id: str, browser_transcript: str | None = None) -> None:
    async with SessionLocal() as db:
        ans = await db.get(Answer, answer_id)
        q = await db.get(Question, question_id)
        viva = await db.get(Viva, q.viva_id)
        try:
            await _assess(db, job_id, viva, q, ans, browser_transcript)
        except Exception:
            await db.rollback()       # a failed flush would otherwise block the commit below
            raise
        finally:
            viva.assessing = False
            viva.last_tick_at = datetime.now(UTC)
            await db.commit()


async def _assess(db, job_id: str, viva: Viva, q: Question, ans: Answer, browser_transcript: str | None = None) -> None:
    # transcribe
    t0 = time.perf_counter()
    await emit(db, job_id, "transcribe", "Listening to your answer", "started")
    if not ans.typed and ans.audio_document_id and not ans.transcript:
        doc = await db.get(Document, ans.audio_document_id)
        ids = await _asr_identifiers(db, viva.snapshot_id)
        hinglish = viva.language == "hinglish"            # S3: Sarvam's code-mix mode handles Hindi-English best
        audio = await read_document(db, doc)
        t = await speech.transcribe(audio, doc.mime, viva.language or "en", prompt=", ".join(ids),
                                    providers=["sarvam", "groq", "mock"] if hinglish else ["groq", "sarvam", "mock"])
        ans.transcript, ans.asr_provider = t.text, t.provider
        if not (t.text or "").strip() and (browser_transcript or "").strip():     # D45
            ans.transcript, ans.asr_provider = browser_transcript.strip()[:4000], "browser"
        await db.commit()
    await emit(db, job_id, "transcribe", "Listening to your answer", "done",
               {"ms": _ms(t0), "transcript": ans.transcript or "", "provider": ans.asr_provider})

    # assess
    t0 = time.perf_counter()
    await emit(db, job_id, "assess", "Checking your answer against the code", "started")
    transcript = ans.transcript or ""
    parent = await db.get(Question, q.parent_id) if q.parent_id else None
    follow_text = None
    if is_no_answer(transcript, ans.duration_ms, ans.typed):
        cls = "no_answer"
        covered = build_covered(q.key_points, [], transcript)
        ans.feedback = "No answer was recorded — try saying at least a couple of sentences."
    else:
        prev = None
        if parent:
            pa = await db.scalar(select(Answer).where(Answer.question_id == parent.id).order_by(Answer.created_at.desc()))
            prev = pa.transcript if pa else None
        variables = {"question": q.text, "passage": q.source_quote,
                     "key_points": "\n".join(f"{k['id']}: {k['text']}" for k in q.key_points),
                     "previous_answer": prev, "transcript": transcript, "hinglish": viva.language == "hinglish"}
        result = await gateway.complete("assess_answer", Assessment, variables, temperature=0.0,
                                        mock=lambda: heuristic_assess(q.key_points, transcript, q.source_quote))
        cls, follow_text = apply_guards(result.classification, result.follow_up_question, result.feedback)
        covered = build_covered(q.key_points, [p.model_dump() for p in result.points], transcript)
        ans.feedback = result.feedback
    ans.classification = cls
    ans.covered = covered
    q.status = "answered"

    # follow-up decision (main questions only, D31 idempotent)
    left = seconds_left(viva.clock_seconds_used)
    n_follow = await db.scalar(select(func.count()).select_from(Question).where(
        Question.viva_id == viva.id, Question.parent_id.is_not(None)))
    existing_fu = await db.scalar(select(Question).where(Question.parent_id == q.id)) if not parent else None
    will_follow = (not viva.is_quick and parent is None and existing_fu is None
                   and follow_up_allowed(cls, n_follow, left))
    if will_follow and not follow_text:
        first = next((c for c in covered if not c["covered"]), None)
        follow_text = f"Can you be more specific about this: {first['text'] if first else 'the code involved'}?"

    covered_ids = {c["key_point_id"] for c in covered if c["covered"]}
    if parent:
        qs, answers = await questions_and_answers(db, viva.id)
        answers[q.id] = ans
        view = next(v for v in build_views(qs, answers) if v.ordinal == parent.ordinal)
        ans.score = question_score(view) or 0
    else:
        ans.score = provisional_score(q.key_points, covered_ids, cls, follow_up_pending=will_follow)
    await db.commit()
    await emit(db, job_id, "assess", "Checking your answer against the code", "done",
               {"ms": _ms(t0), "classification": cls,
                "covered": [{k: c[k] for k in ("key_point_id", "covered", "quote")} for c in covered]})

    # next
    t0 = time.perf_counter()
    await emit(db, job_id, "next", "Preparing the next question", "started")
    nxt: Question | None = None
    if will_follow:
        nxt = existing_fu or Question(
            viva_id=viva.id, ordinal=q.ordinal, parent_id=q.id, category=q.category, text=follow_text.strip(),
            source_kind=q.source_kind, source_path=q.source_path, source_start=q.source_start,
            source_end=q.source_end, source_page=q.source_page, source_quote=q.source_quote,
            key_points=q.key_points, hint=q.hint, status="asked")
        db.add(nxt)
        await db.flush()
        audio = await speech.synthesize(nxt.text, "en")
        if audio:
            doc = await store_document(db, owner_id=viva.student_id, data=audio, mime=speech.sniff_audio_mime(audio),
                                       filename=f"followup-{q.ordinal}.mp3", kind="question_audio",
                                       parent_type="viva", parent_id=viva.id)
            nxt.audio_document_id = doc.id
    elif not viva.is_quick:
        nxt = await advance(db, viva)
    await db.commit()
    detail = {"ms": _ms(t0),
              "assessment": assessment_out(ans, q, will_follow_up=will_follow).model_dump(),
              "next": question_out(nxt, viva, show_key_points=False).model_dump() if nxt else None,
              "clock_seconds_left": seconds_left(viva.clock_seconds_used)}
    await emit(db, job_id, "next", "Preparing the next question", "done", detail)


async def advance(db, viva: Viva) -> Question | None:
    """Make the next pending main question current, or mark the rest not_asked when time is out."""
    pending = (await db.scalars(select(Question).where(Question.viva_id == viva.id, Question.parent_id.is_(None),
                                                        Question.status == "pending").order_by(Question.ordinal))).all()
    if out_of_time(viva.clock_seconds_used):
        for p in pending:
            p.status = "not_asked"
        return None
    if not pending:
        return None
    pending[0].status = "asked"
    return pending[0]


# ====================================================================== score_viva

@task("score_viva")
async def score_viva(job_id: str, viva_id: str) -> None:
    try:
        await _score_viva(job_id, viva_id)
    except Exception:
        await _reset_status(viva_id, "scoring", "in_progress")   # the student can press End again
        raise


async def _score_viva(job_id: str, viva_id: str) -> None:
    async with SessionLocal() as db:
        viva = await db.get(Viva, viva_id)
        t0 = time.perf_counter()
        await emit(db, job_id, "score", "Scoring 8 answers", "started", {"progress": 10})
        qs, answers = await questions_and_answers(db, viva.id)
        for q in qs:
            if q.status in ("pending", "asked") and q.id not in answers:
                q.status = "not_asked"
        out = await rescore(db, viva, qs, answers)
        await db.commit()
        await emit(db, job_id, "score", "Scoring 8 answers", "done",
                   {"ms": _ms(t0), "total": out["total_score"], "band": out["band"], "progress": 50})

        t0 = time.perf_counter()
        await emit(db, job_id, "revise", "Choosing what to revise", "started")
        await db.commit()
        await emit(db, job_id, "revise", "Choosing what to revise", "done", {"ms": _ms(t0), "progress": 75})

        t0 = time.perf_counter()
        await emit(db, job_id, "pdf", "Preparing your report", "started")
        viva.status = "completed"
        viva.ended_at = viva.ended_at or datetime.now(UTC)
        await db.commit()
        from app.services.pdf import pdf_available
        await emit(db, job_id, "pdf", "Preparing your report", "done",
                   {"ms": _ms(t0), "pdf": pdf_available(), "progress": 100})
