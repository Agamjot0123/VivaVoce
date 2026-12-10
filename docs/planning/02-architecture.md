# 02 · Architecture

## 1. System diagram

```
                          ┌──────────────────────────────────────────┐
  Browser (student /      │  apps/web  — Next.js 16 (App Router)     │
  instructor / judge)     │  React 19, Tailwind 4, shadcn/ui, motion │
  ───────────────────────▶│  React Query, openapi-fetch, shiki       │  :3000 (Vercel in prod)
   mic (MediaRecorder)    │  Web Audio AnalyserNode, Web Speech API  │
   speakers (MP3)         └───────────────┬──────────────────────────┘
                                          │ REST /api/v1 (cookie JWT)  +  SSE /api/v1/jobs/{id}/events
                                          ▼
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ apps/api — FastAPI (Python 3.13, uv)                                    :8000 (Render) │
│  routers/  auth · documents · jobs · audit · health · product (vivas, repos, demo)    │
│  domain/viva/  repo · symbols · passages · plan · verify · scoring · clock            │
│  ai/  gateway (complete/embed/vision_ocr) · speech (transcribe/synthesize) · ocr      │
│  pipelines/  prepare_viva · assess_answer · score_viva   (arq tasks)                  │
│  templates/  viva_report.html (WeasyPrint PDF)                                        │
└───────┬──────────────┬───────────────┬────────────────────┬──────────────────────────┘
        │              │               │                    │
        ▼              ▼               ▼                    ▼
  Postgres 16     Redis 7         arq worker          File storage
  (pgvector)      jobs queue,     (same image,        /data/uploads/<sha[:2]>/<sha>.<ext>
  Neon in prod    pub/sub SSE,    max_jobs=4,         report PDFs, answer audio,
                  budget, CB,     timeout 300 s)      question MP3s
                  clock state

External (all behind mocks + replay; never required for the demo):
  GitHub REST api.github.com  (repo, commits, tree, languages)   ← GITHUB_TOKEN optional
  raw.githubusercontent.com    (file contents, no quota)
  LLM:  Gemini (gemini-3.8-flash) → Groq (openai/gpt-oss-120b) → Ollama (gemma4:e4b) → mock replay
  ASR:  Groq whisper-large-v3-turbo (English, primed) → Sarvam saaras:v3 → mock
  TTS:  Sarvam bulbul:v3 (Indian-English voice) → browser speechSynthesis
  apps/mocks (:9000) — speech mock with Sarvam-shaped responses
```

## 2. Stack (inherited from Spec 0, VivaVoce additions in bold)

| Layer | Choice |
|---|---|
| Web | Next.js 16, React 19, TypeScript 5 strict, Tailwind 4, shadcn/ui (new-york, neutral), lucide-react, motion 12, React Query 5, openapi-fetch + openapi-typescript, react-hook-form + zod, react-dropzone, wavesurfer.js 7, sonner, **shiki** |
| API | FastAPI, Pydantic v2 + pydantic-settings, SQLAlchemy 2 async + asyncpg, Alembic, arq, redis 5, httpx, google-genai, openai (Groq), sarvamai, pyjwt, argon2-cffi, structlog, uuid-utils, pymupdf, pytesseract, weasyprint + jinja2, **rapidfuzz** (used heavily), sse-starlette |
| Infra | Docker Compose (db, redis, api, worker, mocks, web, optional ollama), Makefile, GitHub Actions CI |
| Deploy | Vercel (web), Render free (API + worker in one process), Neon Postgres, Upstash Redis |
| New env | **`GITHUB_TOKEN`** (optional; fine-grained, public-repo read only; raises GitHub limit 60 → 5,000 req/h) |

## 3. Conventions (Spec 0)

- IDs: UUIDv7 strings (`uuid_utils.uuid7()`), server-side.
- Times: `timestamptz` UTC; shown in `Asia/Kolkata` via `Intl.DateTimeFormat('en-IN')`.
- API JSON is snake_case end-to-end (generated TS types keep snake_case).
- Every AI output row stores `model`, `prompt_version`, `input_hash`, `latency_ms` (`ai_calls` table).
- Errors: RFC 9457 `application/problem+json` with `code` and `request_id`.
- Prompts: `<task>.v<N>.md`, bump N on any change.
- Commits: Conventional Commits; branches `feat/<short>`, `fix/<short>`; squash to `main`; CI must be green.

