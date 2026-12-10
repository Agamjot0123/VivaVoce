/** Total score ring (x / 16). */
export function ScoreRing({ score, max = 16 }: { score: number; max?: number }) {
  const r = 52;
  const c = 2 * Math.PI * r;
  const frac = Math.max(0, Math.min(1, score / max));
  const color = score >= 13 ? "var(--success)" : score >= 9 ? "var(--primary)" : score >= 5 ? "var(--warning)" : "var(--danger)";
  return (
    <div className="relative size-36" role="img" aria-label={`Score ${score} out of ${max}`}>
      <svg viewBox="0 0 120 120" className="-rotate-90" aria-hidden>
        <circle cx="60" cy="60" r={r} fill="none" stroke="var(--muted)" strokeWidth="10" />
        {/* the arc draws itself on mount (.score-ring-arc: --from → --to, skipped for reduced motion) */}
        <circle cx="60" cy="60" r={r} fill="none" stroke={color} strokeWidth="10" strokeLinecap="round"
          strokeDasharray={c} className="score-ring-arc" style={{ "--from": c, "--to": c * (1 - frac) } as React.CSSProperties} />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-4xl font-semibold tabular-nums">{score}</span>
        <span className="text-sm text-muted-foreground">/ {max}</span>
      </div>
    </div>
  );
}
