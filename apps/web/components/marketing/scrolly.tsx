"use client";

import { Check, FileText, MessageCircleQuestion, Mic } from "lucide-react";
import { AnimatePresence, motion, useMotionValueEvent, useScroll, useSpring } from "motion/react";
import { useRef, useState, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { CodeMock } from "./code-mock";
import { FILES_READ, SAMPLE_FILE, SAMPLE_QUESTIONS } from "./sample";

/* ---------------------------------------------------------------------------------------------
   Sticky scrollytelling: the steps scroll by on the right while the panel on the left stays pinned
   and swaps to the visual for the step in the middle of the screen. Scroll progress comes from
   motion's useScroll (native ScrollTimeline where available). Below lg, each step shows its own
   visual inline and nothing is pinned.
   --------------------------------------------------------------------------------------------- */

const stagger = { hidden: {}, show: { transition: { staggerChildren: 0.09, delayChildren: 0.1 } } };
const item = { hidden: { opacity: 0, y: 10 }, show: { opacity: 1, y: 0, transition: { duration: 0.4, ease: [0.16, 1, 0.3, 1] as const } } };

function Frame({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="flex h-full flex-col overflow-hidden rounded-2xl border bg-card shadow-layered-lg">
      <div className="flex items-center gap-1.5 border-b px-4 py-2.5">
        {[0, 1, 2].map((i) => <span key={i} className="size-2.5 rounded-full bg-muted-foreground/25" />)}
        <span className="ml-2 text-xs font-medium text-muted-foreground">{title}</span>
      </div>
      <motion.div variants={stagger} initial="hidden" animate="show" className="flex flex-1 flex-col gap-3 p-5">
        {children}
      </motion.div>
    </div>
  );
}

function ReadVisual() {
  return (
    <Frame title="Preparing your viva">
      <motion.p variants={item} className="text-sm font-semibold">Reading 23 files · 6-page report</motion.p>
      {FILES_READ.map((f) => (
        <motion.div key={f} variants={item} className="flex items-center gap-2 rounded-md border bg-background/60 px-3 py-2 font-mono text-xs">
          <Check className="size-3.5 text-success" aria-hidden /> {f}
        </motion.div>
      ))}
      <motion.p variants={item} className="mt-auto text-xs text-muted-foreground">Functions, routes and report sections become candidate questions.</motion.p>
    </Frame>
  );
}

function PlanVisual() {
  return (
    <Frame title="Question 1 of 8">
      <motion.span variants={item} className="w-fit rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-semibold text-[oklch(0.45_0.19_275)] dark:text-primary">Design</motion.span>
      <motion.p variants={item} className="text-lg font-medium leading-snug">{SAMPLE_QUESTIONS[0].text}</motion.p>
      <motion.p variants={item} className="font-mono text-xs text-muted-foreground">{SAMPLE_FILE} · L24–42</motion.p>
      <motion.div variants={item}><CodeMock /></motion.div>
    </Frame>
  );
}

function SpeakVisual() {
  return (
    <Frame title="Viva room">
      <motion.div variants={item} className="flex flex-col items-center gap-3 py-4">
        <motion.div aria-hidden className="size-24 rounded-full bg-primary shadow-[0_0_48px_-8px_var(--primary)]"
          animate={{ scale: [1, 1.14, 0.97, 1.1, 1] }} transition={{ duration: 2.2, repeat: Infinity }} />
        <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Listening</span>
      </motion.div>
      <motion.div variants={item} className="flex h-10 items-center gap-[3px]" aria-hidden>
        {Array.from({ length: 48 }, (_, i) => (
          <motion.span key={i} className="flex-1 rounded-full bg-primary/70" initial={{ height: "15%" }}
            animate={{ height: ["15%", `${25 + ((i * 53) % 75)}%`, "20%"] }}
            transition={{ duration: 0.9 + (i % 4) * 0.2, repeat: Infinity, repeatType: "mirror", delay: i * 0.02 }} />
        ))}
      </motion.div>
      <motion.p variants={item} className="rounded-md bg-muted/60 p-3 text-sm italic">
        “assign_token locks the latest token row with select for update, so two orders at the same moment are serialised…”
      </motion.p>
      <motion.div variants={item} className="mt-auto flex items-center gap-2 text-xs text-muted-foreground">
        <Mic className="size-3.5" aria-hidden /> Speak or type · up to 90 s per answer · Indian English
      </motion.div>
    </Frame>
  );
}

function FollowUpVisual() {
  return (
    <Frame title="Q2 · follow-up">
      <motion.div variants={item} className="max-w-[85%] rounded-2xl rounded-bl-sm border bg-background/60 p-3 text-sm">
        <span className="mb-1 block text-xs font-semibold text-muted-foreground">You said</span>
        “It just reconnects, the browser handles that, so it’s <mark className="rounded bg-warning/25 px-0.5 text-foreground">basically fine</mark>.”
      </motion.div>
      <motion.span variants={item} className="w-fit rounded-full bg-warning/20 px-2.5 py-0.5 text-xs font-semibold text-foreground">Vague — follow-up asked</motion.span>
      <motion.div variants={item} className="ml-auto max-w-[85%] rounded-2xl rounded-br-sm bg-primary p-3 text-sm text-primary-foreground">
        <MessageCircleQuestion className="mb-1 size-4" aria-hidden />
        You said the browser handles it — what exactly does Board.tsx show while the connection is down, and what happens to tokens served in that gap?
      </motion.div>
      <motion.p variants={item} className="mt-auto text-xs text-muted-foreground">At most 4 follow-ups per viva, and only with at least a minute left.</motion.p>
    </Frame>
  );
}

const CRITERIA = [["Design", 3], ["Walkthrough", 3.5], ["Trade-offs", 2.5], ["Failure modes", 1]] as const;

function ReportVisual() {
  const c = 2 * Math.PI * 40;
  return (
    <Frame title="Viva report">
      <motion.div variants={item} className="flex items-center gap-5">
        <svg viewBox="0 0 100 100" className="size-24 -rotate-90" aria-hidden>
          <circle cx="50" cy="50" r="40" fill="none" stroke="var(--muted)" strokeWidth="9" />
          <motion.circle cx="50" cy="50" r="40" fill="none" stroke="var(--primary)" strokeWidth="9" strokeLinecap="round"
            strokeDasharray={c} initial={{ strokeDashoffset: c }} animate={{ strokeDashoffset: c * (1 - 10 / 16) }}
            transition={{ duration: 1.2, ease: [0.16, 1, 0.3, 1], delay: 0.2 }} />
        </svg>
        <div>
          <p className="text-3xl font-semibold tabular-nums">10 <span className="text-base font-normal text-muted-foreground">/ 16</span></p>
          <p className="text-sm font-semibold">Solid, polish a few areas</p>
        </div>
      </motion.div>
      {CRITERIA.map(([name, v], i) => (
        <motion.div key={name} variants={item} className="flex flex-col gap-1">
          <div className="flex justify-between text-xs"><span className="font-semibold">{name}</span><span className="tabular-nums">{v} / 4</span></div>
          <div className="h-1.5 overflow-hidden rounded-full bg-muted">
            <motion.div className="h-full origin-left rounded-full bg-primary" initial={{ scaleX: 0 }} animate={{ scaleX: v / 4 }}
              transition={{ duration: 0.9, delay: 0.3 + i * 0.1, ease: [0.16, 1, 0.3, 1] }} />
          </div>
        </motion.div>
      ))}
      <motion.div variants={item} className="mt-auto flex items-start gap-2 rounded-md border p-3 text-xs">
        <FileText className="mt-0.5 size-3.5 shrink-0 text-primary" aria-hidden />
        <span><span className="font-semibold">Revise:</span> estimate_wait averages only 2 service times on a new counter — wait.py L8–30</span>
      </motion.div>
    </Frame>
  );
}

const STEPS = [
  { title: "It reads what you built", body: "Your repo's functions, routes and components, and your report's sections — fetched, parsed and mapped in under a minute.", Visual: ReadVisual },
  { title: "It plans 8 questions about your code", body: "Design, walkthrough, trade-off and failure questions — each pinned to a file and line range, never generic.", Visual: PlanVisual },
  { title: "It asks out loud, and listens", body: "A 7-minute spoken viva. The examiner reads each question aloud; you answer by voice or by typing.", Visual: SpeakVisual },
  { title: "It follows up when you're vague", body: "General answers get one pointed follow-up, quoting what you just said — the way a real examiner probes.", Visual: FollowUpVisual },
  { title: "Code decides the score", body: "Every mark is backed by a verified quote from your answer, and every missed point links to the lines to revise.", Visual: ReportVisual },
];

export function Scrolly() {
  const ref = useRef<HTMLDivElement>(null);
  const [active, setActive] = useState(0);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start 55%", "end 55%"] });
  const rail = useSpring(scrollYProgress, { stiffness: 120, damping: 30, restDelta: 0.001 });
  useMotionValueEvent(scrollYProgress, "change", (p) => {
    setActive(Math.min(STEPS.length - 1, Math.max(0, Math.floor(p * STEPS.length))));
  });
  const Active = STEPS[active].Visual;

  return (
    <div className="grid gap-10 lg:grid-cols-2 lg:gap-16">
      <div className="hidden lg:block">
        <div className="sticky top-24 h-[min(36rem,calc(100dvh-8rem))]">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div key={active} className="h-full"
              initial={{ opacity: 0, y: 24, scale: 0.98, filter: "blur(6px)" }}
              animate={{ opacity: 1, y: 0, scale: 1, filter: "blur(0px)" }}
              exit={{ opacity: 0, y: -16, scale: 0.98, filter: "blur(6px)" }}
              transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}>
              <Active />
            </motion.div>
          </AnimatePresence>
        </div>
      </div>

      <div ref={ref} className="relative">
        <div className="absolute top-0 bottom-0 left-[11px] hidden w-0.5 rounded-full bg-border lg:block" aria-hidden>
          <motion.div className="h-full w-full origin-top rounded-full bg-primary" style={{ scaleY: rail }} />
        </div>
        <ol>
          {STEPS.map(({ title, body, Visual }, i) => (
            <li key={title} className="flex flex-col justify-center gap-5 py-8 lg:min-h-[75dvh] lg:pl-12">
              <div className="flex items-start gap-4">
                <span className={cn("relative z-10 flex size-6 shrink-0 items-center justify-center rounded-full border-2 bg-background text-xs font-semibold tabular-nums transition-colors duration-300 lg:-ml-12",
                  i <= active ? "border-primary bg-primary text-primary-foreground" : "border-border text-muted-foreground")}>{i + 1}</span>
                <div>
                  {/* inactive steps are dimmed with colour, not opacity, so they keep AA contrast */}
                  <h3 className={cn("text-2xl font-semibold tracking-tight transition-colors duration-300 lg:text-3xl", i !== active && "lg:text-muted-foreground")}>{title}</h3>
                  <p className="mt-2 max-w-md text-muted-foreground lg:text-lg">{body}</p>
                </div>
              </div>
              <div className="h-[30rem] lg:hidden"><Visual /></div>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
