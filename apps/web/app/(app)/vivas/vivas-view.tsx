"use client";

import { GraduationCap, Plus } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { Morph } from "@/components/motion/page-transition";
import { EmptyState, ErrorState, LoadingCards } from "@/components/patterns/states";
import { buttonClass } from "@/components/ui/button";
import { StatusBadge } from "@/components/viva/chips";
import { prefetchReport, useMe, useVivas } from "@/lib/api/hooks";
import { relative } from "@/lib/format";
import { vivaPath } from "@/lib/viva/paths";

export function VivasView() {
  const me = useMe();
  const vivas = useVivas();
  const qc = useQueryClient();
  const instructor = me.data?.role === "instructor";
  const student = me.data?.role === "student";        // neither until the user has loaded
  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">{instructor ? "All vivas" : student ? "My vivas" : "Vivas"}</h1>
        {student && <Link href="/vivas/new" className={buttonClass()}><Plus className="size-4" aria-hidden /> New viva</Link>}
      </div>
      {vivas.isPending && <LoadingCards variant="row" />}
      {vivas.error && <ErrorState error={vivas.error} onRetry={() => vivas.refetch()} />}
      {vivas.data?.length === 0 && (
        <EmptyState icon={GraduationCap} title="No vivas yet" body="Share your repo and report to get 8 questions about your own code."
          action={student ? <Link href="/vivas/new" className={buttonClass()}>Start a viva</Link> : undefined} />
      )}
      {!!vivas.data?.length && (
        <ul className="divide-y rounded-lg border bg-card shadow-layered-sm">
          {vivas.data.map((v, i) => {
            const href = vivaPath(v.id, v.status);
            return (
              <li key={v.id} className="rise" style={{ "--i": Math.min(i, 10) } as React.CSSProperties}>
                <Link href={href}
                  onPointerEnter={() => v.status === "completed" && prefetchReport(qc, v.id)}
                  onFocus={() => v.status === "completed" && prefetchReport(qc, v.id)}
                  className="spotlight flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 transition-colors first:rounded-t-lg last:rounded-b-lg hover:bg-muted/40">
                  <Morph name={`viva-code-${v.id}`}><span className="font-mono text-sm font-semibold">{v.code}</span></Morph>
                  <span className="min-w-0 flex-1 truncate text-sm">{v.owner}/{v.name}</span>
                  {instructor && <span className="text-sm text-muted-foreground">{v.student_name}</span>}
                  <span className="text-xs capitalize text-muted-foreground">{v.mode}</span>
                  <StatusBadge status={v.status} />
                  {v.total_score !== null && v.total_score !== undefined && (
                    <span className="text-sm font-semibold tabular-nums">{v.total_score} / 16 <span className="font-normal text-muted-foreground">· {v.band}</span></span>
                  )}
                  <span className="text-xs text-muted-foreground">{relative(v.created_at)}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
