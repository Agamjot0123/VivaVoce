# VivaVoce

**A viva examiner that has actually read your code.** Share a public GitHub repo and your project
report. VivaVoce asks 8 spoken questions about what you built, each pinned to a file and line range,
follows up when an answer is vague, and gives a practice score where every mark is backed by a quote
from your answer and every missed point links to the lines to revise.

Works fully offline with no API keys (deterministic mocks + recorded replays); add keys for real
questions, speech-to-text and the examiner's voice.

## Quick start (local, no Docker)

Needs Python 3.13 via [uv](https://docs.astral.sh/uv/) and Node 24.

```bash
make setup      # uv sync + npm ci + Playwright chromium
make dev        # seeds demo data, API on :8000 + web on :3000 (Ctrl-C stops both)
```

Open http://localhost:3000 and use a one-click demo login on the sign-in page.

| Demo user | Email | Password |
|---|---|---|
| Student | `arjun@demo.vivavoce.app` | `demo1234` |
| Instructor | `lakshmi.iyer@demo.vivavoce.app` | `demo1234` |
| Classmates | `priya.nair@`, `rohan.das@`, `sneha.kulkarni@`, `kabir.singh@`, `meera.pillai@demo.vivavoce.app` | `demo1234` |

Things to try:
- **My vivas → VIVA-DEMO-01**: the seeded report (10/16) with evidence and revision links.
- **New viva → Use the sample project**: prepares a real viva of the bundled `campus-canteen-queue`
  project, then runs the 7-minute spoken viva (Chrome or Edge for live speech recognition; you can
  always type instead).
- **Instructor → Cohort**: six seeded students — score heatmap by criterion, common gaps across the
  class, commit-share context, and CSV export for a gradebook.
- **New viva → "I'll answer in Hinglish"**: code-mixed answers (best with `SARVAM_API_KEY`).
- **Demo keys** in the room: `Space` record/stop, `N` Examiner's notes; presenter bar keys `1`–`8`.

Without `make`:
```bash
cd apps/api && uv sync && .venv/bin/python -m scripts.seed && .venv/bin/uvicorn app.main:app --port 8000
cd apps/web && npm ci && npm run dev      # or: npm run build && npm run start
```

## Full stack in Docker

```bash
cp .env.example .env    # optional — add API keys
make docker-up          # = docker compose up --build -d
make smoke              # end-to-end check through the web proxy
```

Runs Postgres 17, Redis 7, the API (migrates and seeds on start), an arq worker for background jobs,
and the web app on http://localhost:3000. `make docker-down` stops it (`docker compose down -v` also
wipes data).

## Configuration

All settings are optional and documented in [`.env.example`](.env.example). The main ones:

| Variable | Effect |
|---|---|
| `GEMINI_API_KEY` / `GROQ_API_KEY` + `AI_PROVIDER` | Real question planning and answer assessment (Gemini → Groq → Ollama → mock fallback) |
| `GROQ_API_KEY`, `SARVAM_API_KEY` + `SPEECH_PROVIDER` | Server speech-to-text (Whisper / Sarvam) and the examiner's voice (Sarvam bulbul) |
| `GITHUB_TOKEN` | Raises GitHub's 60 requests/hour anonymous limit for repo ingestion |
| `DEMO_MODE` | Demo logins, Examiner's notes, presenter bar, `/demo/reset` |
| `DATABASE_URL`, `REDIS_URL`, `JOBS_MODE` | Postgres + arq worker (set by docker compose); empty = SQLite + in-process jobs |

`make record` runs the sample viva once against the real providers and saves their outputs as replay
files, so later demos are instant and work offline.

## Development

```bash
make test       # pytest + ruff + ESLint + tsc
make e2e        # production build + Playwright (desktop + mobile, axe accessibility checks)
make openapi    # regenerate web API types after changing backend schemas
make migrate    # alembic upgrade head (Postgres)
make help       # everything else
```

CI (`.github/workflows/ci.yml`) runs the API tests on SQLite and on Postgres (including migrations
up/down and seeding twice), the web lint/type check/build, Playwright, and a full Docker stack
smoke test.

## Layout

```
apps/api      FastAPI · SQLAlchemy async · Alembic · jobs + SSE · AI gateway (replay, budget, fallbacks)
  app/domain/viva   repo ingestion, symbols, passages, question plan, answer checks, scoring, clock
  app/pipelines     prepare_viva · assess_answer · score_viva (run in-process or on the arq worker)
apps/web      Next.js 16 · React 19 · Tailwind 4 · React Query · motion
seed/         sample project, GitHub cache, report PDF source, replays, VIVA-DEMO-01
docs/         planning (specs digest, build levels, checklist), frontend techniques
DECISIONS.md  every deviation from the specs, with the reason
LOG.md        what was built, session by session
```

## Limitations

- Reads public repositories and the report you upload — nothing else.
- Scores only what you said; a point counts only with a quote from your answer.
- A practice score, not an official grade: your examiner decides your grade.
- PDF export needs WeasyPrint's system libraries (included in the Docker image); otherwise the
  report offers a print view.
