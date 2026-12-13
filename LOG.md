# LOG.md — VivaVoce project log

Chronological record of everything done in this project. Newest entries at the bottom.
Format: `## YYYY-MM-DD — title`, then what was done, files touched, and outcomes (incl. failures).

---

## 2026-12-09 — Spec study and planning pack
- Read `Build Spec 3 — VivaVoce.pdf` (31 pp) and `Build Spec 0 — Hackstarter Foundation.pdf` (37 pp), extracted with pypdf in a scratch venv.
- Wrote the planning pack: product overview, architecture, screens, data & API, domain logic & AI, pipelines, seed/tests/quality, level plan, gaps/risks, master checklist.

## 2026-12-09 — Restructure into a project; decisions; timelines removed
- User direction: focus on building the project, not on hackathon timelines; log everything here; resolve conflicts by preferring VivaVoce (Spec 3) and choosing what is achievable.
- Environment check: Node 24.21, npm 11, Python 3.14 (system), make, git present. **Missing: Docker, Postgres, Redis, ffmpeg, uv.**
- Installed `uv` 0.13.13 (user-level, `~/.local/bin`) and CPython 3.13.18 via `uv python install 3.13`.
- `git init` in `VivaVoce/`; moved the planning pack to `docs/planning/`.
- Wrote `DECISIONS.md` (D01–D36), resolving every gap from planning doc 09 plus local-environment constraints (SQLite + in-process jobs locally, Postgres/Redis in Docker/prod; deterministic task mocks so the app works with no API keys).
- Rewrote `docs/planning/08-build-plan-levels.md` and the checklist as functional levels with no hour timelines.

## 2026-12-09 — Backend foundation + domain logic (L0 partial, L1, domain of L2–L5)
- Created `apps/api` (uv project, Python 3.13). Deps: FastAPI, SQLAlchemy async (aiosqlite + asyncpg), Alembic, httpx, pyjwt, argon2, structlog, uuid-utils, pymupdf, rapidfuzz, jinja2, sse-starlette. Optional extras: `redis` (arq), `pdf` (weasyprint).
- Core: `config.py`, `db.py` (portable JSON/JSONB, SQLite WAL), `models/core.py` (users, documents, jobs, job_events, audit_log, ai_calls), `models/product.py` (repo_snapshots, repo_files, vivas + D17 clock columns, questions, answers, D33 indexes), `errors.py` (problem+json, incl. repo.not_found / repo.rate_limited), `logging.py`, `deps.py` (JWT cookie, argon2, require_role), `events.py` (emit + in-memory/Redis pub/sub), `jobs.py` (inline/background/arq runner), `storage.py`, routers `auth`, `documents`, `jobs` (SSE replay-then-live).
- Domain (`app/domain/viva/`): `symbols.py`, `repo.py` (GitHub REST + raw fetch + cache + local-dir snapshot builder), `passages.py`, `plan.py` (validation, retry merge, fallbacks, mock plan, ordering), `verify.py` (no_answer, quote verification, guards, D11 heuristic assessor), `scoring.py`, `clock.py`, `__init__.py` (viva code).
- Tests: 8 domain test files per Spec 3 §9.1 → **53 passed**. Two initial failures were wrong line numbers / a bad fixture in the tests themselves, fixed.

