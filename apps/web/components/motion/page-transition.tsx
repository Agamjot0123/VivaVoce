import { ViewTransition, type ReactNode } from "react";

/**
 * Page-level enter/exit for client navigations (React <ViewTransition>, animated by the
 * ::view-transition-*(.page-enter/.page-exit) rules in globals.css). Must sit in page.tsx, not a layout.
 */
export function PageTransition({ children }: { children: ReactNode }) {
  return (
    <ViewTransition enter="page-enter" exit="page-exit" default="none">
      {children}
    </ViewTransition>
  );
}

/** Shared-element morph: the same `name` on two routes makes the browser animate one into the other. */
export function Morph({ name, children }: { name: string; children: ReactNode }) {
  return (
    <ViewTransition name={name} share="morph" default="none">
      {children}
    </ViewTransition>
  );
}
