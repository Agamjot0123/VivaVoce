"""Seed data (Spec 3 §8): demo users, the sample project snapshot + report, a plan replay for the sample
project, and the completed VIVA-DEMO-01 session. Used by scripts/seed.py and POST /demo/reset."""
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import structlog
from sqlalchemy import delete, exists, or_, select

from app.ai import gateway
from app.ai.ocr import ocr_pdf
from app.config import settings
from app.db import SessionLocal
from app.deps import hash_password
from app.domain.viva import DEMO_CODE
from app.domain.viva import passages as P
from app.domain.viva import repo as R
from app.domain.viva.verify import verify_quote
from app.models.core import Document, FileBlob, User
from app.models.product import Answer, Question, Viva
from app.schemas.product import QuestionPlan
from app.services.viva import build_views, questions_and_answers, repo_info

log = structlog.get_logger()

SEED = Path(settings.seed_dir)
SAMPLE_DIR = SEED / "sample-repo" / "campus-canteen-queue"
SAMPLE_OWNER, SAMPLE_NAME = "vivavoce-demo", "campus-canteen-queue"
SAMPLE_REPO_URL = f"https://github.com/{SAMPLE_OWNER}/{SAMPLE_NAME}"
REPORT_MD = SEED / "documents" / "viva" / "canteen_report.md"
REPORT_PDF = SEED / "documents" / "viva" / "canteen_report.pdf"
DEMO_PASSWORD = "demo1234"

USERS = [
    {"email": "arjun@demo.vivavoce.app", "name": "Arjun Mehta", "role": "student"},
    {"email": "lakshmi.iyer@demo.vivavoce.app", "name": "Prof. Lakshmi Iyer", "role": "instructor"},
]

# S1 cohort: classmates who did the same sample project. Profile = one letter per question:
# d = the demo answer (with its follow-up), g = the better answer straight away, s = skipped.
COHORT = [
    ("priya.nair@demo.vivavoce.app", "Priya Nair", "VIVA-DEMO-02", "gggggggg", "teammate-1", 371),
    ("rohan.das@demo.vivavoce.app", "Rohan Das", "VIVA-DEMO-03", "dsdsdddd", "teammate-2", 418),
    ("sneha.kulkarni@demo.vivavoce.app", "Sneha Kulkarni", "VIVA-DEMO-04", "dgdgdgds", None, 336),
    ("kabir.singh@demo.vivavoce.app", "Kabir Singh", "VIVA-DEMO-05", "ssddsdds", "kabir-s", 254),
    ("meera.pillai@demo.vivavoce.app", "Meera Pillai", "VIVA-DEMO-06", "dgdddgdg", None, 389),
]


# ---------------------------------------------------------------- sample repo + report

