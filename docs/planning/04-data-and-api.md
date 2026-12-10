# 04 · Data Model and API (owner: B)

## 1. Core tables reused from Spec 0 (`0001_core.py`)

`users` (role `student` | `instructor`), `documents`, `chunks`, `jobs`, `job_events`, `audit_log`, `ai_calls`.

Documents used by VivaVoce (`parent_type='viva'`):

| `kind` | What | Parent |
|---|---|---|
| `report` | Student's project report PDF | viva |
| `answer_audio` | Recorded answer (webm/opus or mp4) | viva (answer referenced from `answers.audio_document_id`) |
| `question_audio` | TTS MP3 of a question | viva (referenced from `questions.audio_document_id`) |

Job kinds: `prepare_viva`, `assess_answer`, `score_viva`.

## 2. Migration `0002_vivas.py` (verbatim from Spec 3 §3)

```sql
CREATE TABLE repo_snapshots (
  id VARCHAR(36) PRIMARY KEY,
  owner VARCHAR(100) NOT NULL, name VARCHAR(100) NOT NULL,
  default_branch VARCHAR(100) NOT NULL,
  commit_sha CHAR(40) NOT NULL,
  description TEXT, stars INTEGER,
  languages JSONB NOT NULL DEFAULT '{}',      -- {"Python": 61234, "TypeScript": 40211}
  commit_count INTEGER,                        -- last 100 commits fetched
  contributors JSONB NOT NULL DEFAULT '[]',    -- [{login, commits}] from last 100 commits
  files_read INTEGER NOT NULL DEFAULT 0,
  bytes_read INTEGER NOT NULL DEFAULT 0,
  fetched_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (owner, name, commit_sha)
);

CREATE TABLE repo_files (
  id VARCHAR(36) PRIMARY KEY,
  snapshot_id VARCHAR(36) NOT NULL REFERENCES repo_snapshots(id) ON DELETE CASCADE,
  path TEXT NOT NULL,
  language VARCHAR(32),
  bytes INTEGER NOT NULL,
  line_count INTEGER NOT NULL,
  content TEXT NOT NULL,                       -- raw text (≤ 60 KB per file)
  symbols JSONB NOT NULL DEFAULT '[]',         -- [{kind:'function'|'class'|'route', name, start, end}]
  priority SMALLINT NOT NULL                   -- selection rank (§5.1)
);

CREATE TABLE vivas (
  id VARCHAR(36) PRIMARY KEY,
  code VARCHAR(16) UNIQUE NOT NULL,            -- 'VIVA-' + 6 chars, or 'VIVA-DEMO-01'
  student_id VARCHAR(36) NOT NULL REFERENCES users(id),
  mode VARCHAR(8) NOT NULL,                    -- 'exam'|'practice'
  status VARCHAR(16) NOT NULL DEFAULT 'preparing', -- preparing|ready|in_progress|scoring|completed|failed
  repo_url TEXT NOT NULL,
  github_username VARCHAR(39),
  snapshot_id VARCHAR(36) REFERENCES repo_snapshots(id),
  report_document_id VARCHAR(36) REFERENCES documents(id),
  report_sections JSONB NOT NULL DEFAULT '[]', -- [{title, page}]
  started_at TIMESTAMPTZ, ended_at TIMESTAMPTZ,
  clock_seconds_used INTEGER NOT NULL DEFAULT 0,
  total_score SMALLINT,                        -- 0..16
  band VARCHAR(16),
  criterion_scores JSONB,                      -- {design, walkthrough, tradeoff, failure: 0..4 float}
  revision_items JSONB,                        -- [{title, why, path, start, end, url}]
  last_job_id VARCHAR(36) REFERENCES jobs(id),
  is_quick BOOLEAN NOT NULL DEFAULT false,     -- one-question demo viva
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE questions (
  id VARCHAR(36) PRIMARY KEY,
  viva_id VARCHAR(36) NOT NULL REFERENCES vivas(id) ON DELETE CASCADE,
  ordinal SMALLINT NOT NULL,                   -- 1..8 for main; follow-ups use parent's ordinal
  parent_id VARCHAR(36) REFERENCES questions(id), -- set for follow-ups
  category VARCHAR(12) NOT NULL,               -- design|walkthrough|tradeoff|failure
  text TEXT NOT NULL,
  source_kind VARCHAR(8) NOT NULL,             -- 'code'|'report'
  source_path TEXT, source_start INTEGER, source_end INTEGER,
  source_page INTEGER,
  source_quote TEXT NOT NULL,                  -- the cited lines/passage verbatim
  key_points JSONB NOT NULL,                   -- [{id:'k1', text, weight:1}] 2..4 items
  hint TEXT,
  audio_document_id VARCHAR(36) REFERENCES documents(id),
  status VARCHAR(12) NOT NULL DEFAULT 'pending', -- pending|asked|answered|skipped|not_asked
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE answers (
  id VARCHAR(36) PRIMARY KEY,
  question_id VARCHAR(36) NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
  audio_document_id VARCHAR(36) REFERENCES documents(id),
  typed BOOLEAN NOT NULL DEFAULT false,
  transcript TEXT,
  duration_ms INTEGER,
  asr_provider VARCHAR(16),
  classification VARCHAR(10),                  -- specific|vague|wrong|no_answer|skipped
  covered JSONB NOT NULL DEFAULT '[]',         -- [{key_point_id, covered, quote, quote_verified}]
  score SMALLINT,                              -- 0..4
  feedback TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Proposed additions (record in DECISIONS.md, see 09): indexes `ix_questions_viva (viva_id, ordinal)`,
`ix_answers_question (question_id)`, `ix_vivas_student (student_id, created_at)`, `ix_repo_files_snapshot (snapshot_id, priority)`.

### Entity relationships

```
users 1─* vivas *─1 repo_snapshots 1─* repo_files
vivas 1─* questions (main: parent_id NULL, ordinal 1..8; follow-up: parent_id → main, same ordinal)
questions 1─* answers (normally 1)
vivas ─ report_document_id → documents(kind=report)
questions ─ audio_document_id → documents(kind=question_audio)
answers ─ audio_document_id → documents(kind=answer_audio)
vivas ─ last_job_id → jobs
```

### Status lifecycles

```
viva:      preparing ─(prepare_viva ok)→ ready ─(/start)→ in_progress ─(/end or clock out)→ scoring ─(score_viva ok)→ completed
           preparing ─(failure)→ failed
