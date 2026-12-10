"""Spec 3 §9.2 — the full API flow against the cached sample project (mock AI, replayed plan)."""
import json
import re

from sqlalchemy import select, update

from app.db import SessionLocal
from app.deps import hash_password
from app.models.core import User
from app.models.product import Question, Viva
from app.seed_data import DEMO_ANSWERS, SAMPLE_REPO_URL
from tests.conftest import login

URL_RX = re.compile(r"^https://github\.com/.+/blob/[0-9a-f]{40}/.+#L\d+-L\d+$")


async def final_event(client, job_id: str) -> dict:
    job = (await client.get(f"/api/v1/jobs/{job_id}")).json()
    assert job["status"] == "succeeded", job
    return job["events"][-1]


async def create_sample_viva(client, mode="exam") -> str:
    sample = (await client.post("/api/v1/vivas/sample-report")).json()
    assert sample["page_count"] == 6
    r = await client.post("/api/v1/vivas", json={"repo_url": sample["repo_url"], "mode": mode,
                                                 "report_document_id": sample["report_document_id"]})
    assert r.status_code == 202, r.text
    body = r.json()
    job = (await client.get(f"/api/v1/jobs/{body['job_id']}")).json()
    assert job["status"] == "succeeded", job
    labels = [e["label"] for e in job["events"] if e["status"] == "done"]
    assert labels == ["Fetching repository", "Reading 23 files", "Reading your report (6 pages)",
                      "Mapping your project", "Planning 8 questions", "Recording the examiner's voice"]
    return body["viva_id"]


async def answer_text(client, viva_id: str, qid: str, text: str) -> dict:
    r = await client.post(f"/api/v1/vivas/{viva_id}/questions/{qid}/answer", json={"text": text})
    assert r.status_code == 202, r.text
    return (await final_event(client, r.json()["job_id"]))["detail"]


async def test_full_flow(client):
    await login(client, "student")
    viva_id = await create_sample_viva(client)

    detail = (await client.get(f"/api/v1/vivas/{viva_id}")).json()
    assert detail["status"] == "ready" and detail["question_count"] == 8
    assert detail["questions"] is None                           # exam mode hides topics
    assert detail["snapshot"]["files_read"] == 23

    async with SessionLocal() as db:
        qs = (await db.scalars(select(Question).where(Question.viva_id == viva_id).order_by(Question.ordinal))).all()
    assert [q.category for q in qs] == ["design", "walkthrough", "tradeoff", "failure"] * 2
    assert sum(q.source_kind == "code" for q in qs) >= 5
    assert len({(q.source_path, q.source_start) for q in qs if q.source_kind == "code"}) == \
        sum(q.source_kind == "code" for q in qs)

    start = (await client.post(f"/api/v1/vivas/{viva_id}/start")).json()
    q1 = start["question"]
    assert start["clock_seconds_left"] == 420 and q1["ordinal"] == 1
    assert q1["source"]["label"].startswith("backend/app/queue/service.py")
    assert q1["hint"] is None and q1["key_points"] is None        # exam: no hints, no key points

    # answering a question that isn't current → 409
    r = await client.post(f"/api/v1/vivas/{viva_id}/questions/{qs[3].id}/answer", json={"text": "x " * 10})
    assert r.status_code == 409

    d1 = await answer_text(client, viva_id, q1["id"], DEMO_ANSWERS[1][0])
    assert d1["assessment"]["classification"] == "specific"
    assert d1["next"]["ordinal"] == 2 and not d1["next"]["is_follow_up"]
    for c in d1["assessment"]["covered"]:
        if c["covered"]:
            assert c["quote"].lower() in DEMO_ANSWERS[1][0].lower() or len(c["quote"].split()) >= 4

    q2 = d1["next"]
    d2 = await answer_text(client, viva_id, q2["id"], DEMO_ANSWERS[2][0])
    assert d2["assessment"]["classification"] == "vague" and d2["assessment"]["will_follow_up"]
    fu = d2["next"]
    assert fu["is_follow_up"] and fu["ordinal"] == 2

    # skip the rest
    current = fu
    while current:
        r = (await client.post(f"/api/v1/vivas/{viva_id}/questions/{current['id']}/skip")).json()
        current = r["next"]

    r = await client.post(f"/api/v1/vivas/{viva_id}/end")
    assert r.status_code == 202
    await final_event(client, r.json()["job_id"])

    rep = (await client.get(f"/api/v1/vivas/{viva_id}/report")).json()
    assert len(rep["revision_items"]) == 3
    assert all(URL_RX.match(i["url"]) for i in rep["revision_items"] if i["url"])
    assert rep["total_score"] >= 0 and rep["band"]
    assert rep["questions"][1]["follow_up"] is not None

    # instructor can read; another student gets 404
    await login(client, "instructor")
    assert (await client.get(f"/api/v1/vivas/{viva_id}/report")).status_code == 200
    async with SessionLocal() as db:
        other = await db.scalar(select(User).where(User.email == "neha@test.local"))
        if not other:
            db.add(User(email="neha@test.local", name="Neha Rao", role="student",
                        password_hash=hash_password("pw123456")))
            await db.commit()
    await client.post("/api/v1/auth/login", json={"email": "neha@test.local", "password": "pw123456"})
    assert (await client.get(f"/api/v1/vivas/{viva_id}/report")).status_code == 404


