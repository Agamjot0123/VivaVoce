# 06 · Pipelines, Jobs and End-to-End Flows (owner: B)

All three tasks live in `app/pipelines/viva.py`, are registered in `app/worker.py` (arq: `max_jobs=4`,
`job_timeout=300`, `max_tries=2`), and use the Spec 0 task wrapper (sets `jobs.status`, timestamps,
emits a `failed` event with the error title on exception). Every step calls
`emit(job_id, step, label, status, detail)` → `job_events` row + Redis `job:<id>` publish.

---

## 1. `prepare_viva(job_id, viva_id)`

| # | Step / label | Work | Failure handling |
|---|---|---|---|
| 1 | `fetch_repo` "Fetching repository" | repo.py steps 1–3; use cache file if present | 404 → viva `failed` "We couldn't open that repository. Is it public?"; GitHub 403 rate limit → cache if exists, else `failed` "GitHub is busy, try again in a few minutes" |
| 2 | `read_files` "Reading {n} files" | repo.py steps 4–6; symbols | Individual file fetch errors skipped (warning event) |
| 3 | `read_report` "Reading your report ({p} pages)" | OCR/PDF text; detect sections; index chunks | No report (quick viva) → skip |
| 4 | `map` "Mapping your project" | project map + candidate passages; injection strip | < 4 code candidates → `failed` "We need a bit more code to ask good questions (at least 4 functions or classes)." |
| 5 | `plan` "Planning 8 questions" | `plan_questions` → validate → insert 8 `questions` (quick: `quick_question`, 1 question) | Validation fails twice → deterministic fallback templates |
| 6 | `voice` "Recording the examiner's voice" | TTS for all questions, parallel, max 4 concurrent; store as `question_audio` documents | TTS failure → leave `audio_document_id` null; client falls back to `speechSynthesis` |

End: viva status → `ready`; `last_job_id` set. Targets: replay < 8 s; live < 60 s for a 40-file repo.
`detail` on events carries counts (`files`, `pages`, `candidates`) and `ms` for `<AgentTrace>`.

---

## 2. `assess_answer(job_id, question_id, answer_id)`

```
transcribe ─▶ assess ─▶ next
```

1. **transcribe** "Listening to your answer": ffmpeg → 16 kHz mono WAV → Groq Whisper (identifier prompt) → Sarvam → mock. Store `transcript`, `duration_ms`, `asr_provider`. Typed → skip (emit done immediately).
2. **assess** "Checking your answer against the code":
   - no_answer rule (< 8 words or < 5 s) → classification `no_answer`, score 0, no LLM.
   - else `assess_answer` prompt with question, `source_quote`, key points, (previous answer if follow-up), transcript.
   - verify quotes; apply guards; compute (provisional) score; store `covered`, `classification`, `score`, `feedback`.
