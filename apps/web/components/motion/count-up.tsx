"use client";

import { animate, useInView, useReducedMotion } from "motion/react";
import { useEffect, useRef } from "react";

/**
 * Counts from 0 to `to` the first time it scrolls into view. The final value is rendered on the
 * server and kept for reduced-motion users and screen readers (aria-label), so nothing is lost without JS.
 */
export function CountUp({ to, prefix = "", suffix = "", duration = 1.4, className }: {
  to: number; prefix?: string; suffix?: string; duration?: number; className?: string;
}) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true, amount: 0.6 });
  const reduce = useReducedMotion();
  useEffect(() => {
    const el = ref.current;
    if (!el || !inView || reduce) return;
    const controls = animate(0, to, {
      duration, ease: [0.16, 1, 0.3, 1],
      onUpdate: (v) => { el.textContent = `${prefix}${Math.round(v)}${suffix}`; },
    });
    return () => controls.stop();
  }, [inView, reduce, to, prefix, suffix, duration]);
  return (
    <span className={className}>
      <span className="sr-only">{`${prefix}${to}${suffix}`}</span>
      <span ref={ref} aria-hidden className="tabular-nums">{`${prefix}${to}${suffix}`}</span>
    </span>
  );
}
