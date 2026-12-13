"use client";

import { useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Download, ExternalLink, Info, PenLine, Printer, RotateCcw, UserCheck } from "lucide-react";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Morph } from "@/components/motion/page-transition";
import { ErrorState, LoadingCards } from "@/components/patterns/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CategoryChip, ClassificationBadge, CRITERION_LABEL, SourceChip } from "@/components/viva/chips";
import { CodeView } from "@/components/viva/code-view";
import { LimitationsPanel } from "@/components/viva/limitations-panel";
import { ScoreRing } from "@/components/viva/score-ring";
import { TranscriptHighlight } from "@/components/viva/transcript-highlight";
import { Input, Label } from "@/components/ui/input";
import { API_BASE, errorTitle } from "@/lib/api/client";
import { overrideMark, retakeViva, useMe, useReport, type QuestionReport, type ReportOut } from "@/lib/api/hooks";
import { clock, date } from "@/lib/format";
import { cn } from "@/lib/utils";

function githubUrl(repo: ReportOut["repo"], q: QuestionReport) {
  const s = q.source;
  if (s.kind !== "code" || !s.path) return null;
  return `https://github.com/${repo.owner}/${repo.name}/blob/${repo.commit_sha}/${s.path}#L${s.start}-L${s.end}`;
}

function Answer({ q, instructor }: { q: QuestionReport; instructor?: boolean }) {
  const quotes = q.covered.map((c) => c.quote).filter(Boolean) as string[];
  return (
    <div className="flex flex-col gap-3">
      {q.answer_audio_url && <audio controls preload="none" src={`${API_BASE}${q.answer_audio_url}`} className="h-9 w-full max-w-md" />}
      {q.transcript ? (
        <div>
          <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">{instructor ? (q.typed ? "Typed answer" : "What the student said") : q.typed ? "Your typed answer" : "What you said"}</p>
          <TranscriptHighlight transcript={q.transcript} quotes={quotes} />
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{q.status === "skipped" ? (instructor ? "Skipped." : "You skipped this question.") : q.status === "not_asked" ? "Not asked — time ran out." : "No answer recorded."}</p>
      )}
      {(q.covered.length > 0 || q.missed.length > 0) && (
        <ul className="flex flex-col gap-2 text-sm">
          {q.covered.map((c) => (
            <li key={c.key_point_id} className="flex gap-2">
              <span className="text-success" aria-label="Covered">✓</span>
              <span>{c.text}{c.quote && <span className="mt-0.5 block text-xs italic text-muted-foreground">“{c.quote}”</span>}</span>
            </li>
          ))}
          {q.missed.map((c) => (
            <li key={c.key_point_id} className="flex gap-2 text-muted-foreground">
              <span aria-label="Missed">○</span><span>{c.text}</span>
            </li>
          ))}
        </ul>
      )}
      {q.feedback && q.status !== "skipped" && <p className="rounded-md bg-muted/60 p-3 text-sm">{q.feedback}</p>}
    </div>
  );
}

