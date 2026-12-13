"use client";

import { Clock, Hand, Keyboard, Lightbulb, Loader2, NotebookPen, Repeat2, SkipForward, Square } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import { AgentTrace } from "@/components/patterns/agent-trace";
import { ErrorState, LoadingCards } from "@/components/patterns/states";
import { ThemePicker } from "@/components/patterns/theme-picker";
import { VoiceButton } from "@/components/patterns/voice-button";
import { Button, buttonClass } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/input";
import { CategoryChip, ClassificationBadge, SourceChip } from "@/components/viva/chips";
import { CodeView, mentionedLines } from "@/components/viva/code-view";
import { ExaminerNotes } from "@/components/viva/examiner-notes";
import { ExaminerOrb } from "@/components/viva/examiner-orb";
import { ProgressDots } from "@/components/viva/progress-dots";
import { QuestionText } from "@/components/viva/question-text";
import { errorTitle } from "@/lib/api/client";
import {
  answerAudio, answerText, endViva, skipQuestion, startViva, tick, useViva,
  type AssessmentOut, type QuestionOut,
} from "@/lib/api/hooks";
import { clock } from "@/lib/format";
import { useJobEvents, waitForJob } from "@/lib/sse";
import { useRecorder } from "@/lib/viva/recorder";
import { filler, speakQuestion, type SpeakHandle } from "@/lib/viva/speak";
import { cn } from "@/lib/utils";
import { IS_DEMO } from "@/lib/demo";

const TICK_EVERY = 10;

type Phase = "intro" | "speaking" | "countdown" | "answer" | "thinking" | "review" | "scoring" | "quick-done";

