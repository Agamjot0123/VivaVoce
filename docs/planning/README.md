# VivaVoce — Project Planning Pack

> "A viva examiner that has actually read your code."

This folder holds the full understanding and build plan for **VivaVoce**. It is based on
`Build Spec 3 — VivaVoce.pdf` and the foundation it builds on, `Build Spec 0 — Hackstarter Foundation.pdf`
(both in `/home/agam/projects/Projects/`).

**Spec rule that governs everything:** VivaVoce follows Spec 0 unless Spec 3 says otherwise. Names
(tables, columns, endpoints, events, components) are contracts. Any change goes in `DECISIONS.md`
(date, what changed, why).

## How to read this pack

| # | File | What it answers |
|---|------|-----------------|
| 01 | [01-product-overview.md](01-product-overview.md) | What VivaVoce is, who uses it, the fixed viva rules, what the AI does and what code decides |
| 02 | [02-architecture.md](02-architecture.md) | System diagram, stack, services, the full repo tree with every VivaVoce file |
| 03 | [03-screens-and-ux.md](03-screens-and-ux.md) | Every route and screen, component by component, plus the viva-room state machine |
| 04 | [04-data-and-api.md](04-data-and-api.md) | Migration `0002_vivas`, every endpoint, schemas, SSE events, authorization |
| 05 | [05-domain-logic-and-ai.md](05-domain-logic-and-ai.md) | Repo ingestion, symbols, passages, question planning, ASR, assessment, quote verification, scoring, clock, prompts |
| 06 | [06-pipelines-and-flows.md](06-pipelines-and-flows.md) | The three background jobs step by step, end-to-end sequence flows, audio pipeline, replay/caching |
| 07 | [07-seed-tests-quality.md](07-seed-tests-quality.md) | Demo repo, seeded sessions, fixtures, every test, acceptance criteria, quality gates |
| 08 | [08-build-plan-levels.md](08-build-plan-levels.md) | **The project creation plan, Level 0 → Level 10** (no timelines), with exit checks |
| 09 | [09-gaps-risks-decisions.md](09-gaps-risks-decisions.md) | Gaps and risks — all resolved in `/DECISIONS.md` |
| 10 | [10-master-checklist.md](10-master-checklist.md) | One tickable checklist for the whole build |

## One-paragraph summary

A final-year engineering student uploads their project report (PDF) and pastes a public GitHub URL.
VivaVoce fetches the repo at a fixed commit, reads up to 40 files / 300 KB, extracts functions,
classes and routes with regexes, splits the report into sections, and asks an LLM to plan **8
questions** (2 each of Design, Walkthrough, Trade-off, Failure mode), each tied to specific lines of
code or a report page and carrying 2–4 "key points". The examiner voice (Sarvam TTS) asks each
question; the student answers out loud (max 90 s). Server-side ASR (Groq Whisper, primed with the
project's identifiers) transcribes; the LLM judges each key point **with a verbatim quote**, and
**code** checks that the quote really exists in the transcript (rapidfuzz ≥ 85). A vague answer gets
exactly one follow-up. After 7 minutes, deterministic code computes a 0–16 practice score, a band,
per-criterion reasons and 3 revision items that link to exact lines on GitHub. Instructors can open
any student's report.

## Roles used throughout

- **A** — frontend & demo
- **B** — backend & AI
- **C** — product, data & pitch