def sample_sha() -> str:
    h = hashlib.sha1()
    for p in sorted(SAMPLE_DIR.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(SAMPLE_DIR).as_posix().encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def build_sample_cache() -> dict:
    snap = R.snapshot_from_local_dir(
        SAMPLE_DIR, SAMPLE_OWNER, SAMPLE_NAME, sample_sha(),
        description="Order from your phone, get a token, watch the live board — no canteen line.",
        contributors=[{"login": "arjun-mehta-demo", "commits": 12}, {"login": "teammate-1", "commits": 10},
                      {"login": "teammate-2", "commits": 8}], commit_count=30)
    for old in settings.github_cache_dir.glob(f"{SAMPLE_OWNER}__{SAMPLE_NAME}__*.json") \
            if settings.github_cache_dir.exists() else []:
        if not old.name.endswith(f"{snap['commit_sha']}.json"):
            old.unlink()
    R.write_cache(snap)
    return snap


def build_report_pdf(force: bool = False) -> bytes:
    if REPORT_PDF.exists() and not force:
        return REPORT_PDF.read_bytes()
    import pymupdf
    doc = pymupdf.open()
    for page_text in REPORT_MD.read_text().split("<<<PAGE>>>"):
        page = doc.new_page(width=595, height=842)
        y = 56
        for para in [p.strip() for p in page_text.strip().split("\n") if p.strip()]:
            heading = para[:1].isdigit() and len(para.split()) <= 6
            size = 13 if heading else 10.5
            rect = pymupdf.Rect(56, y, 539, 800)
            rc = page.insert_textbox(rect, para, fontsize=size, fontname="hebo" if heading else "helv", align=0)
            used = (rect.height - rc) if rc >= 0 else rect.height
            y += used + (8 if heading else 10)
        page.insert_text((56, 820), f"Campus Canteen Queue — page {doc.page_count}", fontsize=8, fontname="helv")
    doc.set_metadata({"title": "Campus Canteen Queue: Project Report", "author": "Arjun Mehta et al.",
                      "creationDate": "D:20261120000000Z", "modDate": "D:20261120000000Z"})
    data = doc.tobytes(garbage=3, deflate=True)
    REPORT_PDF.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PDF.write_bytes(data)
    return data


def sample_report_bytes() -> bytes | None:
    return REPORT_PDF.read_bytes() if REPORT_PDF.exists() else None


# ---------------------------------------------------------------- the hand-written sample plan

# (category, source: ("code", symbol) | ("report", heading prefix), text, key points, hint)
SAMPLE_PLAN = [
    ("design", ("code", "assign_token"),
     "Why does assign_token lock the latest token row instead of using a Redis counter?",
     ["SELECT FOR UPDATE locks the counter's latest token row so concurrent orders are serialised",
      "Token and order are inserted in one transaction, so both exist or neither",
      "A Redis counter could drift from the database if the order insert failed"],
     "Look at the query in assign_token and where the transaction commits."),
    ("walkthrough", ("code", "Board"),
     "Walk me through what Board.tsx does when the SSE connection drops.",
     ["onerror marks the board as disconnected and shows Reconnecting",
      "EventSource reconnects automatically, using the server's retry of 3000 ms",
      "onopen calls refresh to refetch current tokens missed while disconnected",
      "The effect cleanup closes the EventSource when the page unmounts"],
     "Follow the EventSource handlers inside the useEffect."),
    ("tradeoff", ("report", "3.1"),
     "Why did you choose Server-Sent Events rather than WebSockets for the token board?",
     ["The board only receives updates and never sends data back",
      "EventSource reconnects automatically after a network drop",
      "SSE is plain HTTP and passes through the college proxy",
      "Cost: SSE is one-directional and text-only"],
     "Re-read section 3.1 of your report."),
    ("failure", ("code", "estimate_wait"),
     "What does estimate_wait return for a counter where only 2 orders have been served so far?",
     ["It averages only the 2 available service times instead of 20",
      "It multiplies the average by the number of tokens still waiting",
      "With so few samples one slow order distorts the estimate"],
     "Trace estimate_wait when recent_service_times returns two values."),
    ("design", ("report", "2 Problem"),
     "Why can students place an order without logging in, and what stops abuse?",
     ["Ordering must be fast, without an account, password or app install",
      "A phone number plus a one-time password identifies the student",
      "A limit of three open orders per phone number prevents fake orders"],
     "Your problem statement explains both constraints."),
    ("walkthrough", ("code", "/orders"),
     "Walk me through how POST /orders handles a request, including the check in limits.py.",
     ["verify_otp checks the one-time password first",
      "check_order_limit counts open orders for the phone and returns 429 at three",
      "order_total prices the lines and rejects unavailable items with 422",
      "assign_token gives the token in the same transaction before commit"],
     "Read place_order top to bottom."),
    ("tradeoff", ("code", "recent_service_times"),
     "What did you give up by averaging only the last 20 service times in recent_service_times?",
     ["A short window reacts quickly to changes like a slow cook or a rush",
      "Older history is ignored, so the estimate is noisier",
      "At opening time there are fewer than 20 samples, so it is unreliable",
      "Each call queries the database for the latest served tokens"],
     "Think about what the window parameter includes and excludes."),
    ("failure", ("code", "token_events"),
     "What happens to an open token board if Redis restarts while token_events is streaming?",
     ["The pub/sub subscription drops and the generator ends, closing the stream",
      "The browser's EventSource reconnects and subscribes again",
      "Tokens served during the gap are lost until the board refetches"],
     "Read the docstring of token_events and the Board page's onopen handler."),
]


def sample_passages(snap: dict, pdf: bytes) -> tuple[list[P.Passage], list[P.Passage], list[dict], str]:
    """Exactly what prepare_viva computes for the sample project (files in DB order: priority, path)."""
    files = sorted(snap["files"], key=lambda f: (f["priority"], f["path"]))
    code = P.code_candidates(files)
    report = P.report_candidates(P.detect_sections(ocr_pdf(pdf).pages))
    for p in code + report:
        p.text, _ = P.strip_injection(p.text)
    return code, report, files, P.project_map(snap, files)


def _find(code: list[P.Passage], report: list[P.Passage], src: tuple[str, str]) -> P.Passage:
    kind, key = src
    if kind == "code":
        for p in code:
            if p.symbol == key or (p.symbol_kind == "route" and key.startswith("/") and key in p.text):
                return p
    else:
        for p in report:
            if (p.title or "").startswith(key):
                return p
    raise LookupError(f"Sample plan source not found among passages: {src}")


def sample_plan_questions(code, report) -> list[dict]:
    out = []
    for cat, src, text, kps, hint in SAMPLE_PLAN:
        p = _find(code, report, src)
        out.append({"category": cat, "source_id": p.id, "text": text, "hint": hint,
                    "key_points": [{"id": f"k{i}", "text": k, "weight": 1} for i, k in enumerate(kps, 1)]})
    return out


def write_sample_plan_replay(snap: dict, pdf: bytes) -> str:
    code, report, _files, pmap = sample_passages(snap, pdf)
    variables = {"project_map": pmap, "passages": P.format_passages(code + report), "retry_note": ""}
    prompt = gateway.render("plan_questions", variables)
    ihash = gateway.input_hash(prompt, QuestionPlan)
    plan = QuestionPlan.model_validate({"questions": sample_plan_questions(code, report)})
    gateway.write_replay(ihash, "plan_questions", prompt.version, "hand-written", "seed", plan.model_dump())
    return ihash


# ---------------------------------------------------------------- VIVA-DEMO-01 (Spec 3 §8.2)

# ordinal → (main transcript, main classification, covered k-ids with quotes, feedback,
#            optional follow-up: (question, transcript, classification, covered, feedback))
DEMO_ANSWERS = {
    1: ("We lock the row because assign token runs select for update on the latest token for that counter, so "
        "two orders at the same moment are serialised and wait for each other. The token is inserted in the same "
        "transaction as the order, so either both are saved or neither is. With a Redis counter the number could "
        "be incremented and then the database insert could fail, so Redis and Postgres would disagree.",
        "specific",
        {"k1": "assign token runs select for update on the latest token for that counter",
         "k2": "inserted in the same transaction as the order",
         "k3": "the number could be incremented and then the database insert could fail"},
        "Excellent — you explained the row lock, the single transaction and the Redis failure case.", None),
    2: ("So the board basically listens for updates from the server and when the connection drops it handles it "
        "and shows the state to the user, it is all handled in the frontend.",
        "vague", {"k1": "when the connection drops it handles it and shows the state to the user"},
        "You described the idea but not the actual handlers in Board.tsx.",
        ('You said the board "handles it" when the connection drops — what exactly happens to the EventSource, '
         "and how does the board catch up on tokens it missed?",
         "The EventSource reconnects by itself because the server sends retry three thousand, so the browser tries "
         "again after three seconds. When the connection opens again, the onopen handler calls refresh, which "
         "fetches the current token for every counter, so anything we missed while disconnected shows up.",
         "specific",
         {"k2": "The EventSource reconnects by itself because the server sends retry three thousand",
          "k3": "the onopen handler calls refresh, which fetches the current token for every counter"},
         "Good recovery — reconnect and refetch are exactly right; you didn't mention the cleanup on unmount.")),
    3: ("The board never sends anything back, it only receives token numbers, so we did not need a two way "
        "channel. Server-Sent Events is just plain HTTP, so it works through the college proxy, which did not "
        "handle WebSocket upgrades. And EventSource reconnects automatically if the network drops.",
        "specific",
        {"k1": "it only receives token numbers, so we did not need a two way channel",
         "k3": "Server-Sent Events is just plain HTTP, so it works through the college proxy",
         "k2": "EventSource reconnects automatically if the network drops"},
        "Strong answer; you could also name what SSE costs you (one-way, text only).", None),
    4: ("If fewer than twenty orders have been served, estimate wait returns None and the page shows estimating, "
        "because the moving average needs twenty samples before it gives a number.",
        "wrong", {},
        "You said it returns None below twenty orders, but estimate_wait averages whatever times exist and only "
        "returns None when nothing has been served.", None),
    5: ("Students are walking between classes so ordering has to be fast, we did not want them to create an "
        "account or install an app. They give a phone number and a one-time password instead. To stop abuse "
        "there is a limit of three open orders per phone number, the fourth order is refused.",
        "specific",
        {"k1": "we did not want them to create an account or install an app",
         "k2": "They give a phone number and a one-time password instead",
         "k3": "there is a limit of three open orders per phone number"},
        "Clear and complete — speed for students and a simple abuse rule.", None),
    6: ("First it checks the OTP and then it goes through some validation and checks, like the limits, and then "
        "the order gets created and we send back the token.",
        "vague", {"k1": "First it checks the OTP"},
        "You listed steps in general terms without naming what each function does.",
        ('You mentioned "checks, like the limits" — what exactly does check_order_limit count, and what happens '
         "when the limit is reached?",
         "It counts the orders for that phone number and if there are too many it returns an error so the user "
         "cannot order more, I think it is around three or so.",
         "vague",
         {"k2": "It counts the orders for that phone number and if there are too many it returns an error"},
         "Closer — say that it counts only open orders and returns HTTP 429 at three.")),
    7: ("Twenty is a short window, so the estimate reacts quickly when the counter slows down during the rush. "
        "The downside is that we ignore older history, so one or two slow orders make the estimate noisy. And at "
        "opening time there are fewer than twenty served orders, so the estimate is unreliable.",
        "specific",
        {"k1": "the estimate reacts quickly when the counter slows down during the rush",
         "k2": "we ignore older history, so one or two slow orders make the estimate noisy",
         "k3": "at opening time there are fewer than twenty served orders"},
        "Good trade-off analysis; the per-call database query is the one cost you missed.", None),
    8: ("I'm not sure, I didn't write that part.", "no_answer", {},
        "No answer — read token_events and the Board page's onopen handler before your viva.", None),
}


# Stronger first answers for the cohort's "g" profile letter (questions whose demo answer is weak).
STRONG_ANSWERS = {
    2: ("When the connection drops, onerror marks the board as disconnected and shows Reconnecting. The "
        "EventSource reconnects by itself using the retry of three thousand milliseconds the server sends. When it "
        "opens again, onopen calls refresh to refetch the current tokens we missed, and the effect cleanup closes "
        "the EventSource when the page unmounts.",
        "specific",
        {"k1": "onerror marks the board as disconnected and shows Reconnecting",
         "k2": "reconnects by itself using the retry of three thousand milliseconds",
         "k3": "onopen calls refresh to refetch the current tokens we missed",
         "k4": "the effect cleanup closes the EventSource when the page unmounts"},
        "Complete walkthrough — every handler and the cleanup."),
    4: ("With only two orders served it does not wait for twenty, it averages only the two service times it has. "
        "Then it multiplies that average by the number of tokens still waiting. With so few samples one slow order "
        "pulls the estimate a long way, so early in the day it is not very reliable.",
        "specific",
        {"k1": "it averages only the two service times it has",
         "k2": "multiplies that average by the number of tokens still waiting",
         "k3": "With so few samples one slow order pulls the estimate a long way"},
        "Exactly right, including why the early estimate is shaky."),
    6: ("First verify otp checks the one-time password. Then check order limit counts the open orders for that "
        "phone and returns 429 when there are already three. Order total prices the lines and rejects unavailable "
        "items with 422, and assign token gives the token in the same transaction before the commit.",
        "specific",
        {"k1": "verify otp checks the one-time password",
         "k2": "check order limit counts the open orders for that phone and returns 429",
         "k3": "Order total prices the lines and rejects unavailable items with 422",
         "k4": "assign token gives the token in the same transaction before the commit"},
        "A precise walkthrough of place_order."),
    8: ("If Redis restarts, the pub/sub subscription drops and the token events generator ends, so the stream "
        "closes. The browser's EventSource reconnects and subscribes again. Tokens served during that gap are "
        "missed until the board refetches them in onopen.",
        "specific",
        {"k1": "the pub/sub subscription drops and the token events generator ends",
         "k2": "The browser's EventSource reconnects and subscribes again",
         "k3": "Tokens served during that gap are missed until the board refetches them"},
        "Good failure reasoning across server and browser."),
}


def _covered(kps: list[dict], quotes: dict[str, str], transcript: str) -> list[dict]:
    out = []
    for kp in kps:
        q = quotes.get(kp["id"])
        ok = bool(q) and verify_quote(q, transcript)
        if q and not ok:
            raise AssertionError(f"Seed quote does not verify: {q!r}")
        out.append({"key_point_id": kp["id"], "text": kp["text"], "covered": ok, "quote": q if ok else None,
                    "quote_verified": ok})
    return out


async def seed_users(db) -> dict[str, User]:
    """Demo users keyed by role (the first student / instructor) and by email (the cohort)."""
    out = {}
    for u in USERS + [{"email": c[0], "name": c[1], "role": "student"} for c in COHORT]:
        user = await db.scalar(select(User).where(User.email == u["email"]))
        if not user:
            user = User(email=u["email"], name=u["name"], role=u["role"], is_demo=True,
                        password_hash=hash_password(DEMO_PASSWORD))
            db.add(user)
        out.setdefault(u["role"], user)
        out[u["email"]] = user
    await db.flush()
    return out


@dataclass
class _SeedContext:
    """Everything the seeded vivas share: one snapshot, one OCR of the report, one question plan."""
    snapshot_id: str
    pdf: bytes
    ocr: object
    sections: list[dict]
    plan: list[tuple[dict, P.Passage]]


async def _seed_context(db, snap: dict, pdf: bytes) -> _SeedContext:
    from app.pipelines.viva import _upsert_snapshot

    snapshot = await _upsert_snapshot(db, snap)
    ocr = ocr_pdf(pdf)
    code, report, _f, _m = sample_passages(snap, pdf)
    by_id = {p.id: p for p in code + report}
    return _SeedContext(snapshot.id, pdf, ocr, [{"title": t["title"], "page": t["page"]} for t in P.detect_sections(ocr.pages)],
                        [(pq, by_id[pq["source_id"]]) for pq in sample_plan_questions(code, report)])


def _seed_answer(question_id: str, kps: list[dict], transcript: str, cls: str, quotes: dict, feedback: str) -> Answer:
    return Answer(question_id=question_id, transcript=transcript, duration_ms=max(6000, len(transcript) * 60),
                  asr_provider="seed", classification=cls, covered=_covered(kps, quotes, transcript), feedback=feedback)


async def seed_completed_viva(db, ctx: _SeedContext, student: User, *, code: str, profile: str = "dddddddd",
                              started: datetime, seconds: int, github_username: str | None) -> Viva:
    """A finished, scored viva of the sample project; `profile` picks each answer (see COHORT)."""
    from app.pipelines.viva import _question_row
    from app.storage import store_document

    doc = await store_document(db, owner_id=student.id, data=ctx.pdf, mime="application/pdf",
                               filename="canteen_report.pdf", kind="report", parent_type="viva")
    viva = Viva(code=code, student_id=student.id, mode="exam", status="completed", repo_url=SAMPLE_REPO_URL,
                github_username=github_username, snapshot_id=ctx.snapshot_id, report_document_id=doc.id,
                started_at=started, ended_at=started + timedelta(seconds=seconds), clock_seconds_used=seconds,
                created_at=started - timedelta(minutes=3), report_sections=ctx.sections)
    db.add(viva)
    await db.flush()
    doc.parent_id = viva.id
    doc.ocr_text, doc.ocr_engine, doc.page_count, doc.status = ctx.ocr.text, ctx.ocr.engine, len(ctx.ocr.pages), "ready"

    for i, (pq, passage) in enumerate(ctx.plan, 1):
        q = _question_row(viva.id, i, pq, passage)
        db.add(q)
        await db.flush()
        transcript, cls, quotes, feedback, fu = DEMO_ANSWERS[i]
        pick = profile[i - 1]
        if pick == "s":
            q.status = "skipped"
            db.add(Answer(question_id=q.id, classification="skipped", score=0, feedback="Skipped"))
            continue
        q.status = "answered"
        if pick == "g" and i in STRONG_ANSWERS:                # the better answer, first time round
            transcript, cls, quotes, feedback = STRONG_ANSWERS[i]
            fu = None
        db.add(_seed_answer(q.id, q.key_points, transcript, cls, quotes, feedback))
        if fu:
            fq_text, f_t, f_cls, f_quotes, f_fb = fu
            fq = Question(viva_id=viva.id, ordinal=i, parent_id=q.id, category=q.category, text=fq_text,
                          source_kind=q.source_kind, source_path=q.source_path, source_start=q.source_start,
                          source_end=q.source_end, source_page=q.source_page, source_quote=q.source_quote,
                          key_points=q.key_points, hint=q.hint, status="answered")
            db.add(fq)
            await db.flush()
            db.add(_seed_answer(fq.id, q.key_points, f_t, f_cls, f_quotes, f_fb))
    await db.flush()

    from app.domain.viva.scoring import score_all
    qs, answers = await questions_and_answers(db, viva.id)
    out = score_all(build_views(qs, answers), await repo_info(db, viva))
    by_id = {q.id: q for q in qs}
    for q in qs:          # follow-up answers carry the combined score of their parent
        if q.id in answers and answers[q.id].classification != "skipped":
            answers[q.id].score = out["question_scores"].get(by_id[q.parent_id or q.id].ordinal)
    viva.criterion_scores, viva.total_score, viva.band = out["criterion_scores"], out["total_score"], out["band"]
    viva.revision_items = out["revision_items"]
    return viva


async def _drop_unused_files(db, demo_ids: list[str]) -> None:
    """Uploads nothing points at any more (the vivas above are gone): demo users' files and any viva audio, then
    the stored bytes no document uses — otherwise a public demo slowly fills the database (D78)."""
    used = or_(exists().where(Viva.report_document_id == Document.id),
               exists().where(Question.audio_document_id == Document.id),
               exists().where(Answer.audio_document_id == Document.id))
    await db.execute(delete(Document).where(~used, or_(Document.owner_id.in_(demo_ids), Document.kind != "report")))
    await db.execute(delete(FileBlob).where(~exists().where(Document.sha256 == FileBlob.sha256)))


async def reset_demo() -> None:
    """Remove every viva owned by demo users plus all quick vivas, then re-create VIVA-DEMO-01."""
    snap = build_sample_cache()
    pdf = build_report_pdf()
    async with SessionLocal() as db:
        users = await seed_users(db)
        demo_ids = [u.id for u in (await db.scalars(select(User).where(User.is_demo.is_(True)))).all()]
        vivas = (await db.scalars(select(Viva).where((Viva.student_id.in_(demo_ids)) | (Viva.is_quick.is_(True))))).all()
        viva_ids = [v.id for v in vivas]
        if viva_ids:
            q_ids = (await db.scalars(select(Question.id).where(Question.viva_id.in_(viva_ids)))).all()
            if q_ids:
                await db.execute(delete(Answer).where(Answer.question_id.in_(q_ids)))
                await db.execute(Question.__table__.update().where(Question.id.in_(q_ids)).values(parent_id=None))
                await db.execute(delete(Question).where(Question.id.in_(q_ids)))
            await db.execute(delete(Viva).where(Viva.id.in_(viva_ids)))
        await _drop_unused_files(db, demo_ids)
        ctx = await _seed_context(db, snap, pdf)
        started = datetime(2026, 11, 26, 10, 0, tzinfo=UTC)
        await seed_completed_viva(db, ctx, users["student"], code=DEMO_CODE, started=started, seconds=402,
                                  github_username="arjun-mehta-demo")
        for n, (email, _name, code, profile, gh, seconds) in enumerate(COHORT, 1):
            await seed_completed_viva(db, ctx, users[email], code=code, profile=profile, seconds=seconds,
                                      started=started + timedelta(hours=n), github_username=gh)
        await db.commit()
    write_sample_plan_replay(snap, pdf)


ACTIVE = ("preparing", "ready", "in_progress", "scoring")


async def demo_is_idle(within_minutes: int = 30) -> bool:
    """No viva was started or touched recently, so a reset won't pull one out from under a visitor."""
    since = datetime.now(UTC) - timedelta(minutes=within_minutes)
    async with SessionLocal() as db:
        return not await db.scalar(select(exists().where(Viva.status.in_(ACTIVE), Viva.updated_at > since)))


async def demo_reset_loop() -> None:
    """Hosted demo: a fresh demo every DEMO_RESET_HOURS even if the host never restarts (D78)."""
    import asyncio
    while True:
        await asyncio.sleep(settings.demo_reset_hours * 3600)
        while not await demo_is_idle():
            await asyncio.sleep(600)
        try:
            await reset_demo()
            log.info("demo_reset", reason="scheduled")
        except Exception as exc:  # noqa: BLE001 — try again next period
            log.warning("demo_reset_failed", error=str(exc))


async def seed_all() -> dict:
    snap = build_sample_cache()
    pdf = build_report_pdf()
    ihash = write_sample_plan_replay(snap, pdf)
    async with SessionLocal() as db:
        await seed_users(db)
        await db.commit()
    await reset_demo()
    return {"files": len(snap["files"]), "commit_sha": snap["commit_sha"], "plan_replay": ihash,
            "report_pages": len(ocr_pdf(pdf).pages)}


def dump(obj) -> str:
    return json.dumps(obj, indent=1, default=str)
