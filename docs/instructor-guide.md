# Instructor guide

Sign in as an instructor (demo: **Prof. Lakshmi Iyer**, `lakshmi.iyer@demo.vivavoce.app` / `demo1234`).
Instructors see every student's vivas; students see only their own.

## People (`/people`)
Everyone who can sign in. **Add a student or instructor** with a name, email, role and a first
password (**Generate** makes a 12-character one); hand the password over privately. Saving a student's
email again sets a new password — that's how you reset a forgotten one. You can't change another
instructor's account, and the shared demo instructor can't add anyone. Change your own password with the
key icon in the header.

## All vivas
Every viva with student, mode, status, score and band. Open a completed one to read its report.

## Cohort (`/cohort`)
- **Stats**: completed vivas, median score, share that is *Viva-ready*, median duration.
- **Heatmap**: students × the 4 criteria (Design, Walkthrough, Trade-offs, Failure modes). The number is
  always printed in the cell; colour is only a second cue.
- **Common gaps**: key points missed by ≥ 30% of the vivas that asked them (at least 2), grouped by file
  (`*/eta.py`) or "Report" — what to re-teach.
- **Ownership**: the student's share of the repo's recent commits, worded as context ("Context for your
  examiner…" / "Worth a closer look…") — never an accusation.
- **Export CSV**: one row per viva with scores per criterion, for a gradebook. Cells are formula-safe.

## Reading a report
The report is the student's report with three instructor differences: the heading says **Weakest areas**,
the ownership context is shown at the top, and every question has **Adjust mark**.

Each mark is backed by quotes from the student's answer; missed points are listed; the cited code is shown
with the identifiers the student named highlighted; the recording can be played.

## Adjusting a mark (human review)
The examiner's marks are a starting point — you have the final say.
1. Open the question → **Adjust mark**.
2. Pick 0–4 and give a **reason** (required; the student sees it).
3. **Save mark**. The criterion scores, total, band, weakest areas and cohort update immediately.

The question then shows *Adjusted by you (examiner's mark N/4): reason*; the student sees *Adjusted by
your instructor*. **Restore examiner's mark** removes the adjustment. Every change is written to the audit
log (`audit_log`, action `question.override`) with the before/after marks.

Good reasons to adjust: the transcript missed a correct answer (accent, noise), the student explained it
well in a follow-up conversation with you, or a key point was unfair for this project.

## Integrity notes
- Questions come from the student's own code and report, so they can't be prepared from a shared list.
- Text in repos or reports that tries to instruct the examiner ("ignore previous instructions…") is removed
  before planning and reported in the preparation trace.
- Exam mode never sends key points or hints to the browser.
- The ownership signal is context only: pair programming and squash merges distort commit counts.