question:  pending ─(becomes current)→ asked ─(answer posted)→ answered
                                         └─(/skip)→ skipped
           pending ─(clock out / end)→ not_asked
```

## 3. Endpoints (under `/api/v1`)

| Method & path | Auth | Body | Response | Errors |
|---|---|---|---|---|
| `GET /repos/preview?url=` | any | — | `{owner, name, description, stars, default_branch, languages}` | 404 `repo.not_found` (also private); 429 `repo.rate_limited` |
| `POST /vivas` | student | `{repo_url, github_username?, report_document_id, mode}` | 202 `{viva_id, job_id}` — starts `prepare_viva` | 422 |
| `POST /vivas/quick` | any logged-in (demo) | `{repo_url}` | 202 `{viva_id, job_id}` — one Walkthrough question, no report, no score | as above |
| `GET /vivas` | both | — | `VivaSummary[]` (student: own; instructor: all) | — |
| `GET /vivas/{id}` | owner / instructor | — | `VivaDetail` (prep card data; questions only in practice mode or after completion) | 404 |
| `POST /vivas/{id}/start` | owner | — | `{clock_seconds_left: 420, question: QuestionOut}` | 409 unless `ready` |
| `POST /vivas/{id}/questions/{qid}/answer` | owner | multipart `audio` (webm/opus ≤ 3 MB) or JSON `{text}` | 202 `{job_id}`; SSE final event `detail.next = QuestionOut \| null`, `detail.assessment = AssessmentOut` | 409 if not current question |
| `POST /vivas/{id}/questions/{qid}/skip` | owner | — | `{next: QuestionOut \| null}` | — (409 if not current, recommended) |
| `POST /vivas/{id}/end` | owner | — | 202 `{job_id}` (starts `score_viva`) | — |
| `POST /vivas/{id}/tick` | owner | `{seconds_used}` | `{clock_seconds_left}` — server adds wall-clock since last tick, capped 15 s | — |
| `GET /vivas/{id}/report` | owner / instructor | — | `ReportOut` | 409 unless `completed` |
| `GET /vivas/{id}/report.pdf` | owner / instructor | — | PDF | — |
| `GET /questions/{qid}/audio` | owner / instructor | — | MP3 | — |
| `POST /demo/reset` | demo | — | 204 — restores VIVA-DEMO-01 + sample prepared session; deletes quick vivas | 403 outside demo |

Reused Spec 0 endpoints: `POST /auth/demo`, `GET /auth/me`, `POST /documents` (report upload; answer audio stored internally), `GET /documents/{id}/file` (answer audio playback), `GET /jobs/{id}`, `GET /jobs/{id}/events` (SSE).

### Authorization rules
- Student can only access their own vivas; **another student gets 404** (not 403) — tested in §9.2.
- Instructor can read any viva/report/audio; cannot start/answer.
- `{id}` path param: accept UUID or viva `code` (needed for `/vivas/VIVA-DEMO-01/report`).

## 4. Schemas (`schemas/product.py`)

```python
class SourceOut(BaseModel):
    kind: Literal['code','report']; path: str | None; start: int | None; end: int | None
    page: int | None; label: str            # 'src/queue/service.py · L40–62' | 'Report · p.3'

