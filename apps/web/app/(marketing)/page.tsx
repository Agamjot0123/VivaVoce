import { ArrowRight, BookOpenCheck, Gauge, GitBranch, Languages, NotebookPen, Quote, WifiOff } from "lucide-react";
import Link from "next/link";
import { HeroDemo } from "@/components/marketing/hero-demo";
import { LitCopy } from "@/components/marketing/lit-copy";
import { SAMPLE_QUESTIONS } from "@/components/marketing/sample";
import { Scrolly } from "@/components/marketing/scrolly";
import { CountUp } from "@/components/motion/count-up";
import { buttonClass } from "@/components/ui/button";
import { LimitationsPanel } from "@/components/viva/limitations-panel";
import { ThemePicker } from "@/components/patterns/theme-picker";
import { BRAND } from "@/lib/brand";
import { cn } from "@/lib/utils";

const BUILT_WITH = ["Gemini", "Groq Whisper", "Sarvam bulbul", "FastAPI", "Next.js 16", "React 19", "PostgreSQL",
  "Python", "TypeScript", "JavaScript", "Java", "Go", "Web Speech API", "Server-Sent Events"];

const TONE: Record<string, string> = {
  primary: "bg-primary/10 text-primary-text",
  info: "bg-info/15 text-foreground",
  warning: "bg-warning/20 text-foreground",
  danger: "bg-danger/15 text-foreground",
};

const FEATURES = [
  { icon: Quote, title: "Every mark has a quote", body: "A key point only counts when a quote from your own answer backs it — checked by code, not trusted from the AI.", span: "md:col-span-2" },
  { icon: Gauge, title: "Real viva pressure", body: "7 minutes, 8 questions, a clock that keeps going.", span: "" },
  { icon: NotebookPen, title: "Examiner's notes", body: "In demo mode, watch the expected points tick off live as you speak.", span: "" },
  { icon: GitBranch, title: "Revise from the source", body: "Missed points link straight to the exact lines on GitHub, at the commit you were examined on.", span: "md:col-span-2" },
  { icon: BookOpenCheck, title: "Practice or exam", body: "Practice shows topics and one hint per question; exam shows nothing in advance.", span: "" },
  { icon: Languages, title: "Indian English first", body: "Speech recognition tuned for en-IN, with typed answers always available.", span: "" },
  { icon: WifiOff, title: "Runs with no API keys", body: "Deterministic fallbacks for every AI step — the full demo works offline.", span: "" },
];