/** D68: the instructor's adjustment, shown to everyone; instructors can also set or clear it. */
function Adjustment({ q, vivaId, instructor, onSaved }: { q: QuestionReport; vivaId: string; instructor: boolean; onSaved: (r: ReportOut) => void }) {
  const [editing, setEditing] = useState(false);
  const [score, setScore] = useState<number>(q.score ?? 0);
  const [note, setNote] = useState(q.override_note ?? "");
  const [saving, setSaving] = useState(false);
  const adjusted = q.override_note != null;

  const save = async (value: number | null) => {
    setSaving(true);
    try {
      onSaved(await overrideMark(vivaId, q.id, value, value == null ? "" : note.trim()));
      setEditing(false);
      toast.success(value == null ? "Examiner's mark restored" : `Q${q.ordinal} set to ${value}/4`);
    } catch (e) {
      toast.error(errorTitle(e, "Couldn't save the mark"));
    } finally {
      setSaving(false);
    }
  };

  if (q.status === "not_asked" || (!adjusted && !instructor)) return null;
  return (
    <div className="flex flex-col gap-3 rounded-md border border-primary/30 bg-primary/5 p-3 text-sm">
      {adjusted && (
        <p className="flex items-start gap-2">
          <UserCheck className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
          <span><span className="font-semibold">Adjusted by {instructor ? "you" : "your instructor"}</span>{" "}
            <span className="text-muted-foreground">(examiner&apos;s mark {q.computed_score ?? "–"}/4)</span>: {q.override_note}</span>
        </p>
      )}
      {instructor && !editing && (
        <div className="no-print flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => { setScore(q.score ?? 0); setNote(q.override_note ?? ""); setEditing(true); }}>
            <PenLine className="size-4" aria-hidden /> {adjusted ? "Change mark" : "Adjust mark"}
          </Button>
          {adjusted && <Button variant="ghost" size="sm" disabled={saving} onClick={() => void save(null)}>Restore examiner&apos;s mark</Button>}
        </div>
      )}
      {instructor && editing && (
        <form className="no-print flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); void save(score); }}>
          <fieldset className="flex flex-wrap items-center gap-2">
            <legend className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Mark for Q{q.ordinal}</legend>
            {[0, 1, 2, 3, 4].map((n) => (
              <label key={n} className={cn("flex size-9 cursor-pointer items-center justify-center rounded-md border font-semibold tabular-nums has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring",
                score === n ? "border-primary bg-primary text-primary-foreground" : "bg-card hover:bg-muted")}>
                <input type="radio" name={`mark-${q.id}`} value={n} checked={score === n} onChange={() => setScore(n)} className="sr-only" />{n}
              </label>
            ))}
            <span className="text-muted-foreground">/ 4</span>
          </fieldset>
          <div className="flex flex-col gap-1">
            <Label htmlFor={`note-${q.id}`}>Reason (the student sees this)</Label>
            <Input id={`note-${q.id}`} required maxLength={500} value={note} onChange={(e) => setNote(e.target.value)}
              placeholder="e.g. Explained the retry loop clearly when asked in person" />
          </div>
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={saving || !note.trim()}>Save mark</Button>
            <Button type="button" variant="ghost" size="sm" onClick={() => setEditing(false)}>Cancel</Button>
          </div>
        </form>
      )}
    </div>
  );
}

const DOT: Record<string, string> = {
  specific: "bg-success", vague: "bg-warning", wrong: "bg-danger", no_answer: "bg-muted-foreground",
};

/** Sticky jump bar with scroll-spy: highlights the question card currently in view; gains a shadow once stuck. */
function QuestionNav({ questions, onJump }: { questions: QuestionReport[]; onJump: (n: number) => void }) {
  const [current, setCurrent] = useState<number | null>(null);
  useEffect(() => {
    const io = new IntersectionObserver((entries) => {
      const hit = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
      if (hit) setCurrent(Number(hit.target.id.slice(1)));
    }, { rootMargin: "-30% 0px -60% 0px" });
    questions.forEach((q) => { const el = document.getElementById(`q${q.ordinal}`); if (el) io.observe(el); });
    return () => io.disconnect();
  }, [questions]);
  return (
    <div className="stuck-bar no-print -mx-1">
      <nav aria-label="Jump to question" className="flex gap-1.5 overflow-x-auto rounded-lg px-1 py-2 transition-shadow">
        {questions.map((q) => {
          const cls = q.follow_up?.classification ?? q.classification ?? "no_answer";
          return (
            <a key={q.id} href={`#q${q.ordinal}`} onClick={() => onJump(q.ordinal)} aria-current={current === q.ordinal ? "true" : undefined}
              className={cn("flex shrink-0 items-center gap-1.5 rounded-full border bg-card px-3 py-1 text-xs font-semibold tabular-nums transition-colors hover:bg-muted",
                current === q.ordinal && "border-primary bg-primary text-primary-foreground hover:bg-primary")}>
              <span className={cn("size-2 rounded-full", DOT[cls] ?? "bg-muted-foreground")} aria-hidden />
              Q{q.ordinal} <span className="font-normal">{q.score ?? "–"}/4</span>
            </a>
          );
        })}
      </nav>
    </div>
  );
}