async def test_demo_viva_report(client):
    await login(client, "student")
    rep = (await client.get("/api/v1/vivas/VIVA-DEMO-01/report")).json()
    assert rep["total_score"] == 10 and rep["band"] == "Solid, polish a few areas"
    q4 = rep["questions"][3]
    assert q4["classification"] == "wrong" and q4["missed"] and q4["score"] == 0
    assert [i["title"] for i in rep["revision_items"]][0].startswith("It averages only")
    assert rep["questions"][1]["follow_up"]["classification"] == "specific"


async def test_practice_mode_shows_topics_and_hints(client):
    await login(client, "student")
    viva_id = await create_sample_viva(client, mode="practice")
    detail = (await client.get(f"/api/v1/vivas/{viva_id}")).json()
    assert len(detail["questions"]) == 8 and detail["questions"][0]["hint"]
    q1 = (await client.post(f"/api/v1/vivas/{viva_id}/start")).json()["question"]
    assert "def assign_token" in q1["hint_code"] and q1["hint_language"] == "python"


async def test_audio_answer_with_mock_asr_is_no_answer(client):
    await login(client, "student")
    viva_id = await create_sample_viva(client)
    q1 = (await client.post(f"/api/v1/vivas/{viva_id}/start")).json()["question"]
    r = await client.post(f"/api/v1/vivas/{viva_id}/questions/{q1['id']}/answer",
                          files={"audio": ("a.webm", b"\x1aE\xdf\xa3" + b"0" * 2000, "audio/webm")},
                          data={"duration_ms": "12000"})
    assert r.status_code == 202
    d = (await final_event(client, r.json()["job_id"]))["detail"]
    assert d["assessment"]["classification"] == "no_answer" and d["assessment"]["score"] == 0


async def test_audio_answer_uses_browser_transcript_when_asr_is_empty(client):
    """D45: with no ASR provider the Web Speech transcript sent by the browser is assessed instead."""
    await login(client, "student")
    viva_id = await create_sample_viva(client)
    q1 = (await client.post(f"/api/v1/vivas/{viva_id}/start")).json()["question"]
    said = ("assign_token locks the latest token row with select for update so concurrent orders are serialised, "
            "and the token and the order are inserted in one transaction so both exist or neither does")
    r = await client.post(f"/api/v1/vivas/{viva_id}/questions/{q1['id']}/answer",
                          files={"audio": ("a.webm", b"\x1aE\xdf\xa3" + b"0" * 2000, "audio/webm")},
                          data={"duration_ms": "15000", "browser_transcript": said})
    assert r.status_code == 202
    d = (await final_event(client, r.json()["job_id"]))["detail"]
    assert d["assessment"]["transcript"] == said
    assert d["assessment"]["classification"] == "specific"
    assert any(c["covered"] for c in d["assessment"]["covered"])


async def test_examiner_notes_in_demo_mode(client):
    await login(client, "student")
    viva_id = await create_sample_viva(client)
    q1 = (await client.post(f"/api/v1/vivas/{viva_id}/start?notes=1")).json()["question"]
    assert len(q1["key_points"]) == 3


async def test_quick_viva(client):
    await login(client, "student")
    r = await client.post("/api/v1/vivas/quick", json={"repo_url": SAMPLE_REPO_URL})
    assert r.status_code == 202
    viva_id = r.json()["viva_id"]
    q = (await client.post(f"/api/v1/vivas/{viva_id}/start")).json()["question"]
    assert q["category"] == "walkthrough"
    d = await answer_text(client, viva_id, q["id"], DEMO_ANSWERS[1][0])
    assert d["next"] is None and d["assessment"]["classification"] in ("specific", "vague", "wrong", "no_answer")


async def test_sse_replays_history(client):
    await login(client, "student")
    viva_id = await create_sample_viva(client)
    job_id = (await client.get(f"/api/v1/vivas/{viva_id}")).json()["last_job_id"]
    events, end = [], None
    async with client.stream("GET", f"/api/v1/jobs/{job_id}/events") as resp:
        kind = None
        async for line in resp.aiter_lines():
            if line.startswith("event:"):
                kind = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data = json.loads(line.split(":", 1)[1])
                if kind == "end":
                    end = data
                    break
                events.append(data)
    assert [e["seq"] for e in events] == sorted(e["seq"] for e in events) and end == {"status": "succeeded"}


