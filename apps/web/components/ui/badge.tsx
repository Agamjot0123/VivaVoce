import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

type Tone = "neutral" | "primary" | "success" | "warning" | "danger" | "info";
// Text shades are darker than the status colours so tinted badges keep ≥ 4.5:1 contrast (axe, Spec 0 §5.8).
const tones: Record<Tone, string> = {
  neutral: "bg-muted text-foreground",
  primary: "bg-primary/12 text-[oklch(0.45_0.19_275)] dark:text-primary",
  success: "bg-success/15 text-[oklch(0.42_0.11_150)] dark:text-[oklch(0.80_0.14_150)]",
  warning: "bg-warning/20 text-[oklch(0.45_0.12_75)] dark:text-warning",
  danger: "bg-danger/12 text-[oklch(0.48_0.19_27)] dark:text-[oklch(0.78_0.14_27)]",
  info: "bg-info/12 text-[oklch(0.45_0.12_240)] dark:text-[oklch(0.80_0.10_240)]",
};

export const Badge = ({ className, tone = "neutral", ...p }: HTMLAttributes<HTMLSpanElement> & { tone?: Tone }) => (
  <span className={cn("inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-semibold", tones[tone], className)} {...p} />
);