function QuestionCard({ q, repo, open, onToggle, adjust, instructor }: { q: QuestionReport; repo: ReportOut["repo"]; open: boolean; onToggle: () => void; adjust: React.ReactNode; instructor: boolean }) {
  const gh = githubUrl(repo, q);
  return (
    <li id={`q${q.ordinal}`} className="reveal scroll-mt-28 rounded-lg border bg-card shadow-layered-sm">
      <button type="button" onClick={onToggle} aria-expanded={open}
        className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 px-4 py-3 text-left hover:bg-muted/40">
        <span className="font-semibold tabular-nums">Q{q.ordinal}</span>
        <CategoryChip category={q.category} />
        <ClassificationBadge value={q.follow_up?.classification ?? q.classification} />
        <span className="min-w-0 flex-1 basis-60 truncate text-sm">{q.text}</span>
        {q.override_note != null && <UserCheck className="size-4 text-primary" aria-label="Adjusted by instructor" />}
        <span className="font-semibold tabular-nums">{q.score ?? "–"}<span className="font-normal text-muted-foreground"> / 4</span></span>
        <ChevronDown className={cn("size-4 transition-transform", open && "rotate-180")} aria-hidden />
      </button>
      <AnimatePresence initial={false}>
      {open && (
        <motion.div key="body" className="overflow-hidden" initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }}
          exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}>
        <div className="grid gap-6 border-t p-4 lg:grid-cols-2">
          <div className="flex flex-col gap-4">
            <p className="font-semibold">{q.text}</p>
            {adjust}
            <Answer q={q} instructor={instructor} />
            {q.follow_up && (
              <div className="flex flex-col gap-3 border-l-2 border-warning pl-4">
                <p className="text-sm font-semibold">Follow-up: {q.follow_up.text}</p>
                <Answer q={q.follow_up} instructor={instructor} />
              </div>
            )}
          </div>
          <div className="flex min-w-0 flex-col gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Evidence</span>
              <SourceChip source={q.source} />
              {gh && <a href={gh} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-xs font-semibold text-primary hover:underline">Open on GitHub <ExternalLink className="size-3" aria-hidden /></a>}
            </div>
            {q.source_code && (q.source.kind === "code"
              ? <CodeView code={q.source_code} lang={q.source_language} start={q.source.start ?? 1} highlight={q.mentioned_lines} />
              : <blockquote className="max-h-80 overflow-auto rounded-md border bg-muted/30 p-3 text-sm whitespace-pre-line">{q.source_code}</blockquote>)}
            {!!q.mentioned?.length && (
              <p className="text-xs text-muted-foreground">
                <span className="font-semibold text-foreground">You named</span>{" "}
                {q.mentioned.map((m, i) => <span key={m}>{i > 0 && ", "}<code className="rounded bg-muted px-1 font-mono text-foreground">{m}</code></span>)}
                {" "}— highlighted in the code.
              </p>
            )}
          </div>
        </div>
        </motion.div>
      )}
      </AnimatePresence>
    </li>
  );
}

