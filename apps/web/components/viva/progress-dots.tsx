import { cn } from "@/lib/utils";

export function ProgressDots({ total, current, followUps, isFollowUp }: {
  total: number; current: number; followUps: number[]; isFollowUp: boolean;
}) {
  return (
    <ol className="flex items-center gap-1.5" aria-label={`Question ${current} of ${total}${isFollowUp ? ", follow-up" : ""}`}>
      {Array.from({ length: total }, (_, i) => i + 1).map((n) => (
        <li key={n} className="flex items-center gap-1">
          <span className={cn("block size-2.5 rounded-full", n < current ? "bg-primary" : n === current ? "bg-primary ring-2 ring-primary/30" : "bg-muted-foreground/30")} />
          {followUps.includes(n) && <span className={cn("block size-1.5 rounded-full", n === current && isFollowUp ? "bg-warning" : "bg-warning/60")} />}
        </li>
      ))}
    </ol>
  );
}
