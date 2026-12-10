# 03 · Screens and UX (owner: A)

## 1. Route map

| Route | Screen | Roles |
|---|---|---|
| `/` | Landing | public |
| `/login` | Two demo buttons (+ email/password form) | public |
| `/vivas` | My vivas (student) / All vivas (instructor) | both |
| `/vivas/new` | Repo + report intake | student |
| `/vivas/[id]` | Prep: what we read + mode + mic check | student |
| `/vivas/[id]/room` | The viva room (main demo screen) | student |
| `/vivas/[id]/report` | Report card | student (own), instructor (all) |
| `/cohort` | Cohort dashboard (stretch S1) | instructor |

Sidebar items: **My vivas** (`GraduationCap`), **New viva** (`Plus`), **Cohort** (`Users`, instructor only).
App shell, topbar, `RoleSwitcher`, `PresenterBar` come from Spec 0 §5.3.

---

## 2. `/` Landing (Spec 0 §5.6 structure)

1. Hero: "VivaVoce", hero line + sub (01 §6), primary "Try the live demo" → `/login`, secondary "How it works".
2. `<ImpactStrip>` with the 3 metrics (01 §7); metric 1 footnote "our estimate".
3. How it works: 3 steps with icons — "Share your repo and report" · "Answer 8 questions out loud" · "See your evidence-backed score".
4. Built with: Gemini, Groq Whisper, Sarvam, etc.
5. Limitations panel (3 lines, 01 §6).
6. Footer: team, GitHub link, "Demo uses synthetic data".

## 3. `/login`

Buttons: "Continue as Arjun (student)", "Continue as Prof. Iyer (instructor)" → `POST /auth/demo {role}`.

## 4. `/vivas` — list

- Student: own vivas. Instructor: all.
- Row: viva code (`VIVA-XXXXXX`), repo `owner/name`, mode badge, status (icon + word), score `11 / 16` + band if completed, date (`relative()`).
- Click → `/vivas/[id]` if not completed, `/vivas/[id]/report` if completed.
- Empty state: "No vivas yet" + "Start a viva" button.

## 5. `/vivas/new` — intake (single card)

| Element | Behaviour |
|---|---|
| "GitHub repository URL" input | Regex `^https://github\.com/[\w.-]+/[\w.-]+/?$`; on blur → `GET /repos/preview?url=` → preview: name, description, stars, default branch, languages bar; or error "Repo not found or private" (404) / rate-limited (429) |
| "Your GitHub username (optional, for contribution stats)" | max 39 chars |
| `<DocDrop accept=[pdf] maxFiles=1>` | "Project report (PDF, up to 15 MB)"; uploads via `POST /documents` with `kind='report'`, `parent_type='viva'` (parent_id set after viva created — see 09) |
| Mode radio | "Exam (recommended)" (default) / "Practice" |
| "Prepare my viva" | `POST /vivas` → 202 `{viva_id, job_id}` → navigate `/vivas/[id]?job=<job_id>` |
| Link "Use the sample project" | Fills the demo repo URL and attaches the seeded report document |

Validation via react-hook-form + zod; button disabled until URL valid, preview OK, and report uploaded.

## 6. `/vivas/[id]` — prep

**While `prepare_viva` runs:** `<AgentTrace>` fed by `useJobEvents(job)`, labels:
"Fetching repository" → "Reading 23 files" → "Reading your report (6 pages)" → "Mapping your project" → "Planning 8 questions" → "Recording the examiner's voice".

**When ready — three cards:**

