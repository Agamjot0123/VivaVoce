# 01 · Product Overview

## 1. Decision summary (from Spec 3 §0)

| Decision | Value |
|---|---|
| Product name | VivaVoce |
| Tagline | "A viva examiner that has actually read your code." |
| Accent colour | `oklch(0.52 0.19 275)` indigo (light) · `oklch(0.70 0.15 275)` (dark) |
| Primary user | Final-year engineering student preparing for a project viva — role `student` |
| Secondary user | Instructor running many vivas — role `instructor`. Per-student report view is MVP; cohort dashboard is stretch |
| Core flow | Upload report PDF + public GitHub URL → ingest → 8 questions planned from the student's own code and claims → 7-minute spoken viva with adaptive follow-ups → rubric score with quoted evidence → revision list linked to their code |
| Modes | `practice` (hints, topics shown) and `exam` (no hints, topics hidden). Both in MVP; `exam` is the default in the demo |
| Language | English (MVP). Hinglish via Sarvam is stretch S3 |
| Human decides | Instructors decide grades. VivaVoce's score is labelled **"Practice score"** |
| Demo repo | `campus-canteen-queue` — small FastAPI + React project the team writes before the event, with a 6-page report |
| Live wow moment | Paste a judge's public repo URL and VivaVoce asks them one question about their own code |
| Out of scope | Plagiarism verdicts, official grading, private repos, proctoring |
| Tracks | Education, AI agents, voice, dev tools; India + international |

## 2. The core principle: AI vs. code

| The AI does | Code decides |
|---|---|
| Chooses code/report passages and writes questions with expected key points | Question mix (2 per category), order, timing |
| Judges whether each key point is covered, giving a quote from the transcript | Whether a key point counts — the quote must exist in the transcript (fuzzy match ≥ 85, ≥ 4 words) |
| Classifies answers (specific / vague / wrong / no_answer) | When to follow up (vague + < 4 follow-ups so far + ≥ 60 s left) |
| Writes follow-up questions and one-line feedback / revision tips | Every number: per-question score, criterion scores, total, band |

This is the pitch line: **"Code decides the score; the AI only asks and listens."**

## 3. Personas (seeded)

| Persona | Role | Demo login button | Context |
|---|---|---|---|
| Arjun Mehta, final-year B.Tech CSE, Sample Institute of Technology | `student` | "Continue as Arjun (student)" | Viva in 2 days for a team project; wrote the frontend, teammates wrote most of the backend |
| Prof. Lakshmi Iyer, project coordinator | `instructor` | "Continue as Prof. Iyer (instructor)" | 60 vivas to run in 2 days |

## 4. MVP user stories

1. Student starts a viva by uploading a project report (PDF) and pasting a public GitHub repo URL.
2. Student sees what VivaVoce read: files, languages, commits, report sections.
3. Student takes a 7-minute spoken viva of 8 questions; each question shows which file/lines or report page it is about.
4. When an answer is vague, the student gets one pointed follow-up.
5. Student gets a report card: score per rubric criterion, the exact quotes that earned or lost points, and 3 things to revise with links into their code.
6. Student can retake in practice mode with hints.
7. Instructor opens any student's report and sees questions, answers (audio + transcript), scores and evidence.

## 5. Fixed viva rules (Spec 3 §1.3)

| Rule | Value |
|---|---|
| Questions | 8 main: 2 × Design, 2 × Walkthrough, 2 × Trade-off, 2 × Failure mode. Order **D, W, T, F, D, W, T, F** |
| Follow-ups | ≤ 1 per main question, only when classified `vague`; ≤ 4 per session |
| Answer time | 90 s max (auto-stop); < 5 s → `no_answer` |
| Session time | 7:00 viva clock. At 0 the current answer finishes; remaining questions → `not_asked` (excluded from scoring) |
| Think time | Question audio plays, then a 3-second "Your turn" countdown (Space or tap starts early) |
| Skips | Allowed; scored 0 with reason "Skipped" |
| Hints | Practice only; one per question — the cited code lines are shown (plus the LLM `hint` sentence) |

## 6. Fixed UI copy (Spec 3 §1.4) — use verbatim

| Place | Text |
|---|---|
| Landing hero | "Practise your viva with an examiner that has read your code." |
| Hero sub | "Upload your report and repo. VivaVoce asks 8 questions about what you actually built, listens, follows up, and shows you exactly where you lost marks." |
| How it works | "Share your repo and report" · "Answer 8 questions out loud" · "See your evidence-backed score" |
| Before start (exam) | "7 minutes · 8 questions · answer out loud. Questions are based on your code and report. You can skip a question." |
| Mic check | "Say: 'My project is called…'" + level meter + "Sounds good" button |
| Follow-up lead-in | none — the follow-up is asked directly, like an examiner |
| Score label | "Practice score — not an official grade" |
| Bands | 13–16 "Viva-ready" · 9–12 "Solid, polish a few areas" · 5–8 "Revise before your viva" · 0–4 "Not ready yet" |
| Limitations panel | "Reads only public repos and the report you upload." · "Scores only what you said; every point has a quote." · "It's practice — your examiner decides your grade." |

## 7. Landing impact metrics (`<ImpactStrip>`)

1. "Instructor time per viva: ~15 min → ~3 min to review" (labelled as our estimate)
2. "Every question cites a line of your code"
3. "Every point scored has a quote"

## 8. Stretch goals (in order)

| ID | Feature |
|---|---|
| S1 | Instructor cohort dashboard `/cohort`|
| S2 | Ownership signal (commit/file authorship; "Context for your examiner")|
| S3 | Hinglish mode (Sarvam `saaras:v3`, `mode="translit"`, D69)|
| S4 | Live code pointer (highlight identifiers mentioned, practice walkthrough)|
| S5 | LMS export `GET /cohort.csv`|

**Never:** private repo support, new question categories, scoring-formula changes (they invalidate the seeded demo session).
