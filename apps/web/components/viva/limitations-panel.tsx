import { Info } from "lucide-react";

/** Spec 3 §1.4 — fixed copy. */
export function LimitationsPanel() {
  return (
    <section aria-label="Limitations" className="rounded-lg border bg-muted/40 p-5">
      <p className="mb-2 flex items-center gap-2 text-sm font-semibold"><Info className="size-4" aria-hidden /> Limitations</p>
      <ul className="list-disc space-y-1 pl-6 text-sm text-muted-foreground">
        <li>Reads only public repos and the report you upload.</li>
        <li>Scores only what you said; every point has a quote.</li>
        <li>It&apos;s practice — your examiner decides your grade.</li>
      </ul>
    </section>
  );
}
