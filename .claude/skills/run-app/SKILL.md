---
name: run-app
description: Start, seed, screenshot and stop the VivaVoce app locally (FastAPI on :8000, Next.js on :3000). Use when asked to run the app, see a change in the browser, take screenshots, or when servers must be started for manual checks.
---

# Run VivaVoce locally (no Docker needed)

Scratch logs go in the session scratchpad, not the repo.

## Start
```bash
# API: seed is idempotent (demo users, sample project, VIVA-DEMO-01)
cd apps/api && .venv/bin/python -m scripts.seed > /dev/null && .venv/bin/uvicorn app.main:app --port 8000
# Web (production build; rebuild after every frontend change — `next start` serves the old build)
cd apps/web && npm run build && npm run start -- -p 3000
```
Run both with `run_in_background`. Wait until ready:
`until curl -sf localhost:8000/healthz && curl -sf localhost:3000 >/dev/null; do sleep 1; done`

`npm run dev` (Turbopack, hot reload) is fine for UI iteration, but tests and screenshots use the build.

## Use
- Demo logins (password `demo1234`): student `arjun@demo.vivavoce.app`, instructor `lakshmi.iyer@demo.vivavoce.app`;
  the login page also has one-click demo buttons.
- Seeded report: `/vivas/VIVA-DEMO-01/report` (10/16). "Use the sample project" on `/vivas/new` runs a full prep offline.
- The browser reaches the API only through the `/api/*` rewrite (same origin) — don't call :8000 from client code.
- Screenshots: a small Playwright script importing
  `apps/web/node_modules/@playwright/test/index.mjs` by absolute path, viewport 1440×900, then Read the PNGs.

## Stop
Find PIDs first, then kill them by PID:
```bash
pgrep -af "uvicorn app.main|next-server|next start" | grep -v pgrep
kill <pids>
```
Never `pkill -f "next start"` — the pattern matches the shell running the command and kills it.
