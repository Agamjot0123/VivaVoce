import { CheckCircle2, CircleDashed, CircleSlash, FileCode2, FileText, HelpCircle, Loader2, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";

const CATEGORY_LABEL: Record<string, string> = {
  design: "Design", walkthrough: "Walkthrough", tradeoff: "Trade-off", failure: "Failure mode",
};
export const CRITERION_LABEL: Record<string, string> = {
  design: "Design", walkthrough: "Walkthrough", tradeoff: "Trade-offs", failure: "Failure modes",
};

export const CategoryChip = ({ category }: { category: string }) => <Badge tone="primary">{CATEGORY_LABEL[category] ?? category}</Badge>;

export function SourceChip({ source }: { source: { kind: string; label: string } }) {
  const Icon = source.kind === "code" ? FileCode2 : FileText;
  return (
    <Badge className="max-w-full font-mono font-normal"><Icon className="size-3 shrink-0" aria-hidden /><span className="truncate">{source.label}</span></Badge>
  );
}

const CLS: Record<string, { tone: "success" | "warning" | "danger" | "neutral" | "info"; label: string; Icon: typeof CheckCircle2 }> = {
  specific: { tone: "success", label: "Specific", Icon: CheckCircle2 },
  vague: { tone: "warning", label: "Vague", Icon: HelpCircle },
  wrong: { tone: "danger", label: "Wrong", Icon: XCircle },
  no_answer: { tone: "neutral", label: "No answer", Icon: CircleDashed },
  skipped: { tone: "neutral", label: "Skipped", Icon: CircleSlash },
};

export function ClassificationBadge({ value }: { value?: string | null }) {
  if (!value) return null;
  const c = CLS[value] ?? CLS.no_answer;
  return <Badge tone={c.tone}><c.Icon className="size-3" aria-hidden />{c.label}</Badge>;
}

const STATUS: Record<string, { tone: "success" | "warning" | "danger" | "neutral" | "info" | "primary"; label: string }> = {
  preparing: { tone: "info", label: "Preparing" }, ready: { tone: "primary", label: "Ready" },
  in_progress: { tone: "warning", label: "In progress" }, scoring: { tone: "info", label: "Scoring" },
  completed: { tone: "success", label: "Completed" }, failed: { tone: "danger", label: "Failed" },
};

export function StatusBadge({ status }: { status: string }) {
  const s = STATUS[status] ?? { tone: "neutral" as const, label: status };
  const Icon = status === "completed" ? CheckCircle2 : status === "failed" ? XCircle : status === "ready" ? CheckCircle2 : Loader2;
  return <Badge tone={s.tone}><Icon className={`size-3 ${["preparing", "scoring"].includes(status) ? "animate-spin" : ""}`} aria-hidden />{s.label}</Badge>;
}
