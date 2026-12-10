"use client";

import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";
import { cn } from "@/lib/utils";

/** Native <dialog>: focus trap, Esc to close and backdrop come from the browser. */
export function Dialog({ open, onClose, title, children, side, className }: {
  open: boolean; onClose: () => void; title: string; children: ReactNode; side?: "right" | "bottom"; className?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => e.target === ref.current && onClose()}
      aria-label={title}
      className={cn(
        "bg-card text-foreground backdrop:bg-black/40 p-0 shadow-xl",
        side === "right" && "m-0 ml-auto h-dvh max-h-dvh w-full max-w-xl rounded-none border-l",
        side === "bottom" && "mx-0 mb-0 mt-auto w-full max-w-none rounded-t-xl",
        !side && "m-auto w-[min(32rem,calc(100%-2rem))] rounded-lg border",
        className,
      )}
    >
      <div className="flex items-center justify-between border-b px-4 py-3">
        <h2 className="text-base font-semibold">{title}</h2>
        <button type="button" onClick={onClose} aria-label="Close" className="rounded-md p-1 hover:bg-muted">
          <X className="size-4" />
        </button>
      </div>
      <div className="max-h-[calc(100dvh-4rem)] overflow-auto p-4">{children}</div>
    </dialog>
  );
}