class QuestionOut(BaseModel):
    id: str; ordinal: int; is_follow_up: bool
    category: Literal['design','walkthrough','tradeoff','failure']
    text: str; audio_url: str
    source: SourceOut
    hint: str | None                         # practice only
    clock_seconds_left: int

class CoveredOut(BaseModel):
    key_point_id: str; text: str; covered: bool; quote: str | None

class AssessmentOut(BaseModel):
    classification: Literal['specific','vague','wrong','no_answer','skipped']
    transcript: str
    covered: list[CoveredOut]
    score: int                               # 0..4 (provisional for vague-before-follow-up)
    will_follow_up: bool

class RevisionItem(BaseModel):
    title: str; why: str; url: str | None; path: str | None; start: int | None; end: int | None

class QuestionReport(BaseModel):
    question: QuestionOut-like fields; source: SourceOut; answer_audio_url: str | None
    transcript: str | None; covered: list[CoveredOut]; missed: list[CoveredOut]
    classification: str; score: int; feedback: str | None
    follow_up: 'QuestionReport | None'

class ReportOut(BaseModel):
    viva: VivaSummary; total_score: int; band: str
    criterion_scores: dict[str, float]; criterion_reasons: dict[str, str]
    questions: list[QuestionReport]; revision_items: list[RevisionItem]
    duration_seconds: int

class VivaSummary(BaseModel):
    id; code; mode; status; repo_url; owner; name; student_name; total_score; band; created_at; is_quick

class VivaDetail(VivaSummary):
    snapshot: {files_read, bytes_read, languages, commit_count, contributors, commit_sha, default_branch}
    report: {page_count, sections: [{title, page}]} | None
    questions: list[QuestionOut] | None      # practice or completed only
    last_job_id: str | None; error_message: str | None
```

Every Pydantic AI-output model declares one `json_schema_extra={"examples":[...]}` (Spec 0 mock requirement).

## 5. SSE events (labels are UI copy)

| Job | step → label |
|---|---|
| `prepare_viva` | `fetch_repo` "Fetching repository" · `read_files` "Reading {n} files" · `read_report` "Reading your report ({p} pages)" · `map` "Mapping your project" · `plan` "Planning 8 questions" · `voice` "Recording the examiner's voice" |
| `assess_answer` | `transcribe` "Listening to your answer" · `assess` "Checking your answer against the code" · `next` "Preparing the next question" (final event carries `next` and `assessment`) |
| `score_viva` | `score` "Scoring 8 answers" · `revise` "Choosing what to revise" · `pdf` "Preparing your report" |
| warnings | e.g. `read_files` warning "Removed suspicious text from {path}", skipped file fetch errors |

Event envelope (Spec 0): `{job_id, seq, step, label, status: started|progress|done|warning|failed, detail, at}`; stream sends `event: step`, ends with `event: end` `{status}`; heartbeat every 15 s; refresh replays history.

## 6. Error codes (problem+json)

| Code | Status | When |
|---|---|---|
| `repo.not_found` | 404 | GitHub 404 or private |
| `repo.rate_limited` | 429 | GitHub 403/429 rate limit with no cache |
| `app.invalid_input` | 422 | bad URL, mode, missing report |
| `domain.conflict` | 409 | start when not ready; answer to non-current question; report before completed |
| `doc.too_large` | 413 | report > 15 MB; audio > 3 MB (reuse code) |
| `auth.forbidden` | 403 | demo reset outside demo mode; wrong role |
| `provider.failed` | 502 | all AI providers failed (job-level → viva failed message) |
