# DECISIONS.md

One line of reasoning per deviation from or clarification of the specs.
**Precedence rule:** Spec 3 (VivaVoce) wins over Spec 0 (Hackstarter). Where both are silent, pick the
simplest option that works on this machine and in the demo.

Build environment (2026-12-09): WSL2 Linux, Node 24.21, Python 3.13 via uv 0.13. **No Docker, Postgres,
Redis or ffmpeg locally.** Several decisions below exist so the app runs fully without them while keeping
the production stack from the specs.

## Infrastructure / foundation

| ID | Date | Decision | Why |
|---|---|---|---|
| D01 | 2026-12-09 | Database is **Postgres in Docker/prod**, **SQLite (aiosqlite) for local dev and tests**. Models use portable SQLAlchemy types (`JSON` with a JSONB variant on Postgres). | No Postgres locally; one model definition for both |
| D02 | 2026-12-09 | Migrations are hand-written Alembic `op.create_table` (portable), not raw SQL. Columns and names match Spec 3 §3 exactly. | Spec 0 uses raw PG SQL, which does not run on SQLite |
| D03 | 2026-12-09 | Background jobs: **in-process asyncio runner** when `REDIS_URL` is empty (local/tests); arq when Redis is configured. Same task functions either way. | No Redis locally |
| D04 | 2026-12-09 | Job event pub/sub: in-memory broker locally, Redis pub/sub when configured. SSE always replays stored `job_events` first (Spec 0 behaviour kept). | Same reason |
| D05 | 2026-12-09 | Retrieval (chunks + embeddings + pgvector) is **not built**. VivaVoce uses report sections and code passages directly. | VivaVoce never calls `retrieve()`; avoids pgvector |
| D06 | 2026-12-09 | Mocks service (WhatsApp/UPI/SMS/govdata) is **not built**. The speech mock lives in-process. | Not used by VivaVoce |
| D07 | 2026-12-09 | OCR: PyMuPDF text layer only; Gemini vision / Tesseract are optional fallbacks if available. | Student reports are digital PDFs; Tesseract is not installed |
| D08 | 2026-12-09 | ffmpeg is optional: if present, convert to 16 kHz mono WAV; otherwise send the original webm to Groq Whisper (which accepts webm). | ffmpeg is not installed |
| D09 | 2026-12-09 | PDF export uses WeasyPrint if its system libraries load; otherwise `report.pdf` returns 503 and the UI offers "Print" (browser print stylesheet). | WeasyPrint needs pango |
| D10 | 2026-12-09 | Python 3.13 (spec) via uv, not the system Python 3.14. | Spec 0 pins 3.13 |

## AI / speech

| ID | Date | Decision | Why |
|---|---|---|---|
| D11 | 2026-12-09 | **Task-specific deterministic mocks**: with no API keys, `plan_questions` uses the §7.1 fallback templates over real passages, and `assess_answer` uses a keyword-overlap heuristic that returns real transcript quotes. Replay files are still checked first. | Spec 0's placeholder mock would make the offline demo meaningless; VivaVoce already defines fallback templates |
| D12 | 2026-12-09 | `transcribe()` takes `prompt` and a per-call provider order. VivaVoce English order: **Groq Whisper (identifier prompt) → Sarvam → mock** (Spec 3 over Spec 0). | Spec 3 §5.4 |
| D13 | 2026-12-09 | Sarvam STT fallback chunks audio into ≤ 30 s pieces only when ffmpeg is available; otherwise it is skipped. | Spec 0 notes a 30 s clip cap |
| D14 | 2026-12-09 | Speech mock: transcribe returns the replay transcript if the audio hash is known, else `""`, so the UI asks the user to type or retry; TTS mock returns no audio and the client uses `speechSynthesis`. | Works with no keys |
| D15 | 2026-12-09 | The filler clips ("Okay.", "Right.", "I see.") are spoken with `speechSynthesis` unless MP3s exist in `public/audio/`. | No recorded voice yet |

## Viva behaviour (Spec 3 gaps)

