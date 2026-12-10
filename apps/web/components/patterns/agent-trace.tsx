"use client";

import { AlertTriangle, CheckCircle2, Loader2, XCircle } from "lucide-react";
import { motion } from "motion/react";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/skeleton";
import type { JobEvent } from "@/lib/sse";

type Row = { step: string; label: string; status: JobEvent["status"]; ms?: number };

/** Spec 0 §5.5 — collapse events to one row per step (latest status wins; warnings are their own rows). */
function rows(events: JobEvent[]): Row[] {
  const out: Row[] = [];
  for (const e of events) {
    if (e.status === "warning" || e.status === "failed") {
      out.push({ step: `${e.step}-${e.seq}`, label: e.label, status: e.status });
      continue;
    }
    const existing = out.find((r) => r.step === e.step);
    const ms = typeof e.detail?.ms === "number" ? (e.detail.ms as number) : undefined;
    if (existing) Object.assign(existing, { label: e.label, status: e.status, ms });
    else out.push({ step: e.step, label: e.label, status: e.status, ms });
  }
  return out;
}

const icon = (s: Row["status"]) => {
  if (s === "done") return <CheckCircle2 aria-label="Done" className="size-4 text-success" />;
  if (s === "warning") return <AlertTriangle aria-label="Warning" className="size-4 text-warning" />;
  if (s === "failed") return <XCircle aria-label="Failed" className="size-4 text-danger" />;
  return <Loader2 aria-label="In progress" className="size-4 animate-spin text-primary" />;
};

export function AgentTrace({ events, done, compact, title = "What VivaVoce is doing" }: {
  events: JobEvent[]; done: "succeeded" | "failed" | null; compact?: boolean; title?: string;
}) {
  const all = rows(events);
  const list = compact ? all.slice(-3) : all;
  const last = [...events].reverse().find((e) => typeof e.detail?.progress === "number");
  const progress = done === "succeeded" ? 100 : ((last?.detail?.progress as number) ?? (events.length ? 5 : 0));
  return (
    <Card className="overflow-hidden">
      <Progress value={progress} label="Progress" className="rounded-none" />
      <div className="p-4">
        <p className="mb-3 text-sm font-semibold text-muted-foreground">{title}</p>
        <ol className="flex flex-col gap-2" aria-live="polite">
          {list.map((r, i) => (
            <motion.li key={r.step} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2, delay: Math.min(i, 8) * 0.04, ease: [0.2, 0, 0, 1] }}
              className="flex items-center gap-3 text-sm">
              {icon(r.status)}
              <span className={r.status === "failed" ? "text-danger" : ""}>{r.label}</span>
              {r.ms !== undefined && <span className="ml-auto tabular-nums text-xs text-muted-foreground">{(r.ms / 1000).toFixed(1)} s</span>}
            </motion.li>
          ))}
          {!list.length && <li className="flex items-center gap-3 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" /> Starting…</li>}
        </ol>
      </div>
    </Card>
  );
}
