> **Resolved:** every gap below now has a final decision in [`/DECISIONS.md`](../../DECISIONS.md) (D01–D36). That file wins over this one.

# 09 · Gaps, Risks and Proposed Decisions

Places where Spec 3 is silent, ambiguous, or conflicts with Spec 0. Each has a proposed resolution —
record the ones you adopt in `DECISIONS.md` (date, what changed, why).

## A. Spec conflicts / missing pieces (must resolve before coding the affected level)

| # | Issue | Where | Proposed decision | Level |
|---|---|---|---|---|
| A1 | `<VoiceButton>` in Spec 0 is **press-and-hold, 30 s max**; VivaVoce needs **toggle mode, 90 s** | Spec 0 §5.5 vs Spec 3 §2.4 | Add props `mode: 'hold' \| 'toggle'` (default hold) and allow `maxSeconds` up to 90 | L0/L5 |
| A2 | Spec 0 `transcribe()` has no `prompt` parameter and order is `speech_provider → Groq → mock`; VivaVoce wants **Groq Whisper first** with a 30-identifier prompt | Spec 0 §4.5 vs Spec 3 §5.4 | `transcribe(audio, mime, language, *, prompt=None, providers=None)`; VivaVoce passes `providers=['groq','sarvam','mock']` for English | L0/L5 |
| A3 | Spec 0 says "Max clip 30 s in the UI"; Sarvam REST STT may cap clip length | Spec 0 §4.5 | Groq Whisper handles 90 s; if falling back to Sarvam, chunk into ≤ 30 s WAV segments and join | L5 |
| A4 | Clock needs `last_tick_at` and an "assessing" flag; not in the `vivas` table | §5.6 | Redis `viva:{id}:last_tick` (epoch), `viva:{id}:assessing` (set by assess job, TTL 120 s). Alternatively add columns — avoid schema drift | L5 |
| A5 | "Current question" (for 409) not modelled | §4.1 | Current = the single question with `status='asked'`. Enforce at most one `asked` per viva | L5 |
| A6 | `vague` with no follow-up possible (4 used or < 60 s left): score undefined ("provisional" only covers "before its follow-up") | §5.4.5 | Treat as "vague, final" → `min(base, 2)` | L5/L6 |
| A7 | Main `vague` → follow-up `wrong` or `no_answer`: final score undefined | §5.4.5 | Final classification = follow-up's. `wrong` → 0; `no_answer` on follow-up → `min(union_base, 2)` (main answer still had content) | L6 |
| A8 | Python `round()` is banker's rounding: `round(8.5) = 8`, `round(10.5) = 10` — inconsistent with "9.5 → 10" intuition | §5.4.7 | Use `Decimal(x).quantize(0, ROUND_HALF_UP)` everywhere in `scoring.py`; add test for 8.5 → 9 | L6 |
| A9 | Revision ordering: ties → earlier ordinal gives Q4, Q8, Q6; spec text lists Q8, Q4, Q6 | §5.5 vs §8.2 | Same set; follow the rule (Q4, Q8, Q6). Test asserts the set + rule | L6 |
| A10 | `/vivas/VIVA-DEMO-01/report` uses the **code**, routes use `{id}` | §2.6, §9.4 | All `/vivas/{id}` endpoints and pages accept UUID **or** code | L4 |
| A11 | Report uploaded **before** the viva exists, but documents need `parent_id` | §2.2 | Upload with `parent_type='viva'`, `parent_id=NULL`; `POST /vivas` sets `parent_id` and checks ownership | L3 |
| A12 | Priority sorting uses "more symbols first", but symbols need content → content needed before the cap | §5.1 | Fetch all filtered candidates' contents (raw, no quota) up to a hard ceiling (e.g. 150 files), compute symbols, sort, then cap at 40/300 KB | L3 |
| A13 | Python route decorator is a separate "route" symbol above its `def`; 8–80 line rule may drop it | §5.2 | For Python, a route's range = decorator line through the following function's end | L3 |
| A14 | Location of viva-code generator not named in §5's file list | §5.7 | `domain/viva/__init__.py: new_viva_code()` | L3 |
| A15 | Key points must not leak to the student in exam mode, but Examiner's notes need them | §2.4 | Include `key_points` in QuestionOut/assessment events only when `settings.demo_mode` and request has `?notes=1`; never in non-demo | L7 |
| A16 | Quick viva has no clock rules / mode | §7.4 | `mode='exam'`, clock not enforced, room hides dots/clock | L7 |
| A17 | `QuestionPlan` has `min_length=8` but quick viva returns 1 | §6.4 | Separate `QuickQuestion` schema (`question: PlannedQuestion`, category fixed to walkthrough) | L7 |
| A18 | Fallback template key points: "summarised by the LLM, or marked 'open' (scored on specificity only)" — scoring for "open" not defined | §7.1 step 5 | Open key points: score = 4 if `specific`, 2 if `vague`, 0 otherwise | L4/L6 |
| A19 | arq `max_tries=2` could duplicate follow-ups or answers | Spec 0 §3.7 | Make `assess_answer` idempotent (check existing follow-up by parent_id; upsert answer fields) | L5 |
| A20 | "Retake in practice mode" — new viva or reset? | §2.5 | New viva row, same repo URL/report/snapshot, `mode='practice'`; re-plan (new questions) — supports "questions change with each attempt" | L6 |
| A21 | Skip endpoint lists no 409 | §4.1 | Return 409 if `qid` is not current (same as answer) | L5 |
| A22 | Filler-clip location not specified | §7.2 | `apps/web/public/audio/{okay,right,i-see}.mp3` | L1/L7 |
| A23 | Indexes not specified | §3 | Add the 4 indexes in 04 §2 | L2 |

