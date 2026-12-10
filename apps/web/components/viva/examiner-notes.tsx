"use client";

import { CheckCircle2, Circle } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api/client";
import type { AssessmentOut, VivaDetail } from "@/lib/api/hooks";

/** Spec 3 §2.4 — judges' panel: expected key points tick green with the matched quote (demo mode only, D28). */
export function ExaminerNotes({ vivaId, questionId, assessment }: { vivaId: string; questionId?: string; assessment: AssessmentOut | null }) {
  const { data } = useQuery({
    queryKey: ["notes", vivaId, questionId],
    queryFn: () => api<VivaDetail>(`/api/v1/vivas/${vivaId}?notes=1`),
    enabled: !!questionId,
  });
  const kps = data?.current_question?.key_points ?? [];
  const covered = new Map((assessment?.covered ?? []).map((c) => [c.key_point_id, c]));
  return (
    <aside aria-label="Examiner's notes" className="flex flex-col gap-3">
      <p className="text-sm font-semibold">Examiner&apos;s notes</p>
      <p className="text-xs text-muted-foreground">What a strong answer to this question contains.</p>
      <ul className="flex flex-col gap-3">
        {kps.map((k) => {
          const c = covered.get(k.id);
          const ok = !!c?.covered;
          return (
            <li key={k.id} className="flex gap-2 text-sm">
              {ok ? <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-label="Covered" /> : <Circle className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-label="Not covered yet" />}
              <div>
                <p className={ok ? "" : "text-muted-foreground"}>{k.text}</p>
                {ok && c?.quote && <p className="mt-1 border-l-2 border-success pl-2 text-xs italic">“{c.quote}”</p>}
              </div>
            </li>
          );
        })}
        {!kps.length && <li className="text-sm text-muted-foreground">Key points appear here in demo mode.</li>}
      </ul>
    </aside>
  );
}
