# 08 · Project Creation Plan — Levels (no timelines)

Each level is a working, testable step. A level is done when its **exit check** passes. Decisions
referenced as `Dxx` are in `/DECISIONS.md`. Progress is recorded in `/LOG.md`.

```
L0 Foundation ─▶ L1 Data ─▶ L2 Ingestion ─▶ L3 Planning ─▶ L4 Voice loop ─▶ L5 Scoring & report
      ─▶ L6 Demo features ─▶ L7 Seed & demo content ─▶ L8 Frontend polish, a11y, E2E ─▶ L9 Deploy & docs ─▶ L10 Stretch
```

The backend (L0–L5) is built first with tests; the frontend follows against the real API.

---

## L0 — Foundation (only what VivaVoce needs from Spec 0)
**Backend** `apps/api`: uv project (Python 3.13); `config.py` (Settings + `github_token`); `db.py` (async engine, SQLite locally / Postgres in Docker, D01); `errors.py` (problem+json); `logging.py` (structlog + request id); `auth` (JWT cookie, argon2, `/auth/login|demo|logout|me`); `deps.py` (`current_user`, `require_role`); documents upload/download; jobs + `emit` + SSE replay-then-live (in-process runner/broker locally, D03/D04); `/healthz`.
**AI layer**: `ai/gateway.py` `complete()` with prompt files, Jinja2 StrictUndefined, input hash, replay, budget, provider chain (Gemini → Groq → Ollama → task mock, D11), one repair call, `ai_calls` logging; `ai/speech.py` `transcribe()` / `synthesize()` (D12–D14); `ai/ocr.py` PDF text layer (D07).
**Frontend** `apps/web`: Next.js 16 app, Tailwind 4, indigo tokens, app shell, login with 2 demo buttons, API client, `useJobEvents`, `<AgentTrace>`, `<DocDrop>`, `<VoiceButton>` (toggle, D16), states.
**Exit check:** `pytest` green for health/auth/errors/gateway/jobs; web builds; demo login works in the browser.

## L1 — Data layer
Models + Alembic migration `0002_vivas` (Spec 3 §3 + D17 columns + D33 indexes); Pydantic schemas with examples; seed users Arjun (student) and Prof. Iyer (instructor).
**Exit check:** `alembic upgrade head` on empty SQLite; seed runs; both demo logins work.

## L2 — Repository & report ingestion
`domain/viva/repo.py` (parse, GitHub REST, filter, priority, cap D25, raw fetch, cache to `seed/cache/github`), `symbols.py` (4 languages, end rule, D26), `GET /repos/preview`, `POST /vivas` (+ report claim D24, viva code D27), `prepare_viva` steps `fetch_repo`, `read_files`, `read_report`.
**Tests:** `test_repo_filter.py`, `test_symbols.py`.
**Exit check:** sample snapshot from cache produces 23 files with symbols and 6 report sections, offline.

## L3 — Passages, question plan, voice
`passages.py` (code + report candidates, caps, injection strip, passage format, project map), `plan.py` (validation, retry, fallback templates, D-W-T-F order), prompts `plan_questions.v1.md` / `quick_question.v1.md`, `voice` step + `GET /questions/{qid}/audio`, `GET /vivas`, `GET /vivas/{id}` (UUID or code, D23).
**Tests:** `test_plan_validation.py`, `test_injection.py`.
**Exit check:** sample viva reaches `ready` with 8 valid questions (2/category, ≥ 5 code, no duplicate symbol).

## L4 — Viva voice loop
`clock.py` + `/start`, `/tick`; `/answer` (audio or text), `/skip`, `/end`; `verify.py` (no_answer, quote verification, guards); `assess_answer.v1.md`; `assess_answer` job (transcribe → assess → next, follow-up policy, clock-out, idempotent D31).
**Tests:** `test_verify.py`, `test_followup_policy.py`, `test_clock.py`.
**Exit check:** API test: start → good answer → `specific`, next Q2 → vague answer → follow-up.

## L5 — Scoring & report
`scoring.py` (D19–D22, D30), `score_viva` job, `GET /report`, `GET /report.pdf` (D09), `POST /demo/reset`.
**Tests:** `test_scoring.py` (VIVA-DEMO-01 → 10/16), `tests/api/test_vivas.py` (full §9.2 flow incl. 404 for another student).
**Exit check:** all backend tests green.

## L6 — Frontend screens
Landing, `/vivas`, `/vivas/new`, `/vivas/[id]` (prep + mic check), `/vivas/[id]/room` (orb, word sync, countdown, recording, fillers, follow-ups, typed mode, practice hint Sheet with shiki, Examiner's notes in demo mode, quick-viva mode), `/vivas/[id]/report` (criteria, accordion, highlights, revision links, retake, PDF/print), PresenterBar beats.
**Exit check:** a full viva can be completed in the browser in typed mode and voice mode against the local API.

## L7 — Seed & demo content
`seed/sample-repo/campus-canteen-queue` (23 filterable files, D34) → cached snapshot; report PDF generated (D36); prepared sample session; VIVA-DEMO-01 with scripted transcripts (D35); quick-viva fallback repos cached when network allows.
**Exit check:** "Use the sample project" and `/vivas/VIVA-DEMO-01/report` work offline with no API keys.

## L8 — Hardening, accessibility, E2E
Playwright demo path (typed + fake-audio variants), axe a11y spec, keyboard-only pass, 375 px mobile, latency measurement, `make record` with real keys (when available).
**Exit check:** acceptance criteria in `07-seed-tests-quality.md` §7.

## L9 — Docker, deploy, docs
Dockerfiles + `docker-compose.yml` (Postgres, Redis, api, worker, web), Makefile, CI workflow, README (Spec 0 §8.4 template), architecture image.
**Exit check:** `make up && make seed` on a Docker machine; CI green.

## L10 — Stretch
S1 cohort dashboard · S2 ownership signal · S3 Hinglish · S4 live code pointer · S5 `cohort.csv`.
Never: private repos, new question categories, scoring-formula changes.