| ID | Date | Decision | Why |
|---|---|---|---|
| D16 | 2026-12-09 | `<VoiceButton>` gets `mode: 'hold' \| 'toggle'` and allows up to 90 s; VivaVoce uses toggle/90 s. | Spec 3 §2.4 over Spec 0 §5.5 |
| D17 | 2026-12-09 | Clock state is stored as **two extra `vivas` columns**: `last_tick_at TIMESTAMPTZ`, `assessing BOOLEAN DEFAULT false`. | Achievable without Redis; transactional |
| D18 | 2026-12-09 | The current question is the single question with `status='asked'`. Answer and skip return 409 for any other question. | Spec 3 §4.1 needs a definition |
| D19 | 2026-12-09 | A vague answer that cannot get a follow-up (4 used, or < 60 s left) is final: `min(base, 2)`. | "Provisional" only covers the before-follow-up case |
| D20 | 2026-12-09 | The main question's final classification is the follow-up's. Follow-up `wrong` → 0; follow-up `no_answer`/`vague` → `min(union_base, 2)`; `specific` → `union_base`. | Spec 3 §5.4 undefined combinations |
| D21 | 2026-12-09 | All score rounding is **round-half-up** (`Decimal.quantize(ROUND_HALF_UP)`), not Python's banker's rounding. | 8.5 must become 9 |
| D22 | 2026-12-09 | Revision items follow the rule (lowest score, ties → earlier ordinal): VIVA-DEMO-01 gives Q4, Q8, Q6. | §5.5 rule over the §8.2 listing order (same set) |
| D23 | 2026-12-09 | Every `/vivas/{id}` endpoint and page accepts the UUID **or** the viva code. | `/vivas/VIVA-DEMO-01/report` in §2.6/§9.4 |
| D24 | 2026-12-09 | The report is uploaded with `parent_type='viva'`, `parent_id=NULL`; `POST /vivas` claims it (sets parent_id, checks owner). | Upload happens before the viva exists |
| D25 | 2026-12-09 | Ingestion fetches all filtered candidates (hard ceiling 150), computes symbols, sorts by priority/symbols/size, then caps at 40 files / 300 KB. | "More symbols first" needs content |
| D26 | 2026-12-09 | A Python route decorator merges with the following `def` into one route symbol (decorator line → function end). | Keeps routes inside the 8–80 line passage window |
| D27 | 2026-12-09 | `new_viva_code()` lives in `app/domain/viva/__init__.py`. | Spec 3 §5.7 names no file |
| D28 | 2026-12-09 | Key points reach the browser only for completed vivas, or in demo mode for the Examiner's notes panel. | Exam mode must not leak answers |
| D29 | 2026-12-09 | Quick viva: `mode='exam'`, no clock enforcement, own `QuickQuestion` schema (1 walkthrough). | §7.4 / §6.4 |
| D30 | 2026-12-09 | Key points marked "open" (fallback without summary) score 4 if `specific`, 2 if `vague`, else 0. | §7.1 says "scored on specificity only" |
| D31 | 2026-12-09 | `assess_answer` is idempotent: it never creates a second follow-up for a parent, and it updates the answer row in place. | Retry safety |
| D32 | 2026-12-09 | "Retake in practice mode" creates a new viva (same repo URL, snapshot and report, `mode='practice'`) and plans again. | Questions vary per attempt |
| D33 | 2026-12-09 | Added indexes on questions(viva_id, ordinal), answers(question_id), vivas(student_id, created_at), repo_files(snapshot_id, priority). | Performance |

## Demo content

| ID | Date | Decision | Why |
|---|---|---|---|
| D34 | 2026-12-09 | `campus-canteen-queue` is written locally under `seed/sample-repo/` and turned into a cached snapshot (`seed/cache/github/`) with a placeholder commit SHA. Pushing it to a real GitHub org is the user's step; until then, report links point at a not-yet-existing repo. | Creating public repos is outward-facing |
| D35 | 2026-12-09 | VIVA-DEMO-01 is seeded with scripted **transcripts** (no audio files). The report hides the audio player when there is no audio. | No human recordings yet |
| D36 | 2026-12-09 | The demo report PDF is generated from Markdown with PyMuPDF by a seed script. | No external tooling needed |

## Added during the build