export function ReportView() {
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const router = useRouter();
  const me = useMe();
  const qc = useQueryClient();
  const report = useReport(id);
  const [open, setOpen] = useState<number[]>(() => (params.get("open") ? [Number(params.get("open"))] : []));
  const [retaking, setRetaking] = useState(false);

  if (report.error) return <ErrorState error={report.error} onRetry={() => report.refetch()} />;
  if (!report.data) return <LoadingCards count={3} />;
  const r = report.data;
  const toggle = (n: number) => setOpen((o) => (o.includes(n) ? o.filter((x) => x !== n) : [...o, n]));

  const downloadPdf = async () => {
    const res = await fetch(`${API_BASE}/api/v1/vivas/${r.viva.id}/report.pdf`, { credentials: "include" });
    if (res.ok) {
      const url = URL.createObjectURL(await res.blob());
      const a = Object.assign(document.createElement("a"), { href: url, download: `${r.viva.code}.pdf` });
      a.click();
      URL.revokeObjectURL(url);
    } else {
      toast.info("PDF export isn't available on this server", { description: "Opening the print view instead." });
      window.open(`${API_BASE}/api/v1/vivas/${r.viva.id}/report.html`, "_blank");
    }
  };

  const retake = async () => {
    setRetaking(true);
    try {
      const j = await retakeViva(r.viva.id);
      router.push(`/vivas/${j.viva_id}?job=${j.job_id}`);
    } catch {
      setRetaking(false);
    }
  };

  return (
    <div className="flex flex-col gap-6">
      <div className="scroll-progress" aria-hidden />
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Viva report</h1>
          <p className="text-sm text-muted-foreground">
            {r.repo.owner}/{r.repo.name} · <Morph name={`viva-code-${r.viva.id}`}><span className="font-mono">{r.viva.code}</span></Morph> · {r.viva.student_name} · {date(r.viva.created_at)} · {clock(r.duration_seconds)} · <span className="capitalize">{r.viva.mode}</span>{r.viva.language === "hinglish" && " · Hinglish"}
          </p>
        </div>
        <div className="no-print flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={downloadPdf}><Download className="size-4" aria-hidden /> PDF</Button>
          <Button variant="outline" size="sm" onClick={() => window.print()}><Printer className="size-4" aria-hidden /> Print</Button>
          {me.data?.role === "student" && !r.viva.is_quick && (
            <Button size="sm" onClick={retake} disabled={retaking}><RotateCcw className="size-4" aria-hidden /> Retake in practice mode</Button>
          )}
        </div>
      </div>

      {me.data?.role === "instructor" && r.ownership_note && (
        <p className="flex items-start gap-2 rounded-md border bg-muted/30 px-3 py-2 text-sm">
          <Info className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
          <span>{r.ownership_note}. <span className="text-muted-foreground">Share of the repo&apos;s recent commits — context, not evidence of authorship.</span></span>
        </p>
      )}

      <div className="grid gap-6 lg:grid-cols-[auto_1fr]">
        <Card className="flex flex-col items-center gap-3 p-6">
          <ScoreRing score={r.total_score} />
          <p className="text-center font-semibold">{r.band}</p>
          <p className="text-center text-xs text-muted-foreground">Practice score — not an official grade</p>
        </Card>
        <Card>
          <CardHeader><CardTitle>By criterion</CardTitle></CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-4">
              {Object.entries(r.criterion_scores).map(([cat, s]) => (
                <li key={cat} className="flex flex-col gap-1">
                  <div className="flex items-center justify-between text-sm">
                    <span className="font-semibold">{CRITERION_LABEL[cat] ?? cat}</span>
                    <span className="tabular-nums">{s == null ? "Not assessed" : `${s.toFixed(1)} / 4`}</span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-muted" aria-hidden>
                    <div className="bar-grow h-full rounded-full bg-primary" style={{ width: `${((s ?? 0) / 4) * 100}%` }} />
                  </div>
                  <p className="text-xs text-muted-foreground">{r.criterion_reasons[cat]}</p>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      {r.revision_items.length > 0 && (
        <Card>
          <CardHeader><CardTitle>{me.data?.role === "instructor" ? "Weakest areas" : "Revise these before your viva"}</CardTitle></CardHeader>
          <CardContent>
            <ol className="flex flex-col gap-3">
              {r.revision_items.map((it, i) => (
                <li key={i} className="reveal spotlight flex flex-col gap-1 rounded-md border p-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold">{i + 1}. {it.title}</span>
                    <span className="font-mono text-xs text-muted-foreground">{it.label}</span>
                  </div>
                  <p className="text-sm text-muted-foreground">{it.why}</p>
                  {it.url && <a href={it.url} target="_blank" rel="noreferrer" className="flex w-fit items-center gap-1 text-sm font-semibold text-primary hover:underline">Read the code <ExternalLink className="size-3" aria-hidden /></a>}
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
      )}

      <section className="flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Question by question</h2>
          <button type="button" className="no-print text-sm font-semibold text-primary hover:underline"
            onClick={() => setOpen(open.length ? [] : r.questions.map((q) => q.ordinal))}>{open.length ? "Collapse all" : "Expand all"}</button>
        </div>
        <QuestionNav questions={r.questions} onJump={(n) => setOpen((o) => (o.includes(n) ? o : [...o, n]))} />
        <ol className="flex flex-col gap-2">
          {r.questions.map((q) => (
            <QuestionCard key={q.id} q={q} repo={r.repo} open={open.includes(q.ordinal)} onToggle={() => toggle(q.ordinal)} instructor={me.data?.role === "instructor"}
              adjust={<Adjustment key={`${q.id}-${q.score}`} q={q} vivaId={r.viva.id} instructor={me.data?.role === "instructor"} onSaved={(nr) => {
                qc.setQueryData(["report", id], nr);
                void qc.invalidateQueries({ queryKey: ["cohort"] });
                void qc.invalidateQueries({ queryKey: ["vivas"] });
              }} />} />
          ))}
        </ol>
      </section>

      <LimitationsPanel />
    </div>
  );
}