export default function Landing() {
  return (
    <div className="flex min-h-dvh flex-col">
      <div className="scroll-progress" aria-hidden />
      <header className="header-solidify sticky top-0 z-50">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-3">
          <span className="flex items-center gap-2 font-semibold">
            <span className="flex size-7 items-center justify-center rounded-full bg-primary text-xs text-primary-foreground">VV</span>
            {BRAND.name}
          </span>
          <nav aria-label="Sections" className="hidden items-center gap-6 text-sm text-muted-foreground md:flex">
            <a href="#how" className="hover:text-foreground">How it works</a>
            <a href="#questions" className="hover:text-foreground">Questions</a>
            <a href="#features" className="hover:text-foreground">Features</a>
          </nav>
          <div className="flex items-center gap-1">
            <ThemePicker />
            <Link href="/login" className={buttonClass("outline", "sm")}>Sign in</Link>
          </div>
        </div>
      </header>

      <main className="flex flex-1 flex-col">
        {/* ── Hero ─────────────────────────────────────────────────────────────── */}
        <section className="bg-grain relative overflow-hidden">
          <div className="bg-dot-grid pointer-events-none absolute inset-0" aria-hidden />
          <div className="aurora pointer-events-none absolute inset-0" aria-hidden />
          <div className="relative mx-auto grid w-full max-w-6xl items-center gap-12 px-6 pt-14 pb-20 lg:grid-cols-[1.05fr_1fr] lg:pt-20 lg:pb-28">
            <div className="flex flex-col gap-6">
              <p className="rise flex w-fit items-center gap-2 rounded-full border bg-card/70 px-3 py-1 text-xs font-semibold backdrop-blur">
                <span className="size-1.5 rounded-full bg-success" aria-hidden /> {BRAND.tagline}
              </p>
              <h1 className="rise text-4xl font-semibold tracking-tight sm:text-5xl lg:text-6xl" style={{ "--i": 1 } as React.CSSProperties}>
                Practise your viva with an examiner that <span className="text-gradient">has read your code.</span>
              </h1>
              <p className="rise max-w-xl text-lg text-muted-foreground" style={{ "--i": 2 } as React.CSSProperties}>
                Share your repo and report. VivaVoce asks 8 spoken questions about what you actually built, follows up when
                you&apos;re vague, and shows exactly where you lost marks.
              </p>
              <div className="rise flex flex-wrap gap-3" style={{ "--i": 3 } as React.CSSProperties}>
                <span className="glow-border rounded-lg">
                  <Link href="/login" className={cn(buttonClass("primary", "lg"), "group shadow-layered-md")}>
                    Try the live demo <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden />
                  </Link>
                </span>
                <a href="#how" className={buttonClass("outline", "lg")}>How it works</a>
              </div>
            </div>
            <div className="parallax rise" style={{ "--i": 2, "--parallax": "1.5rem" } as React.CSSProperties}>
              <HeroDemo />
            </div>
          </div>
        </section>

        {/* ── Marquee ──────────────────────────────────────────────────────────── */}
        <section aria-label="Built with" className="border-y bg-muted/30 py-5">
          <div className="marquee mx-auto max-w-6xl">
            <div className="marquee-track">
              {[0, 1].map((copy) => (
                <ul key={copy} className="flex shrink-0 gap-3" aria-hidden={copy === 1 || undefined}>
                  {BUILT_WITH.map((b) => (
                    <li key={b} className="rounded-full border bg-card px-4 py-1.5 text-sm whitespace-nowrap">{b}</li>
                  ))}
                </ul>
              ))}
            </div>
          </div>
        </section>

        {/* ── Scroll-lit statement ─────────────────────────────────────────────── */}
        <section className="mx-auto w-full max-w-4xl px-6 py-24 lg:py-36">
          <LitCopy className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl lg:text-5xl"
            text="Most vivas test whether you can recite. VivaVoce tests whether you built it — every question points at a line of your code, and every mark is backed by a quote from what you said." />
        </section>

        {/* ── Scrollytelling ───────────────────────────────────────────────────── */}
        <section id="how" className="mx-auto w-full max-w-6xl px-6 pb-16">
          <p className="reveal text-sm font-semibold text-primary">How it works</p>
          <h2 className="reveal mt-2 max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">From repository to report in five steps.</h2>
          <div className="mt-6"><Scrolly /></div>
        </section>

        {/* ── Pinned horizontal gallery (pure CSS scroll-driven) ───────────────── */}
        <section id="questions" className="hscroll bg-muted/30">
          <div className="hscroll-sticky py-16">
            <div className="mx-auto mb-8 w-full max-w-6xl px-6">
              <p className="text-sm font-semibold text-primary">Questions</p>
              <h2 className="mt-2 max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">Not “explain your project”. Questions only your code can answer.</h2>
            </div>
            <ul className="hscroll-track focus-visible:outline-offset-[-2px]" tabIndex={0} aria-label="Example questions from the sample project">
              {SAMPLE_QUESTIONS.map((q, i) => (
                <li key={q.text} className="spotlight flex min-h-64 flex-col gap-4 rounded-2xl border bg-card p-6 shadow-layered-md">
                  <div className="flex items-center justify-between">
                    <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-semibold", TONE[q.tone])}>{q.category}</span>
                    <span className="font-mono text-xs text-muted-foreground">Q{i + 1}</span>
                  </div>
                  <p className="text-xl leading-snug font-medium">{q.text}</p>
                  <p className="mt-auto font-mono text-xs text-muted-foreground">{q.source}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* ── Impact numbers ───────────────────────────────────────────────────── */}
        <section className="mx-auto grid w-full max-w-6xl gap-4 px-6 py-24 sm:grid-cols-3">
          {[
            { value: <><CountUp to={8} /> of 8</>, label: "questions cite a specific file and line range of your code" },
            { value: <CountUp to={100} suffix="%" />, label: "of scored points are backed by a quote from your answer" },
            { value: <>~<CountUp to={3} /> min</>, label: "instructor time to review a viva, down from ~15 (our estimate)" },
          ].map((m, i) => (
            <div key={i} className="reveal-scale spotlight rounded-2xl border bg-card p-6 shadow-layered-sm">
              <p className="text-5xl font-semibold tracking-tight text-primary">{m.value}</p>
              <p className="mt-2 text-sm">{m.label}</p>
            </div>
          ))}
        </section>

        {/* ── Bento ────────────────────────────────────────────────────────────── */}
        <section id="features" className="mx-auto w-full max-w-6xl px-6 pb-24">
          <p className="reveal text-sm font-semibold text-primary">Features</p>
          <h2 className="reveal mt-2 max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">Built like an examiner, scored like a rubric.</h2>
          <ul className="mt-10 grid gap-4 md:grid-cols-3">
            {FEATURES.map(({ icon: Icon, title, body, span }) => (
              <li key={title} className={cn("reveal spotlight group flex flex-col gap-3 rounded-2xl border bg-card p-6 shadow-layered-sm transition-shadow hover:shadow-layered-md", span)}>
                <span className="flex size-10 items-center justify-center rounded-xl bg-primary/10 text-primary transition-transform duration-300 [transition-timing-function:var(--ease-spring)] group-hover:scale-110 group-hover:-rotate-6">
                  <Icon className="size-5" aria-hidden />
                </span>
                <h3 className="text-lg font-semibold">{title}</h3>
                <p className="text-sm text-muted-foreground">{body}</p>
              </li>
            ))}
          </ul>
        </section>

        {/* ── Closing CTA ──────────────────────────────────────────────────────── */}
        <section className="mx-auto w-full max-w-6xl px-6 pb-20">
          <div className="reveal-clip bg-grain relative overflow-hidden rounded-3xl bg-primary px-8 py-14 text-center text-primary-foreground shadow-layered-lg">
            <div className="bg-dot-grid pointer-events-none absolute inset-0 opacity-40" aria-hidden />
            <h2 className="relative text-3xl font-semibold tracking-tight sm:text-4xl">Your viva is in a week. Rehearse it today.</h2>
            <p className="relative mx-auto mt-3 max-w-xl opacity-90">The demo uses a real sample project — no sign-up, no API keys, about seven minutes.</p>
            <Link href="/login" className={cn(buttonClass("outline", "lg"), "relative mt-8 border-transparent bg-background text-foreground hover:bg-background/90")}>
              Start the demo viva <ArrowRight className="size-4" aria-hidden />
            </Link>
          </div>
          <div className="mt-12"><LimitationsPanel /></div>
        </section>
      </main>
      <footer className="border-t px-6 py-6 text-center text-sm text-muted-foreground">
        {BRAND.name} · Demo uses synthetic data · Practice score — not an official grade
      </footer>
    </div>
  );
}