3. **next** "Preparing the next question":
   - If follow-up policy says yes → insert follow-up `questions` row (`parent_id`, same `ordinal`, same category/source, key points = parent's), TTS synchronously (~1–2 s), mark it `asked`.
   - Else → next `pending` main question by ordinal → mark `asked`.
   - If clock is out → mark all remaining `pending` → `not_asked`; `next = null`.
   - If no questions left → `next = null`.
   - Final event detail: `{next: QuestionOut | null, assessment: AssessmentOut}`.

While running: Redis `viva:{id}:assessing = 1` so ticks don't consume viva time.
Target: ≤ 6 s live, ≤ 2 s replay from stop to next question audio (excluding the filler clip).
Idempotency: if retried (`max_tries=2`), skip creating a second follow-up if one already exists for the parent.

---

## 3. `score_viva(job_id, viva_id)`

1. **score** "Scoring 8 answers" — recompute every question score deterministically from stored answers (union with follow-ups, caps), criterion scores, total, band, criterion reasons.
2. **revise** "Choosing what to revise" — 3 revision items with GitHub blob URLs at `commit_sha`.
3. **pdf** "Preparing your report" — render `templates/viva_report.html` with WeasyPrint (same layout as the report page); store/cache the PDF.
4. viva status → `completed`, `ended_at` set.

Re-scoring the same stored answers must produce identical numbers (acceptance criterion).

---

## 4. Quick viva (judge demo) — §7.4

```
POST /vivas/quick {repo_url}
  → viva(is_quick=true, mode=exam, no report) + prepare_viva:
      fetch_repo → read_files → (skip read_report) → map → plan (quick_question, 1 walkthrough
      from 10 best code passages) → voice
  → room in one-question mode → answer → assess_answer
  → QuickResultCard: "Here's what an examiner would have looked for" (key points ticked/unticked + quotes + feedback)
No score. Not persisted beyond the session; /demo/reset deletes quick vivas.
Offline fallback: 3 pre-cached public repos ("Try one of these instead").
```

---

## 5. End-to-end sequence — full viva

```
Student            Web (Next.js)                 API (FastAPI)                 Worker (arq)           External
  │ paste URL ─────▶ GET /repos/preview ─────────▶ GitHub repo+languages ─────────────────────────────▶ GitHub
  │ drop PDF ──────▶ POST /documents (report) ───▶ store file, sha256, page count
  │ Prepare ───────▶ POST /vivas ────────────────▶ insert viva(preparing), job ─▶ enqueue prepare_viva
  │                  /vivas/[id]?job= ◀── 202
  │                  SSE /jobs/{job}/events ◀──── replay + live events ◀──────── fetch, read, ocr, map,
  │                                                                             plan (LLM), voice (TTS) ─▶ Gemini, Sarvam
  │                  GET /vivas/{id} → cards
  │ mic check, Start ▶ POST /vivas/{id}/start ───▶ status in_progress, Q1 asked, started_at
  │                  ◀── {clock 420, question Q1}
  │ hears Q1 ◀────── GET /questions/{Q1}/audio (MP3) → orb + word sync → 3-2-1
  │ speaks ────────▶ MediaRecorder (webm/opus, 1 s chunks) ; interim Web Speech text
  │ stops ─────────▶ filler clip ; POST /answer (multipart) ▶ answer row, doc ─▶ enqueue assess_answer
  │                  SSE: transcribe → assess → next ◀────────────────────────── ffmpeg, ASR, LLM, verify ─▶ Groq/Gemini
  │                  final: {assessment, next}
  │                  every 10 s POST /tick ──────▶ clock math
  │ … repeat (follow-ups when vague) …
  │ last answer / clock 0 / End ▶ POST /end ─────▶ status scoring ─▶ enqueue score_viva
  │                  SSE: score → revise → pdf ◀──────────────────────────────── deterministic scoring, WeasyPrint
  │                  → /vivas/[id]/report ─▶ GET /report ─▶ ReportOut
```

---

## 6. Audio pipeline details (§7.5)

| Stage | Detail |
|---|---|
| Capture | `MediaRecorder` `mimeType: 'audio/webm;codecs=opus'` (Safari: `audio/mp4`), 48 kHz mono, `timeslice` 1 s; upload one Blob on stop |
| Limits | 90 s auto-stop; ≤ 3 MB upload (reject 413) |
| Server | Save as `answer_audio` document; ffmpeg → 16 kHz mono WAV; ASR |
| Question audio | MP3 from Sarvam `bulbul:v3`, text split into ≤ 450-char sentences then concatenated; served by `GET /questions/{qid}/audio` |
| Playback | `HTMLAudioElement` → `MediaElementSourceNode` → `AnalyserNode` (orb amplitude) → destination; word timing from `audio.duration` |
| Fallback | Missing MP3 → `speechSynthesis` with `en-IN` voice; word sync via `boundary` events or the same duration estimate |
| Fillers | `public/audio/{okay,right,i-see}.mp3`, rotating; recorded in the chosen TTS voice |
| Interim text | Web Speech API where available (Chrome); never used for scoring |

---

## 7. Replay and caching (zero-network demo)

| Thing | Key | Location |
|---|---|---|
| LLM outputs | `sha256(task+version+prompt+images+schema)` | `seed/replay/<hash>.json` |
| ASR transcripts | sha256 of audio bytes | `seed/replay/<hash>.json` |
| TTS MP3s | sha256 of text (+voice) | `seed/replay/` (or mock fixtures) |
| GitHub snapshot | `{o}__{r}__{sha}` | `seed/cache/github/*.json` |
| Quick-viva fallbacks | 3 popular small public repos | `seed/cache/github/` + their replay files |

`make record` (extended for VivaVoce): prepare (sample) → the 10 scripted answers → score, plus quick viva
on the 3 chosen repos. Commit everything. `make demo` then reproduces byte-identical outputs offline.

Important: replay keys depend on exact prompt input, so the sample session's snapshot (commit SHA) and
recorded audio must never change after recording.
