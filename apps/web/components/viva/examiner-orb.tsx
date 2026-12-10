"use client";

import { cn } from "@/lib/utils";

/** Spec 3 §2.4 — 96 px accent circle; pulses with audio amplitude while speaking, static while listening. */
export function ExaminerOrb({ level, speaking, listening }: { level: number; speaking: boolean; listening: boolean }) {
  const scale = speaking ? 1 + Math.min(0.35, level * 0.6) : 1;
  return (
    <div className="flex flex-col items-center gap-2" aria-hidden>
      <div className="relative flex size-28 items-center justify-center">
        {listening && <span className="absolute inset-0 animate-ping rounded-full bg-primary/20 motion-reduce:animate-none" />}
        <div className="size-24 rounded-full bg-primary shadow-[0_0_40px_-8px_var(--primary)] transition-transform duration-75 motion-reduce:transition-none"
          style={{ transform: `scale(${scale})` }} />
      </div>
      <span className={cn("text-xs font-semibold uppercase tracking-wider text-muted-foreground")}>
        {speaking ? "Examiner speaking" : listening ? "Listening" : "Examiner"}
      </span>
    </div>
  );
}
