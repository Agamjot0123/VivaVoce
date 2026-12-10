import { cn } from "@/lib/utils";

export const Skeleton = ({ className }: { className?: string }) => (
  <div aria-hidden className={cn("animate-pulse rounded-md bg-muted", className)} />
);

export const Progress = ({ value, className, label }: { value: number; className?: string; label?: string }) => (
  <div role="progressbar" aria-label={label} aria-valuenow={Math.round(value)} aria-valuemin={0} aria-valuemax={100}
    className={cn("h-1.5 w-full overflow-hidden rounded-full bg-muted", className)}>
    <div className="h-full bg-primary transition-[width] duration-250" style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
  </div>
);
