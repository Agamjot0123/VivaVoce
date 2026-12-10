# VivaVoce

A spoken viva examiner that has read the student's code: share a GitHub repo + report PDF → 8 spoken
questions pinned to file/line ranges → follow-ups when vague → code-scored report with quoted evidence.

## Layout
- `apps/api` — FastAPI + SQLAlchemy async (SQLite local / Postgres prod), Alembic, jobs + SSE, AI gateway
  with replay + deterministic mocks (works with no API keys). Domain logic: `app/domain/viva/`.
- `apps/web` — Next 16.5 (App Router, cacheComponents), React 19.3, Tailwind 4, React Query, motion.
  Browser → `/api/*` rewrite → FastAPI (same origin).
- `seed/` — sample project `campus-canteen-queue`, GitHub cache, report, replays (VIVA-DEMO-01 = 10/16).
- `docs/planning/` — specs digest + build levels; `docs/frontend-techniques.md` — motion/CSS layer.
- `DECISIONS.md` (Dxx log), `LOG.md` (session log) — update both as you work.

## Commands
- API: `cd apps/api && .venv/bin/python -m scripts.seed && .venv/bin/uvicorn app.main:app --port 8000`
- Web: `cd apps/web && npm run build && npm run start` (port 3000) · `npm run dev` for hot reload
- Checks: use the `verify` skill (ruff, pytest, tsc, eslint, build, Playwright — failures only).
- Run/screenshot/stop servers: `run-app` skill. Rules and patterns: `vivavoce-conventions` skill.

## Working rules
- Spec 3 (VivaVoce) beats Spec 0; choose what is achievable. Record deviations in DECISIONS.md.
- Don't commit unless asked. Keep command output short (`-q`, `| tail`), never paste full logs.
- Smallest change that works; reuse existing helpers; no new deps without a DECISIONS row.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- When graphify-out/graph.json exists, use the graph before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. For a precise structural lookup, run a terse `file:line` command — `graphify def NAME`, `graphify callers NAME` / `graphify callees NAME` (add `--depth 3` for callers of callers), `graphify chain FROM TO`, `graphify importers FILE`, `graphify tests NAME`, or `graphify outline FILE`; `callers` already cross-checks with rg, so do not grep again to confirm. Use `graphify query "<question>"` for a broad question about how a feature spans files. Read raw files only for the lines these commands point to. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
