# Student guide

VivaVoce is a practice examiner for your project viva. You share your GitHub repo and your project
report; it reads them, asks you 8 spoken questions about what you actually built, and gives you a
report that shows exactly what you covered, what you missed, and which lines of code to revise.

> It is a **practice** score, not an official grade. Your examiner decides your grade.

## 1. Sign in
Open <http://localhost:3000> → **Sign in**. In demo mode use the one-click **Arjun Mehta (student)**
button, or `arjun@demo.vivavoce.app` / `demo1234`. In a real class your instructor gives you an email and
a first password; change it with the key icon in the header after signing in.

## 2. Start a viva — *New viva*
| Field | What to enter |
|---|---|
| GitHub repository URL | A **public** repo, e.g. `https://github.com/owner/repo`. A preview shows its description, stars and languages. |
| GitHub username (optional) | Lets your instructor see your share of recent commits — context only. |
| Project report | Your report as a PDF (≤ 15 MB) with selectable text. A scanned PDF without a text layer can't be read — the viva then uses your code only. |
| Mode | **Exam** — no hints, topics hidden until you start. **Practice** — see the 8 topics first and get one hint per question. |
| I'll answer in Hinglish | Mix Hindi and English freely; questions and feedback stay in English, marks need the same detail. |

No repo of your own handy? **Use the sample project** prepares a viva of the bundled
`campus-canteen-queue` project. **Just one question? Try a quick viva** (on *New viva*) asks a single question about any public repo, no report needed.

## 3. Preparation
VivaVoce shows what it is doing live: fetching the repo, reading files, reading your report, mapping the
project, planning questions, recording the examiner's voice. When it is ready you see **What VivaVoce
read**, a **mic check**, and (practice mode) the topics. Pass the mic check and choose **Start viva**, or
**No microphone? Type your answers**. In the room, **Begin viva** starts the clock.

## 4. The viva room
- **7 minutes, 8 questions** — two each of *Design*, *Walkthrough*, *Trade-off* and *Failure mode*.
  Each question is pinned to a file and line range (or a report page), shown as a chip.
- The examiner reads the question aloud, then counts down **3…2…1** and starts recording.
  - **I need a moment** stops the countdown; press the microphone (or `Space`) when you are ready.
  - **Repeat question** (`R`) reads it again. A typed draft is kept.
  - Press the microphone or `Space` to stop. Answers are capped at 90 seconds.
- **Type instead / Answer by voice** switches at any time. **Skip** moves on (scores 0). **End** finishes early.
- If an answer is **vague**, the examiner asks one **follow-up** (at most 4 per viva, only with ≥ 60 s left).
- Practice mode: **Hint** (one per question) shows the cited code; while you answer, the lines you name light up.
- Refreshing the page resumes where you were.

Live speech recognition needs Chrome or Edge; other browsers still record and the server transcribes.

## 5. Your report
- **Score out of 16** and a band: *Viva-ready* (13+), *Solid, polish a few areas* (9+),
  *Revise before your viva* (5+), *Not ready yet*.
- **By criterion** — each of the 4 criteria out of 4, with how many key points you covered and your strongest quote.
- **Revise these before your viva** — your 3 weakest questions with a link to the exact lines on GitHub.
- **Question by question** — your transcript with the quoted evidence highlighted, covered (✓) and
  missed (○) points, the examiner's feedback, the follow-up, the cited code (the identifiers you named
  are highlighted) and your recording.
- If your instructor **adjusted a mark**, the question shows *Adjusted by your instructor* with the
  examiner's original mark and the reason.
- **PDF** downloads the report; **Print** uses a print-friendly layout. **Retake in practice mode** starts a
  new viva on the same repo and report.

## How marks are decided
Every mark is decided by code, not by the AI's opinion:
1. Each question has 2–4 **key points** drawn from your code or report.
2. A point counts as covered only when a **quote from your answer** supports it (the quote is checked
   against your transcript).
3. A question scores 0–4 from the share of key points covered; a *vague* answer is capped at 2, *wrong*
   or no answer scores 0. A follow-up can lift the mark using the points from both answers.
4. Each criterion is the average of its questions; the total is the sum of the 4 criteria (out of 16).

## Themes
The palette button in the header opens **Theme**: choose *System*, *Light* or *Dark*, and a colour theme —
**Peacock** (default), **Chalkboard**, **Inkwell**, **Phosphor** or **Classic**. The choice is saved in this
browser and applies instantly. Every theme meets WCAG AA contrast in light and dark.

## Keyboard shortcuts
| Key | Where | Action |
|---|---|---|
| `Space` | Room | Start / stop recording |
| `R` | Room | Repeat the question |
| `Ctrl+Enter` | Room (typing) | Submit answer |
| `N` | Room (demo mode) | Examiner's notes |
| `1`–`8`, `Shift+R` | Presenter bar (open any page with `?demo=1`) | Jump to a screen / reset the demo |