export function RoomView() {
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const router = useRouter();
  const viva = useViva(id);
  const v = viva.data;

  const [phase, setPhase] = useState<Phase>("intro");
  const [question, setQuestion] = useState<QuestionOut | null>(null);
  const [secondsLeft, setSecondsLeftState] = useState(420);
  const [speakProgress, setSpeakProgress] = useState(0);
  const [orbLevel, setOrbLevel] = useState(0);
  const [countdown, setCountdown] = useState(3);
  const [typed, setTyped] = useState(params.get("typed") === "1");
  const [draft, setDraft] = useState("");
  const [followUps, setFollowUps] = useState<number[]>([]);
  const [assessment, setAssessment] = useState<AssessmentOut | null>(null);
  const [thinkingLabel, setThinkingLabel] = useState<string>();
  const [hintOpen, setHintOpen] = useState(false);
  const [hintsUsed, setHintsUsed] = useState<string[]>([]);
  const [notesOpen, setNotesOpen] = useState(IS_DEMO && params.get("notes") !== "0");
  const [scoreJob, setScoreJob] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const rec = useRecorder(90);
  const speaking = useRef<SpeakHandle | null>(null);
  const sinceTick = useRef(0);
  const finishing = useRef(false);
  const discard = useRef(false);   // End / Skip / Type instead: drop the recording instead of uploading it
  const leftRef = useRef(420);
  const typedRef = useRef(typed);
  const countdownTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const submitRef = useRef<() => Promise<void>>(async () => {});
  const timeUpRef = useRef<() => void>(() => {});
  useEffect(() => { typedRef.current = typed; }, [typed]);

  const setSecondsLeft = useCallback((n: number) => {
    leftRef.current = n;
    setSecondsLeftState(n);
    if (n <= 0) timeUpRef.current();
  }, []);

  // A viva that is already scoring (refresh mid-scoring) resumes the scoring trace.
  const activeScoreJob = scoreJob ?? (v?.status === "scoring" ? v.last_job_id : null);
  const view: Phase = phase === "intro" && v?.status === "scoring" ? "scoring" : phase;
  const scoring = useJobEvents(activeScoreJob);

  // ------------------------------------------------------------------ redirects
  useEffect(() => {
    if (!v) return;
    if (v.status === "completed" && phase !== "quick-done") router.replace(`/vivas/${v.code}/report`);
    if (v.status === "preparing" || v.status === "failed") router.replace(`/vivas/${v.code}`);
  }, [v, router, phase]);

  useEffect(() => {
    if (scoring.done === "succeeded" && v) router.replace(`/vivas/${v.code}/report`);
  }, [scoring.done, v, router]);

  // ------------------------------------------------------------------ asking a question
  // Not awaited for the speech: callers' `busy` must end once the question is on screen, or Skip / Space / the mic
  // stay disabled while it is read aloud. The speech, countdown and auto-record carry on by themselves.
  const ask = useCallback((q: QuestionOut) => {
    setQuestion(q);
    setDraft("");
    setSpeakProgress(0);
    setPhase("speaking");
    if (q.is_follow_up) setFollowUps((f) => (f.includes(q.ordinal) ? f : [...f, q.ordinal]));
    speaking.current?.cancel();
    const h = speakQuestion(q.text, q.audio_url, (p, level) => {
      // called every animation frame: quantized so the room only re-renders when something visible changes
      setSpeakProgress(Math.round(p * 100) / 100);
      setOrbLevel(Math.round(level * 20) / 20);
    });
    speaking.current = h;
    void h.done.then(() => {
      if (speaking.current !== h) return;           // skipped / ended / next question meanwhile
      setOrbLevel(0);
      if (typedRef.current) { setPhase("answer"); return; }
      // "Your turn in 3…2…1" then recording starts by itself
      const step = (n: number) => {
        setCountdown(n);
        if (n <= 0) { setPhase("answer"); void submitRef.current(); return; }
        countdownTimer.current = setTimeout(() => step(n - 1), 700);
      };
      setPhase("countdown");
      step(3);
    });
  }, []);

  /** Read the question again (not while recording); a typed draft is kept. */
  const repeat = useCallback(() => {
    if (!question || rec.recording) return;
    clearTimeout(countdownTimer.current);
    const d = draft;
    ask(question);
    setDraft(d);
  }, [question, rec.recording, draft, ask]);

  /** Stop the auto-record countdown: the student starts recording themselves when ready. */
  const needMoment = () => {
    clearTimeout(countdownTimer.current);
    setPhase("answer");
  };

  const answerNow = () => {
    clearTimeout(countdownTimer.current);
    setPhase("answer");
    if (!typedRef.current) void submitRef.current();
  };

  // ------------------------------------------------------------------ finishing
  /** Stop listening without submitting: the recorder resolves, and submitRecording sees `discard`. */
  const dropRecording = useCallback(() => {
    clearTimeout(countdownTimer.current);
    discard.current = true;
    rec.stop();
  }, [rec]);

  const finish = useCallback(async () => {
    if (finishing.current || !v) return;
    finishing.current = true;
    speaking.current?.cancel();
    speaking.current = null;                    // a cancelled voice may still fire "end": ignore it
    dropRecording();
    setPhase(v.is_quick ? "quick-done" : "scoring");
    try {
      const r = await endViva(v.id);
      if (v.is_quick) return;
      if (r.job_id) setScoreJob(r.job_id);
      else router.replace(`/vivas/${v.code}/report`);
    } catch (e) {
      finishing.current = false;
      toast.error(errorTitle(e, "Couldn't end the viva"));
    }
  }, [v, dropRecording, router]);

  const proceed = useCallback(async (next: QuestionOut | null, left: number) => {
    setSecondsLeft(left);
    if (!next || (left <= 0 && !v?.is_quick)) {
      if (v?.is_quick) setPhase("quick-done");
      else await finish();
      if (v?.is_quick) await endViva(v.id).catch(() => undefined);
      return;
    }
    ask(next);
  }, [ask, finish, v, setSecondsLeft]);

  // ------------------------------------------------------------------ the answer job
  const afterSubmit = useCallback(async (jobId: string, wasTyped: boolean) => {
    setPhase("thinking");
    setThinkingLabel(undefined);
    setAssessment(null);
    const { status, events } = await waitForJob(jobId, (ev) => { if (ev.status === "started") setThinkingLabel(ev.label); });
    const last = [...events].reverse().find((e) => e.step === "next" && e.status === "done");
    if (status !== "succeeded" || !last) {
      toast.error("We couldn't check that answer", { description: "Please try answering again." });
      setPhase("answer");
      return;
    }
    const d = last.detail as { assessment: AssessmentOut; next: QuestionOut | null; clock_seconds_left: number };
    setAssessment(d.assessment);
    if (!wasTyped && !d.assessment.transcript.trim()) {
      toast.warning("We couldn't hear that answer", { description: "Check your microphone, or switch to typing for the next one." });
    }
    // Show the result while the notes panel is open (demo) or in practice mode, then move on.
    const pause = notesOpen || v?.mode === "practice" || v?.is_quick ? 2600 : 0;
    if (pause) {
      setPhase("review");
      if (v?.is_quick) { await proceed(null, d.clock_seconds_left); return; }
      await new Promise((r) => setTimeout(r, pause));
    }
    await proceed(d.next, d.clock_seconds_left);
  }, [notesOpen, proceed, v]);

  const submitRecording = useCallback(async () => {
    if (!v || !question) return;
    discard.current = false;
    const r = await rec.start();
    if (discard.current) return;
    if (!r) { setTyped(true); setPhase("answer"); return; }
    filler();
    setBusy(true);
    try {
      const { job_id } = await answerAudio(v.id, question.id, r.blob, r.durationMs, r.interim);
      await afterSubmit(job_id, false);
    } catch (e) {
      if (finishing.current) return;          // the viva ended meanwhile; stay on the scoring view
      toast.error(errorTitle(e, "Upload failed"), { description: "Try again, or type your answer." });
      setPhase("answer");
    } finally {
      setBusy(false);
    }
  }, [v, question, rec, afterSubmit]);
  useEffect(() => { submitRef.current = submitRecording; }, [submitRecording]);

  const submitTyped = async () => {
    if (!v || !question || !draft.trim()) return;
    setBusy(true);
    try {
      const { job_id } = await answerText(v.id, question.id, draft.trim());
      await afterSubmit(job_id, true);
    } catch (e) {
      toast.error(errorTitle(e, "Couldn't send your answer"), { description: "Please try again." });
    } finally {
      setBusy(false);
    }
  };

  const skip = async () => {
    if (!v || !question || busy) return;
    dropRecording();
    speaking.current?.cancel();
    speaking.current = null;
    try {
      const r = await skipQuestion(v.id, question.id, false);
      await proceed(r.next, r.clock_seconds_left);
    } catch (e) {
      toast.error(errorTitle(e, "Couldn't skip"), { description: "Please try again." });
      setPhase("answer");
    }
  };

  // ------------------------------------------------------------------ clock
  useEffect(() => {
    if (!v || v.is_quick || !["speaking", "countdown", "answer"].includes(phase)) return;
    const t = setInterval(() => {
      setSecondsLeft(Math.max(0, leftRef.current - 1));
      sinceTick.current += 1;
      if (sinceTick.current >= TICK_EVERY) {
        sinceTick.current = 0;
        tick(v.id, TICK_EVERY).then((r) => setSecondsLeft(r.clock_seconds_left)).catch(() => undefined);
      }
    }, 1000);
    return () => clearInterval(t);
  }, [phase, v, setSecondsLeft]);

  // Time up: a running recording is still submitted (the server then ends the questions); otherwise finish.
  useEffect(() => {
    timeUpRef.current = () => {
      if (!v || v.is_quick || phase === "intro" || phase === "scoring") return;
      if (rec.recording) rec.stop();
      else if (phase !== "thinking" && phase !== "review") void finish();
    };
  }, [v, phase, rec, finish]);

  // ------------------------------------------------------------------ keyboard
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, button, [contenteditable]")) return;
      if (e.code === "Space" && phase === "answer" && !typed && !busy) {
        e.preventDefault();
        if (rec.recording) rec.stop();
        else void submitRecording();
      }
      if (e.key.toLowerCase() === "n" && IS_DEMO) setNotesOpen((o) => !o);
      if (e.key.toLowerCase() === "r" && ["speaking", "countdown", "answer"].includes(phase)) repeat();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [phase, typed, busy, rec, submitRecording, repeat]);

  useEffect(() => () => { speaking.current?.cancel(); clearTimeout(countdownTimer.current); }, []);

  // ------------------------------------------------------------------ begin / resume
  const begin = async () => {
    if (!v) return;
    setBusy(true);
    try {
      if (v.status === "ready") {
        const r = await startViva(v.id, false);
        setSecondsLeft(r.clock_seconds_left);
        ask(r.question);
      } else if (v.current_question) {
        setSecondsLeft(v.clock_seconds_left);
        ask(v.current_question);
      } else {
        await finish();
      }
    } catch (e) {
      toast.error(errorTitle(e, "Couldn't start"));
    } finally {
      setBusy(false);
    }
  };

  // S4 practice walkthrough: after the hint, the cited code stays up and lights the lines the student names
  const walkCode = v?.mode === "practice" && question && hintsUsed.includes(question.id) ? question.hint_code : null;
  const liveKey = walkCode ? mentionedLines(walkCode, question?.source.start ?? 1, typed ? draft : rec.interim).join(",") : "";
  const liveLines = useMemo(() => (liveKey ? liveKey.split(",").map(Number) : []), [liveKey]);

  // ------------------------------------------------------------------ render
  if (viva.error) return <div className="p-6"><ErrorState error={viva.error} onRetry={() => viva.refetch()} /></div>;
  if (!v) return <div className="p-6"><LoadingCards count={1} /></div>;

  const total = v.question_count || 8;
  
  const canHint = v.mode === "practice" && !!question && !hintsUsed.includes(question.id) && !!question.hint;
  const showNotes = IS_DEMO && notesOpen && !!question && view !== "scoring" && view !== "quick-done";
  const shownLeft = phase === "intro" ? v.clock_seconds_left : secondsLeft;

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="no-print flex h-14 items-center gap-4 border-b px-4">
        <Link href="/vivas" className="font-semibold">
          <span aria-hidden className="flex size-7 items-center justify-center rounded-full bg-primary text-xs text-primary-foreground">VV</span>
          <span className="sr-only">VivaVoce home</span>
        </Link>
        <span className="truncate text-sm text-muted-foreground">{v.owner}/{v.name} · <span className="font-mono">{v.code}</span></span>
        {question && !v.is_quick && (
          <div className="mx-auto hidden sm:block"><ProgressDots total={total} current={question.ordinal} followUps={followUps} isFollowUp={question.is_follow_up} /></div>
        )}
        <div className="ml-auto flex items-center gap-2">
          <ThemePicker />
          {!v.is_quick && view !== "scoring" && (
            <span role="timer" aria-label={`${clock(shownLeft)} left`}
              className={cn("flex items-center gap-1 rounded-md px-2 py-1 text-sm font-semibold tabular-nums", shownLeft <= 60 ? "bg-danger/12 text-danger" : "bg-muted")}>
              <Clock className="size-4" aria-hidden /> {clock(shownLeft)}
            </span>
          )}
          {IS_DEMO && view !== "intro" && (
            <Button variant="ghost" size="sm" aria-pressed={notesOpen} onClick={() => setNotesOpen((o) => !o)} title="Examiner's notes (N)">
              <NotebookPen className="size-4" aria-hidden /><span className="hidden md:inline">Notes</span>
            </Button>
          )}
          {view !== "intro" && view !== "scoring" && view !== "quick-done" && (
            <Button variant="outline" size="sm" onClick={() => void finish()}><Square className="size-3.5" aria-hidden /> End</Button>
          )}
        </div>
      </header>

      <div className={cn("grid flex-1", showNotes && "lg:grid-cols-[1fr_22rem]")}>
        <main id="main" className="flex flex-col items-center justify-center gap-8 px-4 py-8">
          {view === "intro" && (
            <div className="flex max-w-md flex-col items-center gap-6 text-center">
              <ExaminerOrb level={0} speaking={false} listening={false} />
              <h1 className="text-2xl font-semibold">{v.status === "in_progress" ? "Resume your viva" : "Ready when you are"}</h1>
              <p className="text-muted-foreground">
                {v.is_quick ? "The examiner will ask one question about your code." : `The examiner will ask ${total} questions. The clock starts when you begin.`}
                {" "}{typed ? "You'll type your answers." : "Answer out loud; recording starts automatically after each question."}
              </p>
              <Button size="lg" onClick={begin} disabled={busy}>{busy && <Loader2 className="size-4 animate-spin" />}{v.status === "in_progress" ? "Resume" : "Begin viva"}</Button>
              <button type="button" className="flex items-center gap-2 text-sm font-semibold text-primary hover:underline" onClick={() => setTyped((t) => !t)}>
                <Keyboard className="size-4" aria-hidden /> {typed ? "Use my microphone instead" : "Type my answers instead"}
              </button>
            </div>
          )}

          {question && !["intro", "scoring", "quick-done"].includes(view) && (
            <>
              <ExaminerOrb level={orbLevel} speaking={phase === "speaking"} listening={rec.recording} />
              <div className="flex w-full max-w-3xl flex-col items-center gap-3">
                <div className="flex flex-wrap items-center justify-center gap-2">
                  <span className="text-sm font-semibold text-muted-foreground">{question.is_follow_up ? `Follow-up to Q${question.ordinal}` : `Q${question.ordinal}`}</span>
                  <CategoryChip category={question.category} />
                  <SourceChip source={question.source} />
                </div>
                <QuestionText text={question.text} progress={phase === "speaking" ? speakProgress : 1} />
              </div>

              {phase === "countdown" && !typed && (
                <div className="flex flex-col items-center gap-2">
                  <p className="text-lg font-semibold text-primary" aria-live="assertive">Your turn in {countdown}…</p>
                  <Button variant="outline" size="sm" onClick={needMoment}><Hand className="size-4" aria-hidden /> I need a moment</Button>
                </div>
              )}
              {phase === "answer" && !typed && !rec.recording && !busy && (
                <p className="text-sm text-muted-foreground">Take your time. Press the microphone or <kbd className="rounded border px-1 font-mono text-xs">Space</kbd> when you&apos;re ready.</p>
              )}

              {(phase === "answer" || phase === "countdown") && !typed && (
                <div className="flex flex-col items-center gap-3">
                  <VoiceButton recording={rec.recording} elapsed={rec.elapsed} level={rec.level} disabled={busy && !rec.recording}
                    onToggle={() => (rec.recording ? rec.stop() : answerNow())} />
                  {rec.interim && <p className="max-w-xl text-center text-sm italic text-muted-foreground" aria-live="polite">{rec.interim}</p>}
                  {rec.error && <p role="alert" className="max-w-md text-center text-sm text-danger">{rec.error}</p>}
                </div>
              )}

              {phase === "answer" && typed && (
                <form className="flex w-full max-w-2xl flex-col gap-3" onSubmit={(e) => { e.preventDefault(); void submitTyped(); }}>
                  <label htmlFor="answer" className="sr-only">Your answer</label>
                  <Textarea id="answer" autoFocus rows={5} maxLength={4000} value={draft} onChange={(e) => setDraft(e.target.value)}
                    placeholder="Type your answer as you would say it…"
                    onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) void submitTyped(); }} />
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-muted-foreground">{draft.trim().split(/\s+/).filter(Boolean).length} words · Ctrl+Enter to submit</span>
                    <Button type="submit" disabled={busy || !draft.trim()}>{busy && <Loader2 className="size-4 animate-spin" />} Submit answer</Button>
                  </div>
                </form>
              )}

              {walkCode && (phase === "answer" || phase === "countdown") && (
                <section aria-label="Your code" className="w-full max-w-3xl">
                  <p className="mb-2 text-sm text-muted-foreground">Walk through it: lines light up as you name them.</p>
                  <CodeView code={walkCode} lang={question.hint_language} start={question.source.start ?? 1} highlight={liveLines} />
                </section>
              )}

              {phase === "thinking" && (
                <div className="flex flex-col items-center gap-2 text-sm text-muted-foreground" aria-live="polite">
                  <Loader2 className="size-5 animate-spin text-primary" />
                  {thinkingLabel ?? "Listening to your answer"}…
                </div>
              )}

              {phase === "review" && assessment && (
                <div className="flex max-w-xl flex-col items-center gap-2 text-center" aria-live="polite">
                  <ClassificationBadge value={assessment.classification} />
                  {assessment.feedback && <p className="text-sm text-muted-foreground">{assessment.feedback}</p>}
                  {assessment.will_follow_up && <p className="text-sm font-semibold">The examiner has a follow-up…</p>}
                </div>
              )}

              {["speaking", "countdown", "answer"].includes(phase) && (
                <div className="no-print flex flex-wrap items-center justify-center gap-2">
                  {canHint && (
                    <Button variant="outline" size="sm" onClick={() => { setHintOpen(true); setHintsUsed((h) => [...h, question.id]); }}>
                      <Lightbulb className="size-4" aria-hidden /> Hint (1 per question)
                    </Button>
                  )}
                  <Button variant="ghost" size="sm" onClick={repeat} disabled={rec.recording} title="Hear the question again (R)">
                    <Repeat2 className="size-4" aria-hidden /> Repeat question
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => { dropRecording(); setTyped((t) => !t); if (phase === "countdown") setPhase("answer"); }}>
                    <Keyboard className="size-4" aria-hidden /> {typed ? "Answer by voice" : "Type instead"}
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => void skip()}><SkipForward className="size-4" aria-hidden /> Skip</Button>
                </div>
              )}
            </>
          )}

          {view === "scoring" && (
            <div className="w-full max-w-xl">
              <AgentTrace events={scoring.events} done={scoring.done} title="Scoring your viva" />
            </div>
          )}

          {phase === "quick-done" && (
            <div className="flex w-full max-w-xl flex-col gap-4">
              <h1 className="text-2xl font-semibold">How you did</h1>
              {assessment ? (
                <div className="flex flex-col gap-3 rounded-lg border p-5">
                  <div className="flex items-center gap-2"><ClassificationBadge value={assessment.classification} /><span className="font-semibold tabular-nums">{assessment.score} / 4</span></div>
                  {assessment.feedback && <p className="text-sm">{assessment.feedback}</p>}
                  <ul className="flex flex-col gap-2 text-sm">
                    {assessment.covered.map((c) => (
                      <li key={c.key_point_id} className={c.covered ? "" : "text-muted-foreground"}>
                        {c.covered ? "✓" : "○"} {c.text}{c.quote && <span className="block border-l-2 border-success pl-2 text-xs italic">“{c.quote}”</span>}
                      </li>
                    ))}
                  </ul>
                </div>
              ) : <p className="text-muted-foreground">No answer was recorded.</p>}
              <div className="flex flex-wrap gap-3">
                <Link href="/vivas/new" className={buttonClass()}>Do a full viva</Link>
                <Link href="/vivas/new?quick=1" className={buttonClass("outline")}>Try another repo</Link>
              </div>
            </div>
          )}
        </main>

        {showNotes && v && (
          <div className="no-print border-t p-4 lg:border-l lg:border-t-0">
            <ExaminerNotes vivaId={v.id} questionId={question?.id} assessment={phase === "review" ? assessment : null} />
          </div>
        )}
      </div>

      {question && (
        <Dialog open={hintOpen} onClose={() => setHintOpen(false)} title="Hint" side="right">
          <div className="flex flex-col gap-4">
            <p>{question.hint}</p>
            {question.hint_code && (
              <>
                <SourceChip source={question.source} />
                <CodeView code={question.hint_code} lang={question.hint_language} start={question.source.start ?? 1} />
              </>
            )}
          </div>
        </Dialog>
      )}
    </div>
  );
}
