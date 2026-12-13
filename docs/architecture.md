# Architecture

```
Browser (Next.js 16, React 19)          FastAPI (apps/api)                         Outside (optional)
───────────────────────────────         ─────────────────────────────────────      ─────────────────────
pages + React Query        ──/api/*──▶  routers  ──▶ services ──▶ domain/viva       GitHub REST + raw
MediaRecorder + Web Speech  (rewrite,   │             │                             Gemini / Groq / Ollama
SSE job streams             same origin)│             └─▶ pipelines (jobs) ──▶ ai/  Groq Whisper, Sarvam
                                        └── SQLite (local) / Postgres  ·  in-process jobs / Redis + arq
```

- **Same origin**: the browser only calls `/api/*`; Next rewrites it to FastAPI (`next.config.ts`), so
  the JWT cookie works without CORS.
- **Works offline**: every AI and speech call has a deterministic mock and a replay file. With no keys the
  sample project and seeded demo run end to end.

## Backend (`apps/api/app`)
| Folder | Role |
|---|---|
| `routers/` | HTTP: `auth`, `documents`, `jobs` (SSE), `product` (repos, vivas, report, cohort, demo). |
| `services/` | Access rules (`viva_for`: other students get 404), ORM → schema mapping, report assembly, `rescore`, cohort, PDF. |
| `domain/viva/` | Pure logic, fully unit-tested: `repo` (GitHub fetch + file filter), `symbols`, `passages`, `plan` (question validation + fallbacks), `verify` (no-answer, quote verification, guards), `scoring`, `clock`, `pointer`. |
| `pipelines/` | Background jobs: `prepare_viva`, `assess_answer`, `score_viva`. Each step `emit()`s progress events. |
| `ai/` | `gateway.complete()` — prompt files, input hash, replay, daily token budget, provider chain Gemini → Groq → Ollama → mock, one JSON repair call, retry on 429/5xx, trimmed retry on 413, circuit breaker, `ai_calls` log. `speech.py` — ASR (Groq Whisper / Sarvam) and TTS (Sarvam bulbul). `ocr.py`, `redact.py`. |
| `models/` | `core.py`: users, documents, jobs, job_events, audit_log, ai_calls. `product.py`: repo_snapshots, repo_files, vivas, questions, answers. |
| `prompts/` | `plan_questions`, `assess_answer`, `quick_question` (versioned Markdown + Jinja). |

### Jobs and live progress
Long work runs as a job: the router creates a `jobs` row and `enqueue()`s after commit. Locally jobs run
in-process (`JOBS_MODE=background`); in Docker an **arq** worker runs them from Redis. Each step writes
`job_events`; `GET /jobs/{id}/events` is an SSE stream that replays history then goes live, so a refresh
never loses progress.

### A viva, end to end
1. **Create** (`POST /vivas`) → `prepare_viva`: fetch the repo at a pinned commit (≤ 40 files, ≤ 300 KB,
   tests/vendor/lock files excluded), extract symbols, read the report PDF's text layer (if unreadable, the viva uses code only),
   strip injected instructions, build code + report **passages**.
2. **Plan**: the LLM proposes 8 questions (2 per category, ≥ 5 on code); code validates each (known source,
   ≤ 35 words, **one question per turn**, 2–4 key points, no duplicate symbol), asks once for replacements,
   then fills gaps with templates. The examiner's voice is synthesised per question.
3. **Run**: `start` → the clock (420 s) is server-side; the browser `tick`s every 10 s (capped).
   Each answer (`audio` or typed) → `assess_answer`: transcribe (browser transcript as fallback), detect
   no-answer, LLM classifies and proposes covered points **with quotes**, code verifies each quote against
   the transcript (fuzzy ≥ 85, ≥ 4 words), applies guards, decides a follow-up (vague, ≤ 4, ≥ 60 s left).
   Answers are claimed atomically, so a double submit can't advance twice.
4. **Score** (`end` → `score_viva`): `domain/viva/scoring.py` computes per-question 0–4, criteria, total
   /16, band and revision items. Instructor adjustments (`questions.override_score`) replace a question's
   computed mark; `services.rescore` recomputes everything after an adjustment.

## Frontend (`apps/web`)
- App Router; each `page.tsx` is a thin server component wrapping a client view in `<Suspense>` and a
  view transition. Data through React Query hooks in `lib/api/hooks.ts`; types generated from the API's
  OpenAPI (`npm run gen:api`).
- `lib/viva/recorder.ts` (MediaRecorder + level meter + Web Speech interim text), `lib/viva/speak.ts`
  (server audio or `speechSynthesis` with word-sync), `lib/sse.ts` (job streams).
- Motion and depth: CSS scroll-driven animations and view transitions, all progressive and off for
  reduced motion — see `docs/frontend-techniques.md`.

## Data model (main tables)
| Table | Holds |
|---|---|
| `users` | email, name, role (`student`/`instructor`), argon2 hash, `is_demo` |
| `documents`, `file_blobs` | metadata of uploaded PDFs, answer audio, examiner audio · their bytes, by SHA-256 (in the database, so hosts with temporary disks lose nothing) |
| `repo_snapshots`, `repo_files` | a repo at one commit: metadata, contributors, the filtered files |
| `vivas` | code (`VIVA-XXXXXX`), student, mode, language, status, clock, scores, band, revision items |
| `questions` | ordinal, category, text, source (path/lines or page), key points, hint, status, follow-up parent, instructor override |
| `answers` | transcript, audio, classification, covered points with quotes, score, feedback |
| `jobs`, `job_events` | background work and its progress |
| `ai_calls`, `audit_log` | every provider call (latency, tokens, ok); every instructor adjustment, account change and password change |

## Security and privacy
JWT in an HttpOnly, SameSite=Lax cookie (Secure outside dev); the API won't start on a hosted server
with a weak `JWT_SECRET`; argon2 passwords with a 10-failures-per-15-min lockout per email; role checks on instructor endpoints;
another student's viva or job is a 404; uploads are size- and type-checked; prompts run through
redaction and injection stripping; CSV cells are formula-safe; problem+json errors never leak stack traces.
Hosted deployments sit behind Caddy (HTTPS, HSTS, security headers) with only ports 80/443 public —
see [deploy.md](deploy.md).
