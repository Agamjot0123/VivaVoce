---
name: verify
description: Run VivaVoce's quality gates (ruff, pytest, tsc, ESLint, next build, Playwright) and report only failures. Use after any code change, before saying work is done, or when asked to "check", "test" or "verify" the project.
---

# Verify VivaVoce

Run the gates for the part of the code that changed (all of them when unsure). Keep output short:
never paste full logs, only the failing lines.

## Backend (apps/api)
```bash
cd apps/api
.venv/bin/ruff check . -q
.venv/bin/python -m pytest -q 2>&1 | tail -5
```
On failure, rerun only the failing test with `-x -q --tb=short <path>::<name>`.

## Frontend (apps/web)
```bash
cd apps/web
npx eslint . 2>&1 | tail -20
npm run typecheck 2>&1 | tail -20
npm run build 2>&1 | grep -E "rror|✓ Compiled" 
```

## End-to-end (only after frontend or API-contract changes)
`npm run build` first — Playwright serves the production build. Playwright starts the API and web servers
itself unless something is already listening on :3000 / :8000.
```bash
cd apps/web && npx playwright test 2>&1 | tail -8
```
For an axe failure, rerun the single spec with `AXE_DEBUG=1` to print each node's contrast summary.

## Report
One line per gate: ✅ / ❌ plus the count (e.g. "pytest ✅ 69 passed"). For each ❌, the shortest excerpt
that shows the cause. Never claim a gate passed that you did not run.
