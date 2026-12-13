# API reference

Base URL: `http://localhost:8000` (the web app proxies `/api/*` from `http://localhost:3000`).
Interactive docs with every schema and example: **<http://localhost:8000/docs>** (Swagger) and
`/openapi.json`. The web app's TypeScript types are generated from it (`make openapi`).

**Auth**: a JWT in an HttpOnly cookie, set by `login` or `demo`. **Errors**: `application/problem+json`
with `title`, `detail`, `code`, `status`, `request_id` and, for 422, `errors[]` per field.
A viva can be addressed by its UUID or its code (`VIVA-DEMO-01`). Another student's viva or job is `404`.

## Auth and health
| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/healthz` | anyone | DB, Redis, providers, demo mode, version |
| POST | `/api/v1/auth/login` | anyone | `{email, password}` → user + cookie |
| POST | `/api/v1/auth/demo` | demo mode | `{role: "student"\|"instructor"}` → demo user + cookie |
| POST | `/api/v1/auth/logout` | signed in | clear the cookie |
| GET | `/api/v1/auth/me` | signed in | current user (`is_demo` says whether it's a shared demo account) |
| POST | `/api/v1/auth/password` | signed in, not demo | `{current, new}` (new ≥ 8 chars) → 204; wrong current → 401 |
| GET | `/api/v1/people` | instructor | every account |
| POST | `/api/v1/people` | instructor, not demo | `{email, name, role, password}` → 201 created / 200 updated (same email = new password; not another instructor's account) |

Ten wrong passwords for one email within 15 minutes → `429 auth.too_many_attempts` for 15 minutes.

## Documents and jobs
| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/documents` | upload a report PDF (multipart, ≤ 15 MB) |
| GET | `/api/v1/documents/{id}` · `/file` | metadata · the file (owner or instructor; supports `Range`) |
| GET | `/api/v1/jobs/{id}` | job status |
| GET | `/api/v1/jobs/{id}/events` | **SSE**: past events, then live ones until the job ends |

## Repos and vivas
| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/api/v1/repos/preview?url=` | signed in | repo description, stars, languages (validates the URL) |
| GET | `/api/v1/repos/cached` | signed in | pre-cached repos (sample, quick-viva fallbacks) |
| POST | `/api/v1/vivas` | student | `{repo_url, report_document_id, mode, github_username?, language?}` → `202 {viva_id, job_id}` (prepare) |
| POST | `/api/v1/vivas/quick` | signed in | `{repo_url}` → one-question viva |
| POST | `/api/v1/vivas/sample-report` | student | a copy of the sample report + its repo URL |
| POST | `/api/v1/vivas/{id}/retake` | student | new viva on the same repo and report (`mode`, default practice) |
| GET | `/api/v1/vivas` | signed in | own vivas (student) or all (instructor) |
| GET | `/api/v1/vivas/{id}` | owner / instructor | status, clock, current question, topics (practice) |
| POST | `/api/v1/vivas/{id}/start` | owner | start the clock → first question |
| POST | `/api/v1/vivas/{id}/tick` | owner | `{seconds_used}` (capped at 15) → seconds left |
| POST | `/api/v1/vivas/{id}/questions/{qid}/answer` | owner | multipart `audio` (+ `duration_ms`, `browser_transcript`) or JSON `{text}` → `202 {job_id}`; `409` if not the current question or already assessing |
| POST | `/api/v1/vivas/{id}/questions/{qid}/skip` | owner | skip → next question |
| POST | `/api/v1/vivas/{id}/end` | owner | finish → `202 {job_id}` (scoring) |
| GET | `/api/v1/questions/{qid}/audio` | owner / instructor | the examiner's recorded question |

## Reports and review
| Method | Path | Who | Purpose |
|---|---|---|---|
| GET | `/api/v1/vivas/{id}/report` | owner / instructor | full report (completed vivas) |
| GET | `/api/v1/vivas/{id}/report.pdf` | owner / instructor | PDF (WeasyPrint); `503` if not installed |
| GET | `/api/v1/vivas/{id}/report.html` | owner / instructor | printable HTML |
| PUT | `/api/v1/vivas/{id}/questions/{qid}/override` | instructor | `{score: 0–4 \| null, note}` — adjust a mark (reason required) or clear it; returns the recomputed report |
| GET | `/api/v1/cohort` | instructor | stats, criterion heatmap rows, common gaps |
| GET | `/api/v1/cohort.csv` | instructor | gradebook export |
| POST | `/api/v1/demo/reset` | demo mode | restore the seeded demo data |

## Example: a typed viva with curl
```bash
B=http://localhost:3000; J=/tmp/jar
curl -s -c $J -H 'content-type: application/json' -d '{"role":"student"}' $B/api/v1/auth/demo
S=$(curl -s -b $J -X POST $B/api/v1/vivas/sample-report)        # {report_document_id, repo_url}
# POST /vivas with those fields → watch /jobs/{job_id}/events → POST /start → answer each question → POST /end
```
`scripts/smoke.sh` runs this whole flow and is the executable reference.
