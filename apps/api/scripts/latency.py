"""python -m scripts.latency — time the main viva steps in-process (mock AI, throwaway SQLite).
Measures VivaVoce's own overhead; real LLM/ASR/TTS latency comes on top (see `make record` logs)."""
import asyncio
import os
import statistics
import sys
import tempfile
import time

_tmp = tempfile.mkdtemp(prefix="vivavoce-latency-")
os.environ.update({"DATABASE_URL": f"sqlite+aiosqlite:///{_tmp}/l.db", "UPLOAD_DIR": f"{_tmp}/up",
                   "JOBS_MODE": "inline", "AI_PROVIDER": "mock", "SPEECH_PROVIDER": "mock", "ENV": "test",
                   "GEMINI_API_KEY": "", "GROQ_API_KEY": "", "SARVAM_API_KEY": ""})


async def main(runs: int = 5) -> None:
    import logging

    from httpx import ASGITransport, AsyncClient

    from app.db import create_all
    from app.main import app
    from app.seed_data import DEMO_ANSWERS, seed_all
    logging.getLogger("httpx").setLevel(logging.WARNING)
    await create_all()
    await seed_all()
    times: dict[str, list[float]] = {}

    async def timed(name, coro):
        t0 = time.perf_counter()
        r = await coro
        times.setdefault(name, []).append((time.perf_counter() - t0) * 1000)
        return r

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://l") as c:
        await c.post("/api/v1/auth/demo", json={"role": "student"})
        for _ in range(runs):
            s = (await c.post("/api/v1/vivas/sample-report")).json()
            r = await timed("prepare viva (fetch → plan → voice)", c.post("/api/v1/vivas", json={
                "repo_url": s["repo_url"], "mode": "exam", "report_document_id": s["report_document_id"]}))
            vid = r.json()["viva_id"]
            q = (await timed("start viva", c.post(f"/api/v1/vivas/{vid}/start"))).json()["question"]
            await timed("assess typed answer", c.post(f"/api/v1/vivas/{vid}/questions/{q['id']}/answer",
                                                      json={"text": DEMO_ANSWERS[1][0]}))
            await timed("end + score viva", c.post(f"/api/v1/vivas/{vid}/end"))
            await timed("load report", c.get(f"/api/v1/vivas/{vid}/report"))
    print(f"{'step':40} {'median ms':>10} {'max ms':>8}   (n={runs}, mock providers)")
    for name, xs in times.items():
        print(f"{name:40} {statistics.median(xs):10.0f} {max(xs):8.0f}")


if __name__ == "__main__":
    asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 5))