## 4. Repository tree — everything VivaVoce adds or fills

Repo created from the `hackstarter` template as `vivavoce-<event>`. Files marked ★ are VivaVoce-specific;
others are Spec 0 files that VivaVoce configures.

```
vivavoce-<event>/
├─ .env.example                          + GITHUB_TOKEN=, APP_NAME=VivaVoce
├─ DECISIONS.md                          resolved versions, TTS voice, every deviation
├─ README.md                             Spec 0 §8.4 template filled for VivaVoce
├─ Makefile                              (make record extended for the viva flow, §8.4)
├─ apps/api/
│  ├─ alembic/versions/0002_vivas.py     ★ repo_snapshots, repo_files, vivas, questions, answers
│  ├─ app/
│  │  ├─ config.py                       + github_token: str = ""
│  │  ├─ models/product.py               ★ RepoSnapshot, RepoFile, Viva, Question, Answer
│  │  ├─ schemas/product.py              ★ RepoPreviewOut, CreateVivaIn, QuickVivaIn, VivaSummary,
│  │  │                                     VivaDetail, SourceOut, QuestionOut, CoveredOut,
│  │  │                                     AssessmentOut, QuestionReport, RevisionItem, ReportOut,
│  │  │                                     StartOut, SkipOut, TickIn, TickOut, AnswerTextIn
│  │  ├─ routers/product.py              ★ /repos/preview, /vivas*, /questions/{qid}/audio, /demo/reset
│  │  ├─ domain/viva/
│  │  │  ├─ __init__.py                  ★ new_viva_code() (§5.7) — see DECISIONS
│  │  │  ├─ repo.py                      ★ URL parse, GitHub fetch, filter, priority, cache
│  │  │  ├─ symbols.py                   ★ SYMBOL_PATTERNS + end-line rule
│  │  │  ├─ passages.py                  ★ candidate passages, report sections, injection strip, formatting
│  │  │  ├─ plan.py                      ★ plan validation, retry, fallback templates, ordering
│  │  │  ├─ verify.py                    ★ no_answer rule, quote verification, assessment guards
│  │  │  ├─ scoring.py                   ★ question score, criteria, total, band, reasons, revision items
│  │  │  └─ clock.py                     ★ tick math, pause, out-of-time handling
│  │  ├─ ai/speech.py                    + identifier prompt for Whisper; per-call provider order;
│  │  │                                     PRONUNCIATION map (SSE → "S S E", _ → space)
│  │  ├─ ai/prompts/
│  │  │  ├─ plan_questions.v1.md         ★ temperature 0.2
│  │  │  ├─ assess_answer.v1.md          ★ temperature 0
│  │  │  └─ quick_question.v1.md         ★ temperature 0.2
│  │  ├─ pipelines/viva.py               ★ prepare_viva, assess_answer, score_viva (arq)
│  │  ├─ worker.py                       + register the 3 tasks
│  │  └─ templates/viva_report.html      ★ WeasyPrint layout mirroring /report
│  ├─ scripts/seed.py                    + Arjun, Prof. Iyer, sample prepared session, VIVA-DEMO-01
│  ├─ scripts/record.py                  + scripted answers + 3 quick-viva repos
│  └─ tests/
│     ├─ domain/viva/                    ★ test_repo_filter, test_symbols, test_plan_validation,
│     │                                     test_verify, test_scoring, test_followup_policy,
│     │                                     test_clock, test_injection
│     ├─ api/test_vivas.py               ★ §9.2 flow
│     └─ fixtures/viva/                  ★ snapshot_canteen.json, plan_canteen.json,
│                                            12 transcript/assessment pairs, repos/{java-spring,go-cli}
├─ apps/web/
│  ├─ lib/brand.ts                       ★ { name:'VivaVoce', tagline, accent }
│  ├─ lib/demo.ts                        ★ 8 demo beats
│  ├─ lib/api/hooks.ts                   + useRepoPreview, useCreateViva, useQuickViva, useVivas,
│  │                                       useViva, useStartViva, useAnswer, useSkip, useEndViva,
│  │                                       useTick, useReport, useDemoReset
│  ├─ app/globals.css                    + --primary/--ring indigo
│  ├─ app/(marketing)/page.tsx           landing: hero, ImpactStrip, how it works, built with, limitations
│  ├─ app/login/page.tsx                 2 demo buttons
│  ├─ app/(app)/vivas/page.tsx           ★ My vivas / All vivas
│  ├─ app/(app)/vivas/new/page.tsx       ★ intake
│  ├─ app/(app)/vivas/[id]/page.tsx      ★ prep
│  ├─ app/(app)/vivas/[id]/room/page.tsx ★ viva room
│  ├─ app/(app)/vivas/[id]/report/page.tsx ★ report card
│  ├─ app/(app)/cohort/page.tsx          ★ stretch S1
│  ├─ components/patterns/voice-button.tsx  + `mode: 'hold'|'toggle'` prop, maxSeconds 90
│  ├─ components/viva/                   ★ examiner-orb, question-text, source-chip, category-chip,
│  │                                       viva-clock, progress-dots, turn-countdown, answer-panel,
│  │                                       ring-timer, examiner-notes, hint-sheet, mic-check,
│  │                                       repo-preview, prep-cards, transcript-highlight,
│  │                                       criterion-strip, question-accordion, revision-list,
│  │                                       quick-result-card, limitations-panel
│  ├─ lib/viva/                          ★ room-machine.ts (state machine), recorder.ts,
│  │                                       audio-player.ts (+ analyser), word-sync.ts, clock.ts,
│  │                                       fillers.ts
│  ├─ public/audio/{okay,right,i-see}.mp3 ★ filler clips
│  └─ e2e/demo-path.spec.ts              ★ §9.4
├─ seed/
│  ├─ users.json                         + Arjun (student), Prof. Iyer (instructor)
│  ├─ cache/github/{o}__{r}__{sha}.json  ★ canteen snapshot + 3 quick-viva repos
│  ├─ documents/viva/canteen_report.pdf  ★ 6 pages
│  ├─ documents/viva/answers/*.webm|*.wav + answers.md ★ 10 scripted answers
│  └─ replay/<sha256>.json               recorded LLM/ASR/TTS outputs
└─ docs/  architecture.png · demo-script.md · pitch.md · judging-qa.md
```

