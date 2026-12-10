"use client";

import { FileText, Keyboard, Mic, RotateCcw, Users } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useEffect } from "react";
import { useStorageFlag } from "@/lib/storage-flag";
import { useQueryClient } from "@tanstack/react-query";
import { AgentTrace } from "@/components/patterns/agent-trace";
import { ErrorState, LoadingCards } from "@/components/patterns/states";
import { Button, buttonClass } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CategoryChip, SourceChip, StatusBadge } from "@/components/viva/chips";
import { MicCheck } from "@/components/viva/mic-check";
import { retakeViva, useMe, useViva } from "@/lib/api/hooks";
import { bytes, pct } from "@/lib/format";
import { useJobEvents } from "@/lib/sse";
import { LanguagesBar } from "../new/new-view";
import { vivaPath } from "@/lib/viva/paths";

export function PrepView() {
  const { id } = useParams<{ id: string }>();
  const params = useSearchParams();
  const router = useRouter();
  const qc = useQueryClient();
  const me = useMe();
  const viva = useViva(id, { poll: true });
  const jobId = params.get("job") ?? (viva.data?.status === "preparing" || viva.data?.status === "failed" ? viva.data?.last_job_id : null);
  const { events, done } = useJobEvents(jobId);
  const [micOk, setMicOk] = useStorageFlag("mic-ok");
  useEffect(() => { if (done) qc.invalidateQueries({ queryKey: ["viva", id] }); }, [done, id, qc]);

  const v = viva.data;
  useEffect(() => {
    if (!v) return;
    const to = vivaPath(v.code, v.status);
    if (to !== `/vivas/${v.code}`) router.replace(to);
  }, [v, router]);

  if (viva.error) return <ErrorState error={viva.error} onRetry={() => viva.refetch()} />;
  if (!v) return <LoadingCards count={2} />;

  const isStudent = me.data?.role === "student";
  const preparing = v.status === "preparing" || (!!jobId && !done && v.status !== "ready");
  const snap = v.snapshot;

  const begin = (typed: boolean) => router.push(`/vivas/${v.code}/room${typed ? "?typed=1" : ""}`);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">{v.owner}/{v.name}</h1>
        <StatusBadge status={v.status} />
        <span className="font-mono text-sm text-muted-foreground">{v.code}</span>
        <span className="text-sm capitalize text-muted-foreground">· {v.is_quick ? "quick viva" : `${v.mode} mode`}</span>
      </div>

      {(preparing || v.status === "failed") && (
        <div className="max-w-2xl">
          <AgentTrace events={events} done={done ?? (v.status === "failed" ? "failed" : null)} title="Preparing your viva" />
          {v.status === "failed" && (
            <div role="alert" className="mt-4 flex flex-wrap items-center gap-3 text-sm">
              <span className="text-danger">{v.error_message ?? "Preparation failed."}</span>
              <Link href="/vivas/new" className={buttonClass("outline", "sm")}>Try again</Link>
            </div>
          )}
        </div>
      )}

      {v.status === "ready" && (
        <div className="grid gap-6 lg:grid-cols-[1fr_22rem]">
          <div className="flex flex-col gap-6">
            {snap && (
              <Card>
                <CardHeader>
                  <CardTitle>What VivaVoce read</CardTitle>
                  <CardDescription>{snap.files_read} files · {bytes(snap.bytes_read)} · commit <span className="font-mono">{snap.commit_sha.slice(0, 7)}</span></CardDescription>
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  <LanguagesBar languages={snap.languages} />
                  {!!snap.contributors?.length && (
                    <p className="flex items-center gap-2 text-sm text-muted-foreground">
                      <Users className="size-4" aria-hidden />
                      {snap.contributors.length} contributor{snap.contributors.length > 1 ? "s" : ""}
                      {snap.student_share != null && <> · your share {pct(snap.student_share)} of commits</>}
                    </p>
                  )}
                  <details className="text-sm">
                    <summary className="cursor-pointer font-semibold">Files read ({snap.files.length})</summary>
                    <ul className="mt-2 columns-1 gap-4 font-mono text-xs sm:columns-2">
                      {snap.files.map((f) => <li key={f} className="truncate">{f}</li>)}
                    </ul>
                  </details>
                  {v.report && (
                    <p className="flex items-center gap-2 text-sm text-muted-foreground">
                      <FileText className="size-4" aria-hidden /> {v.report.filename} · {v.report.page_count ?? "?"} pages · {v.report.sections.length} sections
                    </p>
                  )}
                </CardContent>
              </Card>
            )}
            {v.mode === "practice" && !!v.questions?.length && (
              <Card>
                <CardHeader><CardTitle>Your {v.questions.length} topics</CardTitle><CardDescription>Practice mode shows what you&apos;ll be asked about.</CardDescription></CardHeader>
                <CardContent>
                  <ol className="flex flex-col gap-3">
                    {v.questions.map((q) => (
                      <li key={q.id} className="flex flex-wrap items-center gap-2 text-sm">
                        <span className="w-6 font-semibold tabular-nums">Q{q.ordinal}</span>
                        <CategoryChip category={q.category} /><SourceChip source={q.source} />
                      </li>
                    ))}
                  </ol>
                </CardContent>
              </Card>
            )}
          </div>

          {isStudent && (
            <Card className="h-fit">
              <CardHeader>
                <CardTitle>Before you start</CardTitle>
                <CardDescription>
                  {v.is_quick ? "One question about your code. Answer out loud." : `${v.question_count} questions · 7 minutes · up to 90 seconds per answer. Speak as you would to your examiner.`}
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <MicCheck passed={micOk} onPass={() => setMicOk(true)} />
                <Button size="lg" onClick={() => begin(false)} disabled={!micOk}><Mic className="size-5" aria-hidden /> Start viva</Button>
                <button type="button" onClick={() => begin(true)} className="flex items-center justify-center gap-2 text-sm font-semibold text-primary underline-offset-4 hover:underline">
                  <Keyboard className="size-4" aria-hidden /> No microphone? Type your answers
                </button>
              </CardContent>
            </Card>
          )}
        </div>
      )}

      {v.status === "ready" && !isStudent && (
        <p className="text-sm text-muted-foreground">This viva hasn&apos;t been taken yet.</p>
      )}
      {v.status === "failed" && isStudent && (
        <Button variant="outline" className="w-fit" onClick={async () => { const r = await retakeViva(v.id); router.push(`/vivas/${r.viva_id}?job=${r.job_id}`); }}>
          <RotateCcw className="size-4" aria-hidden /> Retry with the same repo
        </Button>
      )}
    </div>
  );
}
