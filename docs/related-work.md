# Related work — what others built and what VivaVoce took from it

Researched 2026-12-12/13. No open-source project found combines voice, the student's own GitHub code
and evidence-backed automatic marking; the closest are below.

| Project | What it does | Notable ideas |
|---|---|---|
| **NYU Stern voice oral exams** (Ipeirotis & Rizakos, [arXiv 2603.18221](https://arxiv.org/html/2603.18221)) | Voice-agent oral exams (ElevenLabs) for a course; grading by a council of 3 LLMs. | One question per turn (stacked questions fell 31% → 11% with a turn validator); calm preset voice (a cloned professor's voice felt aggressive); longer silence timeout (5 → 15 s, 30 s recommended); case choice in code with a repeat cap; disagreement → human audit (~3%); per-dimension distributions exposed a teaching gap. |
| **Conversational exam** (Barba & Stegner, [arXiv 2601.10691](https://arxiv.org/html/2601.10691v1)) | In-person live-coding exams with questioner, marker and timekeeper. | Each question has a hint branch and a simpler fallback so nobody hits a dead end; warm-up task; visible separate timers for accommodations; rubric 1–4. |
| **Viva voce simulator** (Church, Drake & Harris, [arXiv 2511.05530](https://arxiv.org/html/2511.05530v1)) | Text-based authorship check from a submission: one open question + 4–5 follow-ups → JSON verdict. | Transcript goes to a human examiner who decides; warns about hidden instructions in submitted work; LLMs agree too readily. |
| **Socratic Mind** (Georgia Tech, [news](https://cc.gatech.edu/news/ai-oral-assessment-tool-uses-socratic-method-test-students-knowledge)) | Spoken/typed Socratic follow-ups on the student's own words; ~2,000 students. | Holds its position under pushback instead of agreeing. |
| **CoralTalk** ([BetaKit](https://betakit.com/coraltalk-wants-universities-to-stop-chasing-AI-cheaters-and-start-measuring-learning/)) | Commercial; questions drawn from instructor materials and rubric. | Instructor reviews transcript + rubric feedback and keeps the final grade; voice-data privacy designed in. |
| **VivaSensei** ([dev.to](https://dev.to/s4k50m/vivasensei-215o)) | Streamlit mock viva on a local Qwen model, optional ElevenLabs voice. | Works with no API key; transcript shown for review. No scoring or code context. |
| **CodeViva** ([Devpost](https://devpost.com/software/codeviva)), **Practerviews**, **Greenroom** | Hackathon/commercial tools that ask about a GitHub repo. | Repo-grounded questions (VivaVoce goes further: questions pinned to line ranges, marks backed by quotes). |

## Adopted in VivaVoce
| Idea | Source | Where |
|---|---|---|
| One question per turn — plans with stacked questions are rejected; stacked follow-ups trimmed to the first | NYU | `domain/viva/plan.py`, `verify.apply_guards` (D70) |
| Instructor reviews and adjusts marks with a reason; adjustment wins and is audited | CoralTalk, viva simulator, NYU | `PUT …/override`, report "Adjust mark" (D68) |
| Student controls pacing: **I need a moment** (stops the auto-record countdown) and **Repeat question** | NYU (silence timeout, repeat requests) | room (D71) |
| Hidden-instruction stripping in repos and reports | viva simulator | already in `strip_injection` (prep trace reports it) |
| Hints + fallback so nobody hits a dead end | Barba & Stegner | already: practice hints, template fallback questions |
| Works without any API key | VivaSensei | already: mocks + replays |
| Calm preset voice | NYU | already: Sarvam `priya`, browser voice fallback |
| Per-criterion view for teaching gaps | NYU | already: cohort heatmap + common gaps |

## Considered, not adopted (and why)
- **Multi-LLM grading council** — VivaVoce's marks come from code-verified quotes, not LLM opinion, so a
  second grader adds cost without changing the mark logic; instructor review covers disagreement.
- **Webcam proctoring / recording video** — privacy cost; out of scope for a practice tool.
- **Accommodation extra time** — worth adding when an instructor-managed course exists (per-student
  settings); today every viva is self-started practice.
