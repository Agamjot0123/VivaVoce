import { AlertTriangle, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { ApiError } from "@/lib/api/client";

export function EmptyState({ icon: Icon, title, body, action }: { icon: LucideIcon; title: string; body: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-lg border border-dashed p-10 text-center">
      <div className="rounded-full bg-muted p-3"><Icon className="size-6 text-muted-foreground" aria-hidden /></div>
      <p className="font-semibold">{title}</p>
      <p className="text-sm text-muted-foreground">{body}</p>
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const p = (error as ApiError)?.problem;
  return (
    <div role="alert" className="flex flex-col items-center gap-2 rounded-lg border border-danger/40 p-8 text-center">
      <AlertTriangle className="size-6 text-danger" aria-hidden />
      <p className="font-semibold">{p?.title ?? "Something went wrong"}</p>
      {p?.detail && <p className="text-sm text-muted-foreground">{p.detail}</p>}
      {onRetry && <Button variant="outline" size="sm" onClick={onRetry}>Retry</Button>}
      {p?.request_id && <p className="text-xs text-muted-foreground">Ref: {p.request_id}</p>}
    </div>
  );
}

export function LoadingCards({ count = 3, variant = "card" }: { count?: number; variant?: "card" | "row" }) {
  return (
    <div className="flex flex-col gap-3" aria-busy="true" aria-label="Loading">
      {Array.from({ length: count }, (_, i) => <Skeleton key={i} className={variant === "card" ? "h-28" : "h-12"} />)}
    </div>
  );
}
