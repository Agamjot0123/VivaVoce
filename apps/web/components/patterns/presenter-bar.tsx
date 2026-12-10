"use client";

import { RotateCcw } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect } from "react";
import { useStorageFlag } from "@/lib/storage-flag";
import { toast } from "sonner";
import { demoReset } from "@/lib/api/hooks";
import { DEMO_BEATS } from "@/lib/demo";

/** Spec 0 §5.5 — visible with ?demo=1 (remembered in localStorage). Keys 1–8 jump, Shift+R resets. */
export function PresenterBar() {
  const router = useRouter();
  const params = useSearchParams();
  const [stored, setStored] = useStorageFlag("presenter", "local");
  const on = params.get("demo") === "1" || (stored && params.get("demo") !== "0");

  useEffect(() => {
    if (params.get("demo") === "1") setStored(true);
    if (params.get("demo") === "0") setStored(false);
  }, [params, setStored]);

  const resetDemo = useCallback(async () => {
    await demoReset();
    toast.success("Demo data reset");
    router.push("/vivas");
  }, [router]);

  useEffect(() => {
    if (!on) return;
    const onKey = async (e: KeyboardEvent) => {
      const t = e.target as HTMLElement;
      if (t.closest("input, textarea, [contenteditable]") || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.shiftKey && e.key.toLowerCase() === "r") {
        await resetDemo();
        return;
      }
      const beat = DEMO_BEATS.find((b) => b.key === e.key);
      if (beat && !e.shiftKey) router.push(beat.href);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [on, router, resetDemo]);

  if (!on) return null;
  return (
    <nav aria-label="Presenter" className="no-print fixed bottom-4 left-1/2 z-50 flex -translate-x-1/2 items-center gap-1 rounded-full border bg-card/95 px-2 py-1 shadow-lg backdrop-blur">
      {DEMO_BEATS.map((b) => (
        <button key={b.key} type="button" title={b.label} onClick={() => router.push(b.href)}
          className="size-7 rounded-full text-xs font-semibold hover:bg-muted">{b.key}</button>
      ))}
      <button type="button" title="Reset demo (Shift+R)" aria-label="Reset demo"
        onClick={() => void resetDemo()}
        className="flex size-7 items-center justify-center rounded-full hover:bg-muted"><RotateCcw className="size-3.5" /></button>
    </nav>
  );
}