async def test_demo_reset(client):
    await login(client, "student")
    assert (await client.post("/api/v1/demo/reset")).status_code == 204
    vivas = (await client.get("/api/v1/vivas")).json()
    assert [v["code"] for v in vivas] == ["VIVA-DEMO-01"]


async def test_second_answer_while_assessing_is_rejected(client):
    """Review fix: a double submit must not advance the viva twice."""
    await login(client, "student")
    viva_id = await create_sample_viva(client)
    q1 = (await client.post(f"/api/v1/vivas/{viva_id}/start")).json()["question"]
    async with SessionLocal() as db:                     # simulate an assessment still running
        await db.execute(update(Viva).where(Viva.id == viva_id).values(assessing=True))
        await db.commit()
    r = await client.post(f"/api/v1/vivas/{viva_id}/questions/{q1['id']}/answer", json={"text": DEMO_ANSWERS[1][0]})
    assert r.status_code == 409 and "Still checking" in r.text
    assert (await client.post(f"/api/v1/vivas/{viva_id}/questions/{q1['id']}/skip")).status_code == 409


async def test_jobs_are_private_to_their_owner(client):
    await login(client, "student")
    viva_id = await create_sample_viva(client)
    job_id = (await client.get(f"/api/v1/vivas/{viva_id}")).json()["last_job_id"]
    async with SessionLocal() as db:
        if not await db.scalar(select(User).where(User.email == "ravi@test.local")):
            db.add(User(email="ravi@test.local", name="Ravi K", role="student", password_hash=hash_password("pw123456")))
            await db.commit()
    await client.post("/api/v1/auth/login", json={"email": "ravi@test.local", "password": "pw123456"})
    assert (await client.get(f"/api/v1/jobs/{job_id}")).status_code == 404
    assert (await client.get(f"/api/v1/jobs/{job_id}/events")).status_code == 404
    await login(client, "instructor")
    assert (await client.get(f"/api/v1/jobs/{job_id}")).status_code == 200


async def test_infinite_duration_is_ignored(client):
    await login(client, "student")
    viva_id = await create_sample_viva(client)
    q1 = (await client.post(f"/api/v1/vivas/{viva_id}/start")).json()["question"]
    r = await client.post(f"/api/v1/vivas/{viva_id}/questions/{q1['id']}/answer",
                          files={"audio": ("a.webm", b"\x1aE\xdf\xa3" + b"0" * 2000, "audio/webm")},
                          data={"duration_ms": "inf"})
    assert r.status_code == 202


async def test_unexpected_prepare_error_marks_viva_failed(client, monkeypatch):
    """Review fix: a non-AppError crash must not leave the viva 'preparing' forever."""
    import app.pipelines.viva as pipeline

    async def boom(*_a, **_k):
        raise RuntimeError("network blew up")
    monkeypatch.setattr(pipeline.R, "fetch_snapshot", boom)
    await login(client, "student")
    sample = (await client.post("/api/v1/vivas/sample-report")).json()
    r = await client.post("/api/v1/vivas", json={"repo_url": sample["repo_url"], "mode": "exam",
                                                 "report_document_id": sample["report_document_id"]})
    body = r.json()
    assert (await client.get(f"/api/v1/jobs/{body['job_id']}")).json()["status"] == "failed"
    assert (await client.get(f"/api/v1/vivas/{body['viva_id']}")).json()["status"] == "failed"


async def test_malformed_typed_answer_is_422_not_500(client):
    await login(client, "student")
    viva_id = await create_sample_viva(client)
    q1 = (await client.post(f"/api/v1/vivas/{viva_id}/start")).json()["question"]
    url = f"/api/v1/vivas/{viva_id}/questions/{q1['id']}/answer"
    assert (await client.post(url, json={"text": ["not", "a", "string"]})).status_code == 422
    assert (await client.post(url, content=b"{not json", headers={"content-type": "application/json"})).status_code == 422
    assert (await client.post(url, json={"text": "Still answerable after bad requests"})).status_code == 202


async def test_record_mode_reuses_the_seeded_sample_plan(client, monkeypatch):
    """make record: demo mode off and a real provider set, but plan_questions comes from the seeded replay, so the
    questions are exactly the ones DEMO_ANSWERS answer."""
    from app.config import settings
    from app.seed_data import DEMO_PASSWORD, SAMPLE_PLAN, USERS

    monkeypatch.setattr(settings, "demo_mode", False)
    monkeypatch.setattr(settings, "ai_provider", "gemini")
    monkeypatch.setattr(settings, "gemini_api_key", "")          # provider unavailable: only the replay can answer
    monkeypatch.setattr(settings, "ai_replay_tasks", ["plan_questions"])
    r = await client.post("/api/v1/auth/login", json={"email": USERS[0]["email"], "password": DEMO_PASSWORD})
    assert r.status_code == 200
    viva_id = await create_sample_viva(client)
    q1 = (await client.post(f"/api/v1/vivas/{viva_id}/start")).json()["question"]
    assert q1["text"] == SAMPLE_PLAN[0][2]