| ID | Date | Decision | Why |
|---|---|---|---|
| D37 | 2026-12-09 | LLM/speech providers are called with httpx REST calls, not the google-genai / openai / sarvamai SDKs. | Fewer dependencies; one HTTP client; same behaviour |
| D38 | 2026-12-09 | "Use the sample project" runs the real prepare pipeline from the cache plus a seeded **hand-written plan replay**, instead of a pre-seeded prepared session. | The trace still replays instantly, and the pipeline is exercised |
| D39 | 2026-12-09 | Brace languages (TS/JS/Java/Go) end a symbol at its matching `}` (capped at +60 lines); Python keeps the spec's indentation rule. | The indentation rule gave wrong ranges for nested TS functions |
| D40 | 2026-12-09 | A `wrong` classification needs feedback of at least 5 words, otherwise it is downgraded to `vague` (code can't check "names the contradiction" precisely). | Achievable form of the §6.3 guard |
| D41 | 2026-12-09 | Mock assessor (D11) classifies `specific` when at least half the key points have verified quotes; open key points use code identifiers named in the answer. | Deterministic and hard to game |
| D42 | 2026-12-09 | Extra endpoints: `POST /vivas/sample-report` (copy of the seeded report for the caller), `POST /vivas/{id}/retake`, `GET /repos/cached` ("Try one of these instead"), `GET /vivas/{id}/report.html` (print view when WeasyPrint is missing). | Needed by spec features; names don't clash with spec routes |
| D43 | 2026-12-09 | The client sends `duration_ms` with the audio upload (capped at 90 s); the server does not decode audio to measure it. | No ffmpeg locally |
| D44 | 2026-12-09 | Migrations are Alembic **autogenerated** from the models (D02 revised) and checked by upgrade/downgrade on a fresh DB. | Exact match with the models; still portable |
| D45 | 2026-12-09 | The client sends its Web Speech (`SpeechRecognition`, en-IN) transcript as `browser_transcript` with each recording; the server uses it only when every ASR provider returns empty text (`asr_provider='browser'`). | With no Groq/Sarvam key the mock ASR returns "" (D14), so spoken answers would always be "no answer" |
| D46 | 2026-12-09 | Frontend UI primitives (Button, Card, Badge, Input, Dialog/Sheet) are hand-written in shadcn style instead of generated by the shadcn CLI; dialogs and sheets use the native `<dialog>` element. | CLI is interactive; native dialog gives focus trap, Esc and backdrop for free |
| D47 | 2026-12-09 | The browser calls the API same-origin through a Next.js rewrite (`/api/*` → FastAPI); SSE streams through it unbuffered. | First-party session cookie, no CORS setup, one URL to deploy |
| D48 | 2026-12-09 | Pages are thin server components that wrap a client view in `<Suspense>` (required by `cacheComponents` for `useParams`/`useSearchParams`); data comes from React Query. | Next 16.5 Cache Components rules; the app is session-driven |
| D49 | 2026-12-09 | Without a server TTS key, questions are spoken with `speechSynthesis` (en-IN voice when installed) and word sync uses an estimated 380 ms per word. | D14 TTS mock returns no audio |
| D50 | 2026-12-09 | The recording ring pulses as a halo behind a **static** stop button; code views use shiki's GitHub *high-contrast* themes; badge text uses darker shades of the status colours. | Found by the E2E/axe run: a moving button can't be clicked reliably, and the default theme/badges failed WCAG AA contrast |
| D51 | 2026-12-09 | `QuestionReport` carries `source_code`/`source_language` so the report's Evidence panel shows the cited lines (completed vivas only). | Evidence needs the code; reports exist only after the viva ends, so nothing leaks |
| D52 | 2026-12-09 | Motion is layered **CSS-first**: scroll-driven animations (`scroll()`/`view()`), `@property`, `scroll-state()` and React `<ViewTransition>` are native; motion (already a dependency) is used only where JS state is needed (scrollytelling step, count-up, height-auto). No GSAP/Lenis. Everything is progressive and reduced-motion safe. Details: `docs/frontend-techniques.md`. | Native APIs run off the main thread and need no new dependencies; unsupported browsers just see the final state |
| D53 | 2026-12-09 | `expectAccessible()` emulates `prefers-reduced-motion: reduce` and waits for finite animations before running axe. | axe measured text mid-fade (partial opacity) as a contrast failure; the settled page is what users read. Real contrast issues found on the way were fixed |
| D54 | 2026-12-09 | Shared-element morph (vivas list → report) relies on **intent prefetch**: hovering/focusing a completed viva prefetches its report, so the destination renders in the same commit and the pair forms. Without prefetch the page still gets its enter transition. | React only pairs named ViewTransitions when both sides commit together |
| D55 | 2026-12-09 | `graphify-out/` is git-ignored (not committed as graphify suggests); it is rebuilt locally in ~4 s by `graphify update .` and the git hooks. | Avoids a 5 MB file rewritten on every commit; the graph is derived data |
| D56 | 2026-12-09 | SSE job streams read **the job_events table** (status first, then new events) once a second; the in-memory broker only wakes a stream early. Redis pub/sub is removed (D04 revised); Redis is used only by arq. | Works when jobs run in the arq worker (another process), fixes a race that could drop the final event, and deletes code |
| D57 | 2026-12-09 | Jobs are visible only to their creator or an instructor (404 otherwise). An answer claims the viva with an atomic `UPDATE … WHERE assessing = false`; answer/skip return 409 while an answer is being checked. | Code review: job streams leaked other students' transcripts; double submits advanced the viva twice |
| D58 | 2026-12-09 | Docker: one API image runs both the API (migrations + idempotent seed on start via `RUN_MIGRATIONS=1`) and the arq worker; the web image is Next `standalone`, with the `/api` proxy target baked in at build time. CI runs a full compose smoke test (`scripts/smoke.sh`). | Docker isn't available locally, so CI is where Postgres/Redis/worker paths are proven |
| D59 | 2026-12-09 | Outbound HTTP uses shared pooled `httpx.AsyncClient`s (`app/http.py`, one per timeout) instead of a client per call; ASR priming identifiers are cached per repo snapshot in process memory. | Snapshots are immutable per commit; keep-alive saves a TCP+TLS handshake on every AI/speech/GitHub call |
| D60 | 2026-12-09 | Stretch S1/S5: `/cohort` + `GET /cohort.csv` (instructor only). "Common gaps" = key points missed by ≥ 30% of the vivas that asked them (min 2), grouped by file basename (`*/eta.py`) or "Report". Seed adds 5 classmates with completed vivas of the sample project, built from per-question answer profiles (demo / strong / skipped) so scores spread 4–15. CSV cells starting with `= + - @` are prefixed with `'`. | Spec §9 screen; a one-student cohort would show nothing; student names are user input (CSV injection) |
| D61 | 2026-12-09 | Stretch S2 ownership = the student's share of the snapshot's recent commits (by GitHub username). Shown only to instructors (report banner, cohort column) as "Context for your examiner: N% of recent commits"; 0% → "Worth a closer look: not among the repo's recent committers". No username → nothing shown. | Spec 09: never present ownership as plagiarism; commit counts are already fetched |
| D62 | 2026-12-09 | Stretch S3 Hinglish: `vivas.language` (`en`/`hinglish`, migration 0003, kept on retake). Hinglish ASR order is Sarvam (`mode=codemix`) → Whisper with auto-detect → mock; the assess prompt gains a Hinglish paragraph only when set (English prompts, and their replay hashes, are unchanged). Questions/feedback stay English. Local SQLite dev DBs get new columns via `create_all` + ADD COLUMN. | Achievable without new deps; real-provider behaviour needs a Sarvam key to verify |
| D63 | 2026-12-09 | Stretch S4 code pointer: in the report, compound identifiers (snake_case/camelCase) from the cited code that appear in the student's answers — spoken spaced ("assign token") or joined ("eventsource") — are listed and their lines highlighted (colour + bold line number). Single words never count. The live in-room pointer / practice walkthrough is not built. | Deterministic, testable, no AI call; single words like "token" would match everything |
| D64 | 2026-12-10 | `AI_PROVIDER=mock` / `SPEECH_PROVIDER=mock` mean **offline**: fallbacks only back up a real provider, and answer transcription ignores its provider list in mock mode. Replays still apply. Playwright's API server blanks all keys. `make record` reuses the seeded sample plan (`ai_replay_tasks`). | With a Groq key in `.env`, "mock" mode silently called Groq/Whisper (Whisper invents text for silence), so demos and E2E depended on outside services |
| D65 | 2026-12-10 | The room's `ask()` returns once the question is on screen; speech → countdown → auto-record continue in the background, and skip/finish clear the speech handle so a cancelled voice can't start a stale countdown. | `busy` lasted until the next question finished being read aloud, so Skip / Space / the mic were ignored for its whole duration (invisible with instant browser speech, obvious with recorded audio) |
| D66 | 2026-12-10 | `gateway.complete(smaller=…)`: when a provider answers 413 (request too large), the same provider is retried once with a trimmed prompt. Planning passes ~8 passages cut to 25 lines (≤7k chars) and a 1.5k-char project map (~3.2k tokens + 4,096 output < Groq free tier's 8k). | Groq 413 on planning made real-repo vivas fall to the mock planner whenever Gemini was down |
| D67 | 2026-12-10 | S4 practice walkthrough = live code pointer: in practice mode, once the hint is opened, the cited code stays below the question and lines light up as the student names compound identifiers (live speech or typed draft). `mentionedLines()` in `code-view.tsx` mirrors `pointer.mentioned()`. | Smallest version of "practice walkthrough" that reuses the hint code and the S4 matching rule |
| D68 | 2026-12-13 | Instructor review: `questions.override_score` (0–4) + `override_note` (migration 0004). `PUT /vivas/{id}/questions/{qid}/override` (instructor, completed vivas, main questions that were asked) requires a reason, stores the mark, recomputes criteria/total/band/revision items via `services.rescore`, writes `audit_log` (`question.override`, before/after). `score=null` clears it. The report shows the adjustment and the examiner's original mark to both roles. | Every comparable tool keeps a human in charge of the grade (CoralTalk, viva simulator, NYU audit); code-scored marks can still be wrong when ASR mishears |
| D69 | 2026-12-13 | Hinglish ASR uses Sarvam `mode=translit` (was `codemix`). | Live check: `codemix` returned the whole answer in Devanagari ("असाइन टोकन"), so no quote could match an English key point; `translit` returns "assign token function mein…" |
| D70 | 2026-12-13 | One question per turn: a planned question with more than one `?` is rejected (template fallback if the retry fails); a follow-up with several is cut after the first `?`. | NYU voice-exam study: stacked questions overload spoken answers; a turn validator cut them from 31% to 11% |
| D71 | 2026-12-13 | Room pacing: **Repeat question** (`R`, keeps a typed draft, not while recording) and **I need a moment** (stops the 3-2-1 auto-record; the student starts recording). The clock keeps running. Quick viva gets a visible link on New viva. | NYU: short silence timeouts and repeat requests were the main student complaints; quick viva was unreachable except from another quick viva |
| D72 | 2026-12-13 | D13 implemented: when ffmpeg has converted an answer to 16 kHz WAV, `speech.wav_chunks` splits anything over 29 s into 25 s pieces (stdlib `wave`), Sarvam transcribes them concurrently and the texts are joined. Non-WAV input (no ffmpeg) is sent whole. | Live check: Sarvam returns 400 "Audio duration exceeds the maximum limit of 30 seconds", and answers may run to 90 s — long answers silently fell to Groq or became "no answer" |
| D73 | 2026-12-13 | `AppShell` always renders `{children}`: while the user loads (and during prerender) the sidebar/header show skeletons for the nav and user, and only a confirmed 401 swaps the page for a skeleton during the login redirect. The vivas list shows a neutral "Vivas" heading and no New viva button until the role is known. | Next 16.5 dev Insight "segment dropped from rendering": the shell returned a skeleton instead of the page during prerender, so every app page was missing from the static shell (and flashed a bare skeleton on load) |
| D74 | 2026-12-13 | Colour themes: **Peacock** (default — ink on warm paper, peacock teal + marigold), **Chalkboard** (slate green + chalk yellow), **Inkwell** (ivory, oxblood, gold), **Phosphor** (terminal amber + green), **Classic** (the original indigo). Each has light and dark tokens in `globals.css`, generated from values checked for WCAG AA (text ≥ 4.5:1, UI and large text ≥ 3:1); axe clean on 6 key pages × 5 themes × 2 modes. Picker (palette button in every header) sets `vv-theme` + `vv-mode` (System/Light/Dark) in localStorage; an inline `<head>` script applies `data-theme` and the `.dark` class before first paint. New tokens `--primary-text` (accent-coloured text) and `--brand-hue` (heatmap, shadows); shiki renders both code palettes at once. | User: the black + neon-purple scheme looked generic. Peacock as default: paper-and-ink reads like an exam script, the peacock/marigold pair is rooted in the Indian campus context, and it stays calm in both modes. Fixes a latent bug: `dark:` utilities needed a `.dark` class nothing set, so dark-mode badge text used light-mode colours |
