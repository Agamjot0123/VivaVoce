"use client";

import { Mic, Square } from "lucide-react";
import { cn } from "@/lib/utils";

/** Spec 0 §5.5 VoiceButton, extended per D16 with toggle mode and a 90 s ring timer. Presentational:
 *  the room owns the recorder (lib/viva/recorder.ts) so it can auto-start after the countdown. */
export function VoiceButton({ recording, elapsed, maxSeconds = 90, level, onToggle, disabled }: {
  recording: boolean; elapsed: number; maxSeconds?: number; level: number; onToggle: () => void; disabled?: boolean;
}) {
  const r = 52;
  const c = 2 * Math.PI * r;
  const frac = Math.min(1, elapsed / maxSeconds);
  const left = Math.max(0, Math.ceil(maxSeconds - elapsed));
  return (
    <div className="flex flex-col items-center gap-2">
      <div className="relative size-32">
        <svg viewBox="0 0 120 120" className="absolute inset-0 -rotate-90" aria-hidden>
          <circle cx="60" cy="60" r={r} fill="none" stroke="var(--muted)" strokeWidth="6" />
          <circle cx="60" cy="60" r={r} fill="none" stroke={left <= 10 ? "var(--danger)" : "var(--primary)"} strokeWidth="6"
            strokeDasharray={c} strokeDashoffset={c * (1 - frac)} strokeLinecap="round" />
        </svg>
        {recording && (
          <span aria-hidden className="absolute inset-3 rounded-full bg-danger/30 transition-transform duration-75 motion-reduce:hidden"
            style={{ transform: `scale(${1 + level * 0.18})` }} />
        )}
        <button type="button" onClick={onToggle} disabled={disabled}
          aria-label={recording ? "Stop recording (Space)" : "Start recording (Space)"} aria-pressed={recording}
          className={cn("absolute inset-3 flex items-center justify-center rounded-full transition-transform duration-150",
            recording ? "bg-danger text-white" : "bg-primary text-primary-foreground", "disabled:opacity-50")}>
          {recording ? <Square className="size-8" fill="currentColor" /> : <Mic className="size-9" />}
        </button>
      </div>
      <p className="text-sm tabular-nums text-muted-foreground" aria-live="off">
        {recording ? `Recording · ${left}s left · tap or Space to stop` : "Tap or press Space to answer"}
      </p>
    </div>
  );
}
