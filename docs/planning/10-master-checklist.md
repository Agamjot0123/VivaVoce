# 10 · Master Checklist (matches levels in 08)

## L0 · Foundation
- [x] uv project, config, db (SQLite/Postgres), errors, logging, health
- [x] Auth: login, demo login, logout, me; JWT cookie; require_role
- [x] Documents upload / file download
- [x] Jobs + emit + SSE (replay then live); in-process runner
- [x] AI gateway (prompts, hash, replay, budget, providers, repair, ai_calls) + task mocks
- [x] Speech transcribe/synthesize; OCR text layer
- [x] Web app shell, tokens, login, API client, useJobEvents, AgentTrace, DocDrop, VoiceButton (toggle)

## L1 · Data layer
- [x] Models + migration 0002_vivas (+ D17 columns, D33 indexes)
- [x] Schemas with examples
- [x] Seed users

## L2 · Ingestion
- [x] repo.py, symbols.py
- [x] /repos/preview, POST /vivas, viva code
- [x] prepare_viva: fetch_repo, read_files, read_report
- [x] test_repo_filter, test_symbols

## L3 · Planning & voice
- [x] passages.py, plan.py, prompts
- [x] voice step + question audio endpoint
- [x] GET /vivas, GET /vivas/{id}
- [x] test_plan_validation, test_injection

## L4 · Voice loop
- [x] clock.py, /start, /tick
- [x] /answer, /skip, /end
- [x] verify.py, assess_answer prompt + job, follow-ups
- [x] test_verify, test_followup_policy, test_clock

## L5 · Scoring & report
- [x] scoring.py, score_viva, /report, /report.pdf, /demo/reset
- [x] test_scoring, tests/api/test_vivas.py

## L6 · Frontend screens
- [x] Landing, /vivas, /vivas/new, prep, room, report, PresenterBar

## L7 · Seed & demo content
- [x] Sample repo → cached snapshot; report PDF
- [x] Prepared sample session; VIVA-DEMO-01

## L8 · Hardening
- [x] Playwright demo path, axe, mobile, keyboard-only viva (`e2e/keyboard.spec.ts`), latency (`make latency`)
- [x] `make record` with real keys — 10 assessments (Groq) + 10 Sarvam voice clips recorded (2026-12-10)

## L9 · Docker, deploy, docs
- [x] Dockerfiles, compose (Postgres, Redis, API, arq worker, web), Makefile, CI, README, .env.example, smoke script

## L10 · Stretch
- [x] S1 cohort dashboard `/cohort` (stats, criterion heatmap, common gaps; 5 seeded classmates)
- [x] S2 ownership signal (commit share as "Context for your examiner" / "Worth a closer look", instructor only)
- [x] S3 Hinglish answers (option on New viva; Sarvam code-mix → Whisper auto-detect; prompt branch) — real-provider path needs `SARVAM_API_KEY` to verify
- [x] S4 code pointer (identifiers the student named are highlighted in the report's evidence code)
- [x] S4 practice walkthrough (after the hint, the cited code stays on screen and lights up lines as the student names identifiers)
- [x] S5 `GET /cohort.csv` (formula-safe cells)

## L11 · Post-research improvements (2026-12-13, see docs/related-work.md)
- [x] Instructor review: adjust a question's mark with a reason, audited, totals recomputed (D68)
- [x] Hinglish transcripts in Latin script (Sarvam translit, verified live) (D69)
- [x] One question per turn (D70)
- [x] Repeat question, "I need a moment", quick-viva link (D71)
- [x] WeasyPrint installed by `make setup` — PDF export works locally
- [x] Live provider check: Groq, Gemini, Sarvam TTS + STT; quick viva of a real public repo planned by Groq
- [x] Docs: student guide, instructor guide, architecture, API reference, troubleshooting, related work
- [x] ffmpeg installed; Sarvam answers over 30 s split into 25 s pieces (D72, verified live with a 50 s answer)
- [x] Instant-navigation insight fixed: app shell always renders the page (D73)
- [ ] Docker stack locally (Docker not installed; proven in CI)