## 2026-12-09 — AI layer, pipelines, API, seed, tests, migrations (L2–L5 + L7 backend)
- AI layer: `ai/gateway.py` (prompt files with YAML front matter, Jinja2 StrictUndefined, redaction, input hash, replay, budget, provider chain Gemini → Groq → Ollama → task mock, one repair call, circuit breaker, `ai_calls` logging, record mode), providers via httpx (D37), `ai/speech.py` (Groq Whisper with identifier prompt → Sarvam → mock; Sarvam TTS with pronunciation map; replay by hash), `ai/ocr.py`, `ai/redact.py`.
- Prompts: `plan_questions.v1.md`, `assess_answer.v1.md`, `quick_question.v1.md` (each ends with the injection guard line).
- Schemas (`schemas/product.py`), services (`services/viva.py` mapping + access rules + report assembly, `services/pdf.py`), pipelines (`pipelines/viva.py`: prepare_viva / assess_answer / score_viva), router (`routers/product.py`: all Spec 3 §4.1 endpoints + `/vivas/sample-report`, `/vivas/{id}/retake`, `/repos/cached`, `/vivas/{id}/report.html`), `main.py`, `/healthz`, report template.
- Sample project written at `seed/sample-repo/campus-canteen-queue/` — **exactly 23 files pass the filter**, 22–24 code passages. Report source `seed/documents/viva/canteen_report.md` → 6-page PDF (PyMuPDF) with sections detected correctly.
- `app/seed_data.py` + `scripts/seed.py`: demo users (password `demo1234`), sample snapshot cache, report PDF, a **hand-written plan replay** for the sample project (so offline questions are high quality), and VIVA-DEMO-01 → verified **10/16 "Solid, polish a few areas"**, revision items Q4, Q8, Q6 with GitHub line links.
- Symbol extraction fix (D39): brace languages end at the matching `}` (with paren and one-liner handling); TS ranges were wrong under the indentation-only rule. Regression test added.
- Mock assessor fix: classification now from verified key-point coverage (it had marked a deliberately vague answer "specific").
- API tests (`tests/api/test_core.py`, `tests/api/test_vivas.py`) cover the §9.2 flow, 409 for non-current question, practice hints, demo notes, quick viva, mock-ASR no_answer, SSE replay, demo reset, instructor access and 404 for another student. **Full suite: 68 passed.**
- Alembic: `alembic.ini`, async `env.py`, autogenerated `0001_core.py` and `0002_vivas.py` (fixed `Text()` → `sa.Text()`); verified upgrade → downgrade base → upgrade on a fresh SQLite DB.

