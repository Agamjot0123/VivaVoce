"use client";

import { FileCode2 } from "lucide-react";
import { motion } from "motion/react";
import { CodeMock } from "./code-mock";
import { SAMPLE_FILE, SAMPLE_QUESTIONS } from "./sample";

const words = SAMPLE_QUESTIONS[0].text.split(" ");

/** The hero's "live" viva card: the examiner speaks the question word by word, then listens. */
export function HeroDemo() {
  return (
    <div className="glow-border rounded-2xl">
      <div className="flex flex-col gap-4 rounded-2xl border bg-card p-5 shadow-layered-lg">
        <div className="flex items-center justify-between text-xs">
          <span className="flex items-center gap-2 font-semibold">
            <span className="relative flex size-2.5">
              <span className="absolute inset-0 animate-ping rounded-full bg-danger/60 motion-reduce:animate-none" />
              <span className="relative size-2.5 rounded-full bg-danger" />
            </span>
            Viva in progress
          </span>
          <span className="font-mono text-muted-foreground">Q1 of 8 · 6:42</span>
        </div>

        <div className="flex items-start gap-4">
          <motion.div aria-hidden className="mt-1 size-11 shrink-0 rounded-full bg-primary shadow-[0_0_32px_-6px_var(--primary)]"
            animate={{ scale: [1, 1.12, 0.98, 1.08, 1] }} transition={{ duration: 2.4, repeat: Infinity, ease: "easeInOut" }} />
          <p className="text-lg leading-snug font-medium">
            {words.map((w, i) => (
              <motion.span key={i} className="inline-block whitespace-pre"
                initial={{ opacity: 0, y: 6, filter: "blur(4px)" }} animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                transition={{ delay: 0.4 + i * 0.07, duration: 0.35 }}>
                {w}{" "}
              </motion.span>
            ))}
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs text-muted-foreground">
          <FileCode2 className="size-3.5" aria-hidden />
          <span className="font-mono">{SAMPLE_FILE}</span>
          <span className="rounded bg-muted px-1.5 py-0.5 font-mono">L24–42</span>
        </div>
        <CodeMock />

        <div className="flex items-center gap-3 rounded-lg border bg-background/60 px-3 py-2">
          <span className="text-xs font-semibold text-muted-foreground">Listening</span>
          <div className="flex h-6 flex-1 items-center gap-[3px]" aria-hidden>
            {Array.from({ length: 36 }, (_, i) => (
              <motion.span key={i} className="w-[3px] flex-1 rounded-full bg-primary/70"
                initial={{ height: "20%" }}
                animate={{ height: ["20%", `${30 + ((i * 37) % 70)}%`, "25%"] }}
                transition={{ duration: 1.1 + (i % 5) * 0.15, repeat: Infinity, repeatType: "mirror", delay: 1.8 + i * 0.03 }} />
            ))}
          </div>
          <span className="font-mono text-xs tabular-nums text-muted-foreground">0:14</span>
        </div>
      </div>
    </div>
  );
}