| Card | Content |
|---|---|
| Repository | files read, languages bar, commits count, contributors (student's share highlighted if username given) |
| Report | detected section headings, page count |
| Your viva | mode, 8 questions, 7 min. Practice: the 8 topics listed (category + source label). Exam: hidden as "8 questions ready" |

**Before-start copy (exam):** "7 minutes · 8 questions · answer out loud. Questions are based on your code and report. You can skip a question."

**Mic check panel:** "Say: 'My project is called…'" + live level meter (AnalyserNode RMS) + "Sounds good" button. Passing = user clicks "Sounds good" after the meter has crossed a threshold (implementation detail).

**"Start viva"** — disabled until mic check passes OR the user clicks **"Type answers instead"** (switches room to text input; persisted in local state / query param `?typed=1`). Click → `POST /vivas/{id}/start` → `/vivas/[id]/room`.

**Failure state:** if job fails, `<ErrorState>` with the job's message (e.g. "We couldn't open that repository. Is it public?").

## 7. `/vivas/[id]/room` — the viva room (main demo screen)

### Layout
- Full width, distraction-free: sidebar collapsed, minimal topbar with **viva clock** (7:00 counting down), **progress dots 1–8** (follow-up dots smaller), **"End viva"** ghost button (confirm dialog).
- Centre column max 720 px.
- Right panel 320 px (desktop only, collapsible) "Examiner's notes" — hidden by default; toggle only in demo mode.

### Centre column components
| Component | Spec |
|---|---|
| `<ExaminerOrb>` | 96 px circle in accent; scale pulse driven by audio amplitude (Web Audio `AnalyserNode`) while speaking; static while listening; respects reduced motion |
| `<QuestionText>` | Words appear in sync with audio: word i shown at `duration × i / wordCount` |
| Chips | Category chip (Design / Walkthrough / Trade-off / Failure mode) + source chip `src/queue/service.py · L40–62` or `Report · p.3` |
| `<TurnCountdown>` | "Your turn" 3-2-1; Space/tap starts early |
| `<VoiceButton mode="toggle" maxSeconds={90}>` | Tap or Space to stop; `<RingTimer>` 90 s; live interim transcript (Web Speech API, grey italic); "Skip" link |
| After stop | Filler clip plays ("Okay." / "Right." / "I see.", rotating) → "Listening to your answer…" → server transcript appears → next question or follow-up |
| Typed mode | Textarea + "Submit answer" (Ctrl/Cmd+Enter); no timer ring required, clock still runs; fully keyboard operable |
| Practice: "Show hint" | Opens side `Sheet` with cited code highlighted by **shiki** (`github-light` / `github-dark`) + hint sentence |
| Exam | Never shows code during the viva |

### Examiner's notes (demo mode)
For the current question: key points as grey checklist items; when the assessment event arrives they tick green with the matched quote (or stay grey). Requires key points to reach the client → only sent when `demo_mode` and the notes toggle is on (see 09 security note).

### Room state machine (`lib/viva/room-machine.ts`)

```
           start() ok
 [loading] ───────────▶ [speaking]  question MP3 plays (fallback: speechSynthesis), orb pulses, words sync
                             │ audio ended
                             ▼
                        [countdown] 3-2-1 (Space/tap → skip ahead)
                             │
                             ▼
                        [recording] ≤ 90 s, ring timer, interim transcript
                    stop │  │ skip                     │ 90 s auto-stop
                         ▼  ▼                          ▼
     [skipping] ◀── skip   [uploading]  filler clip + POST answer (multipart) → job_id
         │ POST /skip            │ subscribe SSE: transcribe → assess → next
         │                       ▼
         │                  [assessed]  show transcript (+ examiner notes tick)
         │                       │ detail.next
         ▼                       ▼
     next != null ──────▶ [speaking] (next main or follow-up)
     next == null ──────▶ [ending]  POST /end → job → navigate /report when score_viva ends
 clock hits 0 while recording → let the answer finish (≤ 90 s) → server returns next=null → [ending]
 "End viva" button → [ending]
```

Clock: client counts down locally; every 10 s `POST /tick {seconds_used}`; resync to `clock_seconds_left` from each response. Ticks suspended client-side while uploading/assessing (server also excludes that time).

### Quick-viva mode (judge demo, `is_quick=true`)
Same room, one Walkthrough question, no clock pressure display beyond the 90 s ring, no progress dots. After assessment → `<QuickResultCard>` "Here's what an examiner would have looked for": key points ticked/unticked with quotes + feedback. No score. If the judge's repo can't be fetched → "Try one of these instead" with the 3 pre-cached repos.

### Mobile
Room must work at 375 px with no horizontal scroll: notes panel hidden, chips wrap, VoiceButton large.

## 8. `/vivas/[id]/report` — report card

| Section | Content |
|---|---|
| Header | Overall `11 / 16`, band label, "Practice score — not an official grade", date, mode, duration |
| Criterion strip (ImpactStrip-style) | 4 tiles: Design, Walkthrough, Trade-offs, Failure modes — each 0–4 + one-line reason; "Not assessed" when both excluded |
| Question accordion | Per question: text + source chip; answer audio player (wavesurfer); transcript with highlights (**green** = covered quote; missed key points listed below, **struck-through grey**); classification badge; score `3/4`; feedback; follow-up nested inside its parent |
| "3 things to revise" | Title (first uncovered key point), why (feedback), link to `https://github.com/{owner}/{repo}/blob/{commit_sha}/{path}#L{start}-L{end}` or "Report · p.{page}" |
| Buttons | "Retake in practice mode" (creates a new viva with same repo/report, mode=practice), "Download PDF" (`GET /vivas/{id}/report.pdf`) |
| Limitations panel | The 3 fixed lines |

Instructor sees the same page (read-only, no retake button).

## 9. `/cohort` (stretch S1)
4 stat cards (vivas completed, median score, % viva-ready, median duration); heatmap table (students × 4 criteria, sequential scale, number printed in each cell); "Common gaps" (key points missed by ≥ 30% for the same file pattern, e.g. `*/eta.py`); click → student's report.

## 10. Demo beats (`lib/demo.ts`, PresenterBar keys 1–8)

| Key | Beat |
|---|---|
| 1 | Landing |
| 2 | New viva with sample project |
| 3 | Prep trace + what we read |
| 4 | Room: Q1 (Design) good answer |
| 5 | Q2 (Walkthrough) vague answer → follow-up |
| 6 | Jump to `/vivas/VIVA-DEMO-01/report` (pre-completed) |
| 7 | Report evidence quotes + GitHub links |
| 8 | Live: judge's repo → one question (`POST /vivas/quick`) |
| Shift+R | `POST /demo/reset` |

Note: beat 6 uses the viva **code** in the URL; `/vivas/[id]` must accept either the UUID or the code (see 09).

## 11. Design and accessibility rules (Spec 0)
- Accent only on `--primary` / `--ring`; statuses always icon + word.
- Motion: 150/200/250 ms, easing `[0.2,0,0,1]`; disabled under `prefers-reduced-motion`.
- Captions: question text is always on screen (captions for examiner audio).
- Keyboard: Space = start/stop recording, Enter submits typed answer, all buttons focusable; typed mode complete without mouse.
- Lighthouse mobile ≥ 90/95/95 on `/vivas/[id]/room` and `/vivas/[id]/report`; axe: no serious/critical.
