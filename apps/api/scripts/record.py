"""python -m scripts.record — run the sample-project viva once against the REAL AI providers and save
their outputs as replay files in seed/replay/ (Spec 0 record mode), so later demos replay instantly
and offline.

Needs at least GEMINI_API_KEY or GROQ_API_KEY (and SARVAM_API_KEY to record the examiner's voice).
Runs in-process against a throwaway SQLite database, so your dev database is untouched.
Replays with the same input hash are overwritten — review `git diff seed/replay` before committing.
"""
import asyncio
import os
import sys
import tempfile

_tmp = tempfile.mkdtemp(prefix="vivavoce-record-")
os.environ.update({
    "DATABASE_URL": f"sqlite+aiosqlite:///{_tmp}/record.db",
    "UPLOAD_DIR": f"{_tmp}/uploads",
    "JOBS_MODE": "inline",
    "AI_RECORD": "true",
    "DEMO_MODE": "false",          # replay files are only read in demo/mock mode, so real providers are called
    "ENV": "test",
})


async def main() -> int:
    from app.config import settings

    if not (settings.gemini_api_key or settings.groq_api_key):
        print("No GEMINI_API_KEY or GROQ_API_KEY set (root .env) — nothing to record.", file=sys.stderr)
        return 2
    if settings.ai_provider == "mock":
        settings.ai_provider = "gemini" if settings.gemini_api_key else "groq"
    # The sample plan is already a seeded replay (the exact questions DEMO_ANSWERS answer), so reuse it:
    # a re-planned viva would get different questions and the scripted answers would all miss.
    settings.ai_replay_tasks = ["plan_questions"]
    if settings.sarvam_api_key and settings.speech_provider == "mock":
        settings.speech_provider = "sarvam"

    from httpx import ASGITransport, AsyncClient

    from app.db import create_all
    from app.main import app
    from app.seed_data import DEMO_ANSWERS, DEMO_PASSWORD, USERS, seed_all

    await create_all()
    await seed_all()
    before = {p.name for p in settings.replay_dir.rglob("*") if p.is_file()}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://record") as c:
        # demo login is off with DEMO_MODE=false, so sign in as the seeded student with a password
        r = await c.post("/api/v1/auth/login", json={"email": USERS[0]["email"], "password": DEMO_PASSWORD})
        r.raise_for_status()
        sample = (await c.post("/api/v1/vivas/sample-report")).json()
        r = await c.post("/api/v1/vivas", json={"repo_url": sample["repo_url"], "mode": "exam",
                                                "report_document_id": sample["report_document_id"]})
        r.raise_for_status()
        viva_id = r.json()["viva_id"]
        print(f"planned viva {viva_id} with {settings.ai_provider}")
        q = (await c.post(f"/api/v1/vivas/{viva_id}/start")).json()["question"]
        while q:
            # DEMO_ANSWERS[n] = (transcript, cls, quotes, feedback, follow_up); follow_up[1] is its transcript
            demo = DEMO_ANSWERS.get(q["ordinal"])
            answer = (demo[4][1] if q["is_follow_up"] and demo[4] else demo[0]) if demo else "I am not sure."
            job = (await c.post(f"/api/v1/vivas/{viva_id}/questions/{q['id']}/answer", json={"text": answer})).json()
            detail = (await c.get(f"/api/v1/jobs/{job['job_id']}")).json()["events"][-1]["detail"]
            print(f"  Q{q['ordinal']}{' follow-up' if q['is_follow_up'] else ''}: {detail['assessment']['classification']}")
            q = detail["next"]
        await c.post(f"/api/v1/vivas/{viva_id}/end")

    after = [p for p in settings.replay_dir.rglob("*") if p.is_file() and p.name not in before]
    print(f"recorded {len(after)} new replay file(s) under {settings.replay_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