## B. Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Live latency > 6 s stop→next | Demo feels slow | Filler clip; Groq for ASR (fast); small assess prompt (one passage only); TTS for follow-up only (main questions pre-rendered); replay mode for the scripted part of the demo |
| Replay miss in the demo (any input change breaks the hash) | Mock placeholder output appears ("mock" badge) | Freeze commit SHA, report PDF bytes, recordings and prompts after `make record`; re-record after any prompt bump; CI runs the demo path in mock mode |
| Judge's repo is private / huge / non-code / rate-limited | Wow moment fails | `GITHUB_TOKEN`; 40-file cap; clear errors; "Try one of these instead" with 3 cached repos |
| Indian-English accents and code identifiers mis-transcribed | Unfair scores | Identifier prompt to Whisper; fuzzy quote verification (≥ 85); typed mode |
| LLM marks points covered without real evidence | Credibility | Code-side quote verification is mandatory; test "no covered point without verified quote" |
| Prompt injection via repo/report | Score manipulation | `<passage>` wrapping, system-prompt guard line, regex strip + warning, injection fixture test |
| Browser support (Safari MediaRecorder = mp4; Web Speech API only in Chrome) | Broken recording | mimeType detection; interim transcript optional; server ASR is authoritative |
| Mic permission denied / no mic | Can't start | "Type answers instead"; VoiceButton permission help |
| Free-tier cold starts (Render) / quotas (Gemini, Sarvam credits) | Demo outage | Open URL 2 min before; prod uses replay; budget guard; Ollama fallback |
| Scoring formula changed late | Seeded 10/16 breaks | Freeze formula at hour 36 (spec rule); `test_scoring.py` pins VIVA-DEMO-01 |
| "23 files" copy mismatches the real demo repo | E2E fails | Verify file count in L1; copy uses the `{n}` from the event, E2E asserts 23 |

## C. Ethics / product guardrails (from spec — keep visible)
- Always label "Practice score — not an official grade".
- Never present ownership (S2) as plagiarism; copy says "Context for your examiner" / "Worth a closer look".
- Only public repos and the uploaded report are read; demo data is synthetic.
