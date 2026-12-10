---
name: vivavoce-conventions
description: VivaVoce coding conventions and project rules (spec precedence, architecture, frontend patterns, accessibility, logging decisions). Use before writing or reviewing any VivaVoce code, adding a feature, or making a design decision.
---

# VivaVoce conventions

## Sources of truth
- Spec precedence: **Spec 3 (VivaVoce) > Spec 0 (Hackstarter)**; where both are silent pick the simplest
  thing that works on this machine and in the demo. Plans live in `docs/planning/`.
- Every deviation or clarification → a new row in `DECISIONS.md` (next free `Dxx`, date, decision, why).
- Every working session → an entry in `LOG.md` (what was built, what broke, test counts). Keep the
  checklist in `docs/planning/10-master-checklist.md` ticked.
- Never commit unless the user asks.

## Write less code
- Prefer the smallest change that satisfies the spec. Reuse existing helpers before adding new ones
  (`lib/api/hooks.ts`, `components/ui`, `components/patterns`, `app/domain/viva/*`).
- No new dependency when the platform or an existing one does it (CSS scroll timelines, native `<dialog>`,
  motion, httpx). New deps need a DECISIONS row.
- No speculative options, wrappers or abstractions "for later". Delete dead code instead of commenting it out.
- Comments explain *why*, not what.

## Backend (apps/api)
- FastAPI + SQLAlchemy async. Portable types (`JSONType`, `BigIntPK`) — must run on SQLite (dev/tests)
  **and** Postgres (Docker/prod). Schema changes = Alembic autogenerate + check upgrade/downgrade (D44).
- Long work runs as a job (`@task` in `app/pipelines`, `enqueue()` after commit, `emit()` progress) —
  same code for in-process and arq.
- Errors are `AppError` problem+json. AI calls go through `app/ai/gateway.complete()` (replay, budget,
  fallbacks, mock). Scores are decided by code (`domain/viva/scoring.py`, `verify.py`), never by the LLM.
- Exam mode must never leak key points or hints to the browser (D28).
- Tests: `tests/domain` for pure logic, `tests/api` for flows. A bug fix gets a regression test.

## Frontend (apps/web)
- Next 16.5 App Router with `cacheComponents`: `page.tsx` is a thin server component wrapping a client
  view in `<Suspense>` (and `<PageTransition>`); data via React Query hooks in `lib/api/hooks.ts`.
- Read Next docs in `node_modules/next/dist/docs/` before using an unfamiliar API (see `apps/web/AGENTS.md`).
- Respect the React Compiler lint (`set-state-in-effect`): derive state, use event/observer callbacks —
  don't disable the rule.
- Motion is progressive: CSS scroll-driven animations inside `@supports` + `prefers-reduced-motion:
  no-preference`; content is never hidden without the animation (see `docs/frontend-techniques.md`).
- Accessibility is a gate: WCAG AA contrast (dim with colour, never `opacity`), labelled controls,
  keyboard reachable, axe clean in Playwright.
- Regenerate API types after backend schema changes: `npm run gen:api`.

## Done means
Run the `verify` skill for the touched areas, then update LOG.md (and DECISIONS.md if a choice was made).
