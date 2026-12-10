import { cn } from "@/lib/utils";
import { SAMPLE_CODE, SAMPLE_HL, SAMPLE_LINES } from "./sample";

/** Lightweight code block for marketing mocks (no shiki): line numbers + highlighted range. */
export function CodeMock({ className }: { className?: string }) {
  return (
    <pre className={cn("overflow-hidden rounded-md border bg-muted/40 py-2 font-mono text-[11.5px] leading-[1.6]", className)}>
      {SAMPLE_CODE.map((line, i) => {
        const n = SAMPLE_LINES[i];
        const hl = n !== null && n >= SAMPLE_HL[0] && n <= SAMPLE_HL[1];
        return (
          <div key={i} className={cn("flex gap-3 px-3", hl && "bg-primary/10 shadow-[inset_2px_0_0_var(--primary)]")}>
            <span className="w-5 shrink-0 text-right text-muted-foreground select-none">{n ?? "⋮"}</span>
            <span className="whitespace-pre">{line}</span>
          </div>
        );
      })}
    </pre>
  );
}
