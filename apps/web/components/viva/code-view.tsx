"use client";

import { useEffect, useState } from "react";

const NONE: number[] = [];

/** Cited code with syntax highlighting (shiki, high-contrast GitHub themes for WCAG AA), real line numbers. */
export function CodeView({ code, lang, start = 1, highlight = NONE }: { code: string; lang?: string | null; start?: number; highlight?: number[] }) {
  const [html, setHtml] = useState<string | null>(null);
  useEffect(() => {
    let alive = true;
    import("shiki").then(async ({ codeToHtml }) => {
      const out = await codeToHtml(code, {
        lang: lang && lang !== "text" ? lang : "text",
        // both palettes in one render; `.dark .shiki` switches to --shiki-dark (globals.css), so theme changes need no re-highlight
        themes: { light: "github-light-high-contrast", dark: "github-dark-high-contrast" },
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

const words = (ident: string) => ident.replace(/_/g, " ").replace(/(?<=[a-z0-9])(?=[A-Z])/g, " ").toLowerCase().split(/\s+/).filter(Boolean);

/** Live S4 pointer: lines whose compound identifiers (snake_case / camelCase) the student has named, spaced or
 *  joined. Mirrors `mentioned()` in apps/api/app/domain/viva/pointer.py, which marks the report's evidence code. */
export function mentionedLines(code: string, start: number, text: string): number[] {
  const spoken = ` ${(text.toLowerCase().match(/[a-z0-9]+/g) ?? []).join(" ")} `;
  if (!spoken.trim()) return NONE;
  return code.split("\n").flatMap((line, i) => (line.match(/\b[A-Za-z_][A-Za-z0-9_]*\b/g) ?? []).some((id) => {
    const w = words(id);
    return w.length >= 2 && (spoken.includes(` ${w.join(" ")} `) || spoken.includes(` ${w.join("")} `));
  }) ? [start + i] : []);
}