## 5. Service responsibilities

| Service | Responsibility in VivaVoce |
|---|---|
| `web` | All screens; audio capture/playback; client-side countdowns; SSE subscription; presenter bar |
| `api` | Auth, validation, CRUD, authorization, starting jobs, clock source of truth, report/PDF/audio serving |
| `worker` | `prepare_viva`, `assess_answer`, `score_viva`; emits `job_events` to Redis + DB |
| `db` | Core tables (Spec 0) + 5 VivaVoce tables |
| `redis` | arq queue, `job:<id>` pub/sub, AI budget `ai:tokens:<date>`, circuit breaker `ai:cb:<provider>`, viva clock state (see 09) |
| `mocks` | Speech mock (STT/TTS) when `SPEECH_PROVIDER=mock` and no replay match |

## 6. Configuration modes

| Mode | Command | Behaviour |
|---|---|---|
| Dev / demo (offline) | `make demo` | `AI_PROVIDER=mock`, `SPEECH_PROVIDER=mock`, `DEMO_MODE=true`; every AI/speech call served from `seed/replay`; GitHub from `seed/cache/github` |
| Record | `make record` | Real Gemini + Sarvam (+ Groq ASR), `AI_RECORD=true`; runs the Playwright demo path, the 10 scripted answers and the 3 quick-viva repos; writes replay files to commit |
| Prod demo | Render/Vercel | `AI_PROVIDER=mock` + committed replays; optional "Live AI" toggle for the judge's repo |