## 2026-12-09 — Frontend (L6) + end-to-end tests (L8 partial)
- Read the bundled Next 16.5 docs first (`node_modules/next/dist/docs/`, per `apps/web/AGENTS.md`): with `cacheComponents`, client components that read `useParams`/`useSearchParams` must be inside `<Suspense>` (D48).
- `apps/web` (Next 16.5.1, React 19.3, Tailwind 4.3): `next.config.ts` rewrites `/api/*` and `/healthz` to FastAPI (D47). TS types generated from the API's OpenAPI (`lib/api/schema.d.ts`, `npm run gen:api`).
- Foundation: indigo tokens + dark mode (`app/globals.css`), `lib/api/{client,hooks}.ts` (problem+json → `ApiError`, toasts), `lib/sse.ts` (`useJobEvents`, `waitForJob`), `lib/viva/recorder.ts` (MediaRecorder webm/mp4, 90 s cap, level meter, Web Speech interim transcript), `lib/viva/speak.ts` (server audio or `speechSynthesis`, word-sync progress, fillers), `lib/storage-flag.ts`.
- Components: UI primitives (D46), patterns (AgentTrace, DocDrop, VoiceButton toggle/90 s ring, ImpactStrip, Empty/Error/Loading states, PresenterBar with keys 1–8 + Shift+R), viva components (chips, ExaminerOrb, QuestionText, ProgressDots, MicCheck, CodeView with shiki, ExaminerNotes, TranscriptHighlight, ScoreRing, LimitationsPanel).
- Screens: landing, login (two demo buttons + email form), app shell (sidebar, role switcher, auth redirect, focus mode for the room), `/vivas` list (student/instructor), `/vivas/new` (URL preview with languages bar, report upload, sample project, exam/practice, quick viva with cached repos), `/vivas/[id]` prep (live trace, what was read, practice topics, mic check, typed fallback, retry), `/vivas/[id]/room` (spoken question, countdown → auto-record, clock with server ticks and time-up, typed mode, follow-ups, skip/end, practice hint sheet, demo Examiner's notes with ticks, scoring trace, resume after refresh, quick-viva result), `/vivas/[id]/report` (score ring, criteria with reasons, revision items, per-question transcript highlights, covered/missed points, follow-ups, evidence code + GitHub links, audio, PDF with print fallback, retake).
- Backend additions: D45 browser transcript fallback (+ test), D51 evidence code in reports. Ruff clean; **69 tests pass**; migrations up/down/up OK.
- React Compiler lint (`react-hooks/set-state-in-effect`) flagged 8 places; all restructured (external-store hook, timer-driven countdown, derived scoring state) instead of disabling the rule. `tsc`, ESLint and `next build` clean.
- Smoke test through the proxy with curl: login, list, report 10/16, sample prep over SSE, vague answer → follow-up, D45 audio answer, skip, end → scored report; `report.pdf` 503 (no WeasyPrint, D09) and `report.html` 200.
- Playwright (`apps/web/e2e/`, chromium with fake mic): landing + axe, seeded report + evidence + axe, instructor view, full typed sample viva with follow-up → report, voice path with fake microphone + practice hint, quick viva; smoke specs also on a Pixel 7 viewport. First runs found two real issues (unstable pulsing stop button; colour contrast in badges and code theme) → fixed (D50). **9/9 pass.** Installed Playwright's chromium-headless-shell 1255 to match `@playwright/test` 1.65.2.
- Screenshots of landing, list, report, prep and room reviewed visually; landing impact copy tightened.

## 2026-12-09 — Frontend craft pass: scroll-driven UI and modern CSS techniques
- Researched current techniques (WebKit, Chrome, Josh Comeau, Next.js/React view-transition docs, Motion, CSS-Tricks) — sources and a technique → file map in `docs/frontend-techniques.md`.
- `globals.css`: new "Motion & depth layer" — layered hue-matched shadows, `linear()` spring easing, dot grid / grain / aurora textures, gradient text, cursor spotlight cards, `@property` rotating conic border, marquee, scroll progress bar, header that solidifies on scroll, `view()` reveals (fade-up, scale, clip-path), parallax, pure-CSS scroll-lit copy, pure-CSS pinned horizontal gallery with scroll-snap fallback, `scroll-state(stuck)` sticky bar, view-transition animations, reduced-motion and print overrides; `text-wrap: balance/pretty`, `interpolate-size`.
- New components: `components/motion/{spotlight-tracker,page-transition,count-up}.tsx`, `components/marketing/{hero-demo,scrolly,lit-copy,code-mock,sample}.ts(x)` (mocks use the real sample project's code and questions).
- Landing page rebuilt: sticky solidifying header + progress bar, hero with live viva card (word-by-word question, waveform, highlighted code), marquee, scroll-lit statement, 5-step sticky scrollytelling (read → plan → ask → follow up → report), pinned horizontal question gallery, count-up impact numbers, spotlight bento, clip-reveal CTA.
- App: page enter/exit view transitions on every app page and login; vivas list rows stagger in, spotlight, prefetch report on hover and morph the viva code into the report header (D54); report gets a scroll progress bar, sticky scroll-spy question bar (stuck shadow), animated expand/collapse, score ring that draws itself, criteria bars that grow on scroll, revealing cards; sidebar is sticky.
- First E2E run: axe found real contrast issues (a chip colour, an `opacity-80` label, the unfocusable mobile carousel) → fixed; and text measured mid-fade → D53. **9/9 Playwright pass**, `tsc` + ESLint + `next build` clean. Screenshots of every landing section and the report reviewed.

## 2026-12-09 — Claude Code project skills
- Added `.claude/skills/verify` (all quality gates, failures-only output), `.claude/skills/run-app` (seed/start/screenshot/stop, incl. the `pkill -f` pitfall) and `.claude/skills/vivavoce-conventions` (spec precedence, write-less-code rules, backend/frontend patterns, a11y gate, LOG/DECISIONS upkeep).
- Researched third-party plugins the user asked about (ponytail, graphify, Agent Skills / anthropics/skills); install commands handed to the user — plugins are installed by the user via `/plugin`, not by the agent.
- Installed (user-approved): **ponytail** plugin (user scope, `claude plugin install ponytail@ponytail`; hooks reviewed — local state files only, webhook off) and **graphify** 0.9.129 (`uv tool install graphifyy`, `graphify install --project --platform claude`): project hooks in `.claude/settings.json`, skill in `.claude/skills/graphify/`, rules in `CLAUDE.md`, git hooks to refresh the graph. Built the AST-only graph (`graphify update .`, no LLM): 1383 nodes / 3362 edges / 93 communities in 3.6 s.
- Added a root `CLAUDE.md` project section (layout, commands, rules), a PostToolUse hook `.claude/hooks/lint-edited.py` (ruff on each edited API file, silent when clean), and the root `.gitignore`.

## 2026-12-09 — Code review fixes, L9 (deploy + CI), keyboard E2E
- Code review (10 findings, all fixed): job streams private to their creator or instructors; atomic answer claim (no double submit); prepare/score errors reset the viva status; OCR off the event loop; SSE reads job_events from the DB so the arq worker path works (D56, D57); recorder discard on finish/skip/type-instead; SSE `onerror` ends waits when the stream is closed for good. 4 regression tests added.
- L9: `apps/api/Dockerfile` (+ entrypoint: migrations + seed), `apps/web/Dockerfile` (standalone), `docker-compose.yml` (Postgres 17, Redis 7, API, arq worker, web), `.dockerignore`, `.env.example`, `Makefile`, `scripts/smoke.sh` (passed against the local stack), `.github/workflows/ci.yml` (SQLite + Postgres API tests incl. migrations up/down and seeding twice, web, Playwright, compose smoke), root `README.md`, `scripts/record.py` (`make record`, needs keys) and `scripts/latency.py` (`make latency`). Docker itself isn't available locally — CI proves those paths (D58).
- `e2e/keyboard.spec.ts`: a whole viva done with the keyboard alone.
- Dead code removed with vulture/knip (unused constants, helpers, `impact-strip.tsx`, format helpers).

## 2026-12-09 — /simplify pass over the whole codebase (4 review agents: reuse, simplification, efficiency, altitude)
- API: one `_start_prepare(**fields)` creates every viva (new, quick, retake); report.pdf/.html reuse `report()`; PDF rendering moved off the event loop; skip is a single `advance()`; vivas list fetches student names in one query (was one per viva); `summary()` and `repo_info()` use `parse_repo_url`; one `_shiki_lang()`; unused re-exports dropped.
- AI gateway: `complete_with_meta`/`CallMeta` (no readers) folded into `complete`; prompt files and Jinja templates cached.
- Hot paths: ASR identifier priming computed once per repo snapshot with a single token count (was every file reloaded and one regex per symbol on every answer); one pooled keep-alive HTTP client (`app/http.py`) for LLM, speech and GitHub calls; independent GitHub metadata calls run concurrently; SSE polls the DB every 1 s only with the arq worker (5 s safety net in-process, where the broker wakes it).
- Web: `IS_DEMO` defined once (`lib/demo.ts`); `vivaPath()` status → route (`lib/viva/paths.ts`); `errorTitle()` replaces repeated `ApiError` ternaries; `ApiError.message` used for detail-or-title; one `openJobStream()` behind `useJobEvents`/`waitForJob`; `signedIn()` shared by both logins; presenter `resetDemo()`; room: `dropRecording()` for finish/skip/type-instead, only the latest thinking label kept; CodeView no longer re-highlights on every parent render (stable default); per-frame level/progress state quantized so React skips renders that change nothing visible.
- Skipped (would change behaviour or reach well beyond a cleanup): step context manager for pipeline events, in-memory event seq counters, `to_thread` for symbol extraction and file I/O, gathering TTS chunk POSTs, backend-computed GitHub URLs on `SourceOut`, `response_model`s for the remaining hand-typed client responses, ExaminerNotes via `useViva` (different cache key/refetch rule).
- Checks: ruff clean, **73 pytest pass**, ESLint + tsc clean, `next build` OK, **Playwright 10 passed / 1 skipped**; graph refreshed.

## 2026-12-09 — L10 stretch: cohort, ownership, Hinglish, code pointer, CSV
- **S1 cohort** (`/cohort`, instructor nav): 4 stat cards, students × criteria heatmap (number always printed; lightness skips the mid-tones so every cell passes 4.5:1), common gaps, links to each report. `app/services/cohort.py`; seed now has 5 classmates (VIVA-DEMO-02…06, scores 4–15) via `seed_completed_viva()` with answer profiles and new strong answers (quotes verified at seed time).
- **S2 ownership**: `commit_share()` shared by prep, report and cohort; instructor-only banner on the report and a cohort column, wording per spec.
- **S3 Hinglish**: New-viva checkbox → `vivas.language` (migration 0003, verified up/down/up + `alembic check`); Sarvam code-mix first, Whisper auto-detect; prompt branch only when Hinglish. `create_all` now adds missing columns to old local SQLite DBs.
- **S4 code pointer**: `app/domain/viva/pointer.py`; report lists "You named …" and highlights those lines.
- **S5**: `GET /cohort.csv` with formula-safe cells.
- Also: HTTP client pool keyed by event loop (safe across loops); symbol extraction and answer-audio reads moved off the event loop; instructor reports say "Weakest areas" instead of the student-facing heading.
- Tests: +12 (cohort API/CSV/injection/wording, pointer, Hinglish storage/prompt/ASR routing, HTTP pool) → **85 pytest pass**; Playwright cohort spec (desktop + mobile, axe) → **12 passed / 1 skipped**; `scripts/smoke.sh` gains cohort + CSV checks and passed against the local stack. Screenshots of cohort and instructor report reviewed.

## 2026-12-10 — First push + CI green
- `scripts/record.py` signs in with the seeded student's password (demo login is off under `DEMO_MODE=false`, which caused a 403).
- Pushed to the private GitHub repo (`main`). First CI run: 4/5 green; the Docker job failed because git drops the empty `apps/web/public` folder the web image copies → added `public/.gitkeep`, removed the unused `public/audio`.
- Second run: **all 5 jobs green** — SQLite and Postgres API tests (incl. migrations up/down, seeding twice), web lint/types/build, Playwright + axe, and the full Docker compose stack (Postgres, Redis, API, arq worker, web) passing `scripts/smoke.sh`. The Docker/Postgres/worker paths (D58) are now proven.
- `make record` second run: fixed the follow-up answer pick in `scripts/record.py` (it sent the whole follow-up tuple as the text), and a malformed typed answer (wrong JSON shape or invalid JSON) now returns the standard 422 instead of a 500 (+ regression test, **86 pytest pass**). The Sarvam TLS "hostname mismatch" errors were network-side: from this machine the certificate verifies and 8 concurrent HTTPS calls succeed; no proxy/cert overrides are set.
- `make record` third run (real keys): Gemini 503 (overloaded), Groq 413 on planning (prompt above its request size) then 429, Sarvam TTS 400 on every call → planning fell back to the mock planner, so the scripted answers didn't match and the 6 recorded Groq assessments were mostly "no_answer"; deleted them. Fixes: Sarvam TTS sends `language_code` (not `target_language_code`) and defaults to a valid bulbul:v3 voice (`priya`; `anushka` doesn't exist for v3), and its error body is now logged; the AI gateway retries a provider once on 429/5xx (honouring a short Retry-After) before falling back. **88 pytest pass.**
- `make record` fourth run: Sarvam TTS now works (8× 200); Gemini still 503 after the retry and Groq 413 on planning, so the mock planner made different questions again → 17 mismatched replays (9 assessments, 8 TTS) deleted. Root fix: `settings.ai_replay_tasks` — tasks that use an existing replay even with real providers; `scripts/record.py` sets it to `plan_questions`, so recording always uses the seeded sample plan (the questions DEMO_ANSWERS answer) and records only assessments + examiner audio. Test proves Q1 is the seeded question with demo mode off and no provider (fails without the setting). **89 pytest pass.**
- `make record` fifth run **succeeded**: every answer got its scripted result (Q2/Q6 vague → follow-ups, Q4 wrong, Q8 no answer, rest specific) via Groq (Gemini still 503); 10 Sarvam voice clips + 10 assessments recorded (20 files, 2.5 MB of audio).
- The recorded question audio exposed two bugs, both fixed: (1) D65 — Skip/Space/mic were ignored while the next question was read aloud; (2) D64 — "mock" mode called real Groq/Whisper whenever a key was in `.env` (Whisper invented text for the fake mic's silence). Tests: +2 offline tests (verified to fail without the fix) → **91 pytest pass**; **Playwright 12 passed / 2 skipped** with the new recordings.
- Committed + pushed the recording-run work. D66: Groq 413 → trimmed planning prompt retried (+1 test; live Groq check returned a real plan). D67: S4 practice walkthrough (+1 Playwright test); room header link fixed for axe `label-content-name-mismatch`. **92 pytest pass; Playwright 13 passed / 2 skipped.**

## 2026-12-12 — One-click on/off + Hackstarter Foundation kit
- `scripts/site.sh` (`on|off|toggle|status`; loads nvm's Node 24 because Windows-launched WSL shells skip `.bashrc`) and `VivaVoce On-Off.bat` in the project root (double-click from Windows: starts in a minimised window and opens the browser, or stops).
- Created `../Hackstarter Foundation/` — reusable kit for the next projects: frontend techniques + "good frontend" checklist, lessons learned, generic conventions skill, verify/run-app skill templates, lint hook, plugin/setup notes, on/off scripts.

## 2026-12-13 — Research-driven improvements, live provider checks, full documentation
- Research (docs/related-work.md): NYU Stern voice oral exams, Barba & Stegner conversational exam, Church/Drake/Harris viva simulator, Georgia Tech Socratic Mind, CoralTalk, VivaSensei, CodeViva and repo-interview tools. No open project combines voice + the student's own code + quote-backed marks.
- **D68 instructor review**: adjust a question's mark (0–4) with a required reason; `services.rescore` recomputes criteria/total/band/revision items (also used by `score_viva` now); audit log; migration 0004 (up/down/up + `alembic check` clean). Report shows "Adjusted by your instructor" with the examiner's original mark; HTML/PDF template too. Instructor-facing answer labels ("What the student said").
- **D69 Hinglish bug found by a live check**: Sarvam `codemix` returned Devanagari, so Hinglish answers could never match key points → `translit` (verified live: "Maine assign token function mein select for update use kiya…") + regression test.
- **D70** one question per turn (plan rejection + follow-up trim). **D71** Repeat question (`R`), "I need a moment", quick-viva link on New viva.
- Sonner toast text colours darkened to pass WCAG AA (axe caught 4.25:1 on the success toast).
- Installed WeasyPrint (`make setup` now runs `uv sync --extra pdf`): PDF export works locally.
- Live checks with the real keys: Groq and Gemini JSON calls OK (first attempt failed on network, retry OK; Gemini ~11 s); Sarvam TTS + STT OK; quick viva of `pallets/itsdangerous` planned by Groq (`TimestampSigner.sign`, `src/itsdangerous/timed.py L22–82`); `scripts/smoke.sh` passed against the local stack.
- Docs: `docs/user-guide.md`, `instructor-guide.md`, `architecture.md`, `api.md`, `troubleshooting.md`, `related-work.md`; README docs index + on/off section.
- Gates: ruff clean, **97 pytest pass**, ESLint + tsc clean, `next build` OK, **Playwright 14 passed / 2 skipped** (new `e2e/review.spec.ts`, repeat-question step in `viva.spec.ts`). Screenshots of room, report, adjust form, instructor list and mobile reviewed.
- Not done: ffmpeg (needs sudo), Docker locally (not installed; CI covers it).

## 2026-12-13 — Next.js "dropped segment" insight, ffmpeg + long Sarvam answers
- User saw the Next 16.5 dev Insight "could not validate that a segment has instant navigation … page.tsx dropped from rendering" on `/vivas`. Read `node_modules/next/dist/docs/messages/instant-unrendered-segment.md`: cause was `AppShell` returning a skeleton instead of `{children}` until `/auth/me` loaded (always the case at prerender). Fixed by rendering the shell + page always (D73). Verified: 7 student/instructor pages in `next dev`, no new validation errors in the server log, dev badge clean.
- User installed ffmpeg 8.0.1. Live check showed Sarvam STT rejects > 30 s (400) while answers may be 90 s and D13 chunking had never been written → `wav_chunks` + concurrent piece transcription (D72); live 50 s answer → 139 words. +2 tests.

## 2026-12-13 — Colour themes (D74)
- Five palettes designed in OKLCH and checked with a contrast script before use (Classic's dark accent text was 4.13:1 on its tint → raised). Default **Peacock**; options Chalkboard, Inkwell, Phosphor, Classic; appearance System/Light/Dark. `lib/theme.ts` (store), `lib/theme-script.ts` (pre-paint script), `components/patterns/theme-picker.tsx` (header button on landing, app shell and room).
- Replaced hard-coded indigo (`oklch(0.45 0.19 275)` accent text, heatmap hue 275) with tokens; code view uses shiki dual themes; Sonner follows the appearance; removed unused `BRAND.accent`.
- Found while doing it: Tailwind `dark:` variants never applied (no `.dark` class) → dark-mode badges used light text colours. Headline gradient's second colour was ~2:1 on paper in light themes → mixed toward the text colour.
- axe (serious/critical) on landing, vivas, new viva, report, cohort, instructor report × 5 themes × light/dark: 2 issues in Chalkboard dark (highlighted code line tint, warning badge) fixed → 0. New `e2e/theme.spec.ts`.

## 2026-12-13 — Ready for hosting (D75)
- `docker-compose.prod.yml` + `deploy/Caddyfile` (`make prod-up` / `prod-logs`), `docs/deploy.md` (VPS, DNS, `.env`, demo vs real class, accounts, backups/restore, costs, other hosts), README section, `.env.example` `DOMAIN`.
- API hardening: JWT secret guard, Lax cookie, login lockout, demo accounts blocked on hosted non-demo servers; `scripts/create_user.py`. +5 tests (`tests/api/test_hosting.py`).
- CI docker job now also brings up the hosting overlay (Caddy, internal cert for localhost) and runs `smoke.sh https://localhost`, and checks the API port is not published. Docker isn't installed locally, so the overlay is verified only by CI.

## 2026-12-13 — Free hosting on Vercel + Render + Neon, accounts (D76, D77)
- User: keep their account as admin, make it prod-ready, host on Vercel for free. Researched free tiers (Render free 512 MB/sleeps 15 min/no disk; Vercel Python functions lack ffmpeg/WeasyPrint/background work; Neon free 0.5–1 GB) → Vercel web + Render API (Docker) + Neon.
- Files in the database (`file_blobs`, migration 0005, Range responses), Neon URL normalisation, restart recovery for in-process jobs, demo seed only in demo mode, security headers in `next.config.ts`, `render.yaml`.
- Accounts: startup admin from env (set in the local git-ignored `.env`), People page + `/api/v1/people`, change password, `is_demo` on `/auth/me`; role switch hidden for real users. `docs/deploy.md` rewritten (A: free, B: own server, C: accounts, D: limits); API, instructor, user guides + README updated.
- Gates: 109 pytest, ruff clean; tsc + ESLint clean; build OK; Playwright 16 passed / 2 skipped (new `e2e/people.spec.ts`; the API under test gets an e2e admin via env). Note: e2e against the running `next dev` on 127.0.0.1 fails at hydration (dev-origin check) — run it against `next start` as CI does.
- Not verified: an actual Vercel/Render/Neon deployment (needs the user's accounts).

## 2026-12-13 — Demo-ready hosting (D78)
- User decided the hosted site is demo-only. Demo reset now removes visitors' uploads/recordings and orphaned bytes; scheduled reset for hosted demos; public-demo notice on login and New viva; `render.yaml` demo defaults (browser speech, 200k token budget, no admin); deploy guide updated. +2 tests (111 pytest).

