"use client";

import { Download, Info, Users } from "lucide-react";
import Link from "next/link";
import { EmptyState, ErrorState, LoadingCards } from "@/components/patterns/states";
import { buttonClass } from "@/components/ui/button";
import { CRITERION_LABEL } from "@/components/viva/chips";
import { API_BASE } from "@/lib/api/client";
import { useCohort, type CohortOut } from "@/lib/api/hooks";
import { clock, pct } from "@/lib/format";

const CRITERIA = ["design", "walkthrough", "tradeoff", "failure"] as const;

/**
 * Sequential scale 0–4 on the accent hue; the number is always printed, so colour is never the only cue.
 * Lightness skips the mid-tones (0.72 → 0.55) where neither dark nor white text reaches 4.5:1.
 */
function cellStyle(v: number): React.CSSProperties {
  const t = v / 4;
  const dark = t >= 0.5;
  const l = dark ? 0.55 - (t - 0.5) * 0.3 : 0.97 - t * 0.5;
  return { background: `oklch(${l} ${0.03 + t * 0.13} var(--brand-hue))`, color: dark ? "white" : "oklch(0.25 0.03 var(--brand-hue))" };
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border bg-card p-4 shadow-layered-sm">
      <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums">{value}</p>
    </div>
  );
}

function Heatmap({ rows }: { rows: CohortOut["rows"] }) {
  return (
    <div className="overflow-x-auto rounded-lg border bg-card shadow-layered-sm">
      <table className="w-full min-w-[44rem] border-collapse text-sm">
        <caption className="sr-only">Scores per student and criterion, 0 to 4; total out of 16</caption>
        <thead>
          <tr className="border-b text-left text-xs uppercase tracking-wide text-muted-foreground">
            <th scope="col" className="px-3 py-2 font-semibold">Student</th>
            <th scope="col" className="px-3 py-2 text-right font-semibold">Total</th>
            {CRITERIA.map((c) => <th key={c} scope="col" className="px-1 py-2 text-center font-semibold">{CRITERION_LABEL[c]}</th>)}
            <th scope="col" className="px-3 py-2 text-right font-semibold">Time</th>
            <th scope="col" className="px-3 py-2 font-semibold">Context</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.viva_id} className="border-b last:border-0 hover:bg-muted/40">
              <th scope="row" className="px-3 py-2 text-left font-normal">
                <Link href={`/vivas/${r.viva_id}/report`} className="font-semibold text-primary hover:underline">{r.student_name}</Link>
                <span className="block font-mono text-xs text-muted-foreground">{r.code}</span>
              </th>
              <td className="px-3 py-2 text-right tabular-nums">
                <span className="font-semibold">{r.total_score}</span><span className="text-muted-foreground"> / 16</span>
                <span className="block text-xs text-muted-foreground">{r.band}</span>
              </td>
              {CRITERIA.map((c) => {
                const v = r.criteria[c];
                return (
                  <td key={c} className="p-1">
                    {v === null || v === undefined
                      ? <span className="flex h-9 items-center justify-center rounded text-xs text-muted-foreground">n/a</span>
                      : <span className="flex h-9 items-center justify-center rounded font-semibold tabular-nums" style={cellStyle(v)}>{Number.isInteger(v) ? v : v.toFixed(1)}</span>}
                  </td>
                );
              })}
              <td className="px-3 py-2 text-right tabular-nums text-muted-foreground">{clock(r.seconds)}</td>
              <td className="max-w-56 px-3 py-2 text-xs text-muted-foreground">{r.ownership_note ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Stretch S1 — instructor's cohort dashboard (with S2 ownership context and S5 CSV export). */
export function CohortView() {
  const cohort = useCohort();
  const c = cohort.data;
  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold">Cohort</h1>
        {!!c?.rows.length && (
          <a href={`${API_BASE}/api/v1/cohort.csv`} download className={buttonClass("outline")}>
            <Download className="size-4" aria-hidden /> Export CSV
          </a>
        )}
      </div>
      {cohort.isPending && <LoadingCards />}
      {cohort.error && <ErrorState error={cohort.error} onRetry={() => cohort.refetch()} />}
      {c && c.rows.length === 0 && (
        <EmptyState icon={Users} title="No completed vivas yet" body="Scores appear here as students finish their vivas." />
      )}
      {c && c.rows.length > 0 && (
        <>
          <section aria-label="Summary" className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Vivas completed" value={String(c.stats.completed)} />
            <Stat label="Median score" value={c.stats.median_score != null ? `${c.stats.median_score} / 16` : "—"} />
            <Stat label="Viva-ready" value={c.stats.viva_ready_pct != null ? pct(c.stats.viva_ready_pct) : "—"} />
            <Stat label="Median time" value={c.stats.median_seconds != null ? clock(Math.round(c.stats.median_seconds)) : "—"} />
          </section>

          <section aria-labelledby="scores-h" className="flex flex-col gap-2">
            <h2 id="scores-h" className="text-lg font-semibold">Scores by criterion</h2>
            <Heatmap rows={c.rows} />
          </section>

          <section aria-labelledby="gaps-h" className="flex flex-col gap-2">
            <h2 id="gaps-h" className="text-lg font-semibold">Common gaps</h2>
            <p className="text-sm text-muted-foreground">Key points missed by at least 30% of the students who were asked about them: worth covering in class.</p>
            {c.gaps.length === 0
              ? <p className="text-sm">No shared gaps yet.</p>
              : (
                <ul className="divide-y rounded-lg border bg-card shadow-layered-sm">
                  {c.gaps.map((g) => (
                    <li key={`${g.pattern}|${g.key_point}`} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-sm">
                      <span className="font-mono text-xs text-muted-foreground">{g.pattern}</span>
                      <span className="min-w-0 flex-1">{g.key_point}</span>
                      <span className="tabular-nums font-semibold">{g.missed} of {g.asked} missed</span>
                    </li>
                  ))}
                </ul>
              )}
          </section>

          <p className="flex items-start gap-2 text-xs text-muted-foreground">
            <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            Context shows each student&apos;s share of the repo&apos;s recent commits. It is context for your conversation, not evidence of who wrote the code.
          </p>
        </>
      )}
    </div>
  );
}
