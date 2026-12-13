# Troubleshooting

| Problem | Fix |
|---|---|
| Double-clicking `VivaVoce On-Off.bat` does nothing visible | It runs minimised: look for the "VivaVoce server" window in the taskbar. First start takes ~20 s. Check from WSL with `scripts/site.sh status`. |
| `Port 3000/8000 already in use` | `scripts/site.sh off` frees both ports. Never use `pkill -f "next start"` from a shell — the pattern matches the shell itself. |
| Page loads but every action fails | The API isn't running: `curl localhost:8000/healthz`. Start both with `make dev` or the on/off file. |
| Demo buttons fail with "Demo login is off" | `DEMO_MODE=false` in `.env`. Use email + password (`demo1234`) or set it back to `true`. |
| No live transcript while speaking | Live speech recognition is Chrome/Edge only. Other browsers still record; the server transcribes when a speech key is set. Or **Type instead**. |
| "We couldn't hear that answer" | Microphone muted or wrong device: rerun the mic check on the prep page, or switch to typing. |
| Microphone blocked | Allow it in the browser's site settings for `localhost:3000`, then reload. |
| PDF button opens a print view | WeasyPrint isn't installed: `cd apps/api && uv sync --extra pdf` (`make setup` does this). |
| Questions look generic | No AI key, or the provider failed and the template fallback filled in. Check `/healthz` and the `ai_calls` table; set `GEMINI_API_KEY` or `GROQ_API_KEY`. |
| Gemini slow / 503 | Gemini is often overloaded; the gateway retries once and falls back to Groq. `AI_PROVIDER=groq` skips it. |
| Groq 413 on planning | Handled: the planner retries with a trimmed prompt (D66). |
| `repo.rate_limited` | GitHub allows 60 anonymous requests/hour. Set `GITHUB_TOKEN` (no scopes needed for public repos). |
| `repo.not_found` | The repo is private, misspelt, or empty. Only public repos are supported. |
| Report "couldn't read; using code only" | The PDF has no text layer (a scan). Export the report from Word/Docs/LaTeX as a PDF instead. |
| Hinglish answers marked as no answer | Needs `SARVAM_API_KEY` with `SPEECH_PROVIDER=sarvam` (transcribes in Latin script, D69), or `GROQ_API_KEY` (Whisper auto-detect). |
| Sarvam answers longer than 30 s | Sarvam takes ≤ 30 s clips; with `ffmpeg` installed answers are converted to WAV and sent in 25 s pieces (D72). Without ffmpeg, long answers fall back to Whisper (Groq). |
| Demo data messed up | Presenter bar `Shift+R` (`?demo=1`), `POST /api/v1/demo/reset`, or `make seed`. |
| Old SQLite DB after an update | `make seed` adds missing columns; or delete `apps/api/data/vivavoce.db` and run `make seed`. |
| Frontend change not showing | `next start` serves the last build: `npm run build` again, or use `make dev` (hot reload). |
| Node errors when started from Windows | The scripts load nvm's Node 24 explicitly; check `~/.nvm/nvm.sh` exists (`node -v` should print v24). |
