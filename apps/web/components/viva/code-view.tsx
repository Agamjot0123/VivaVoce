"use client";

import { useEffect, useState } from "react";

const NONE: number[] = [];

/** Cited code with syntax highlighting (shiki, high-contrast GitHub themes for WCAG AA), real line numbers. */
export function CodeView({ code, lang, start = 1, highlight = NONE }: { code: string; lang?: string | null; start?: number; highlight?: number[] }) {
  const [html, setHtml] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    import("shiki").then(async ({ codeToHtml }) => {
      const dark = window.matchMedia("(prefers-color-scheme: dark)").matches;
      const out = await codeToHtml(code, {
        lang: lang && lang !== "text" ? lang : "text",
        theme: dark ? "github-dark-high-contrast" : "github-light-high-contrast",
        transformers: [{ line(node, line) { if (highlight.includes(start + line - 1)) this.addClassToHast(node, "hl"); } }],
      }).catch(() => null);
      if (alive) setHtml(out);
    });
    return () => { alive = false; };
  }, [code, lang, start, highlight]);
  const lines = code.split("\n");
  return (
    <div className="flex overflow-x-auto rounded-md border bg-card font-mono text-[0.8125rem] leading-[1.55]">
      <pre aria-hidden className="select-none border-r px-2 py-3 text-right text-muted-foreground">
        {lines.map((_, i) => <div key={i} className={highlight.includes(start + i) ? "font-semibold text-primary" : undefined}>{start + i}</div>)}
      </pre>
      {html
        ? <div className="min-w-0 flex-1 px-3 py-3 [&_pre]:!m-0 [&_pre]:!p-0" dangerouslySetInnerHTML={{ __html: html }} />
        : <pre className="min-w-0 flex-1 px-3 py-3">{code}</pre>}
    </div>
  );
}
