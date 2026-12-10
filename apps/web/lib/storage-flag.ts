"use client";

import { useCallback, useSyncExternalStore } from "react";

const listeners = new Set<() => void>();
const notify = () => listeners.forEach((l) => l());
const subscribe = (l: () => void) => {
  listeners.add(l);
  window.addEventListener("storage", l);
  return () => { listeners.delete(l); window.removeEventListener("storage", l); };
};

/** A "1"/absent flag in session or local storage, readable during render without hydration mismatch. */
export function useStorageFlag(key: string, area: "session" | "local" = "session") {
  const store = () => (area === "session" ? sessionStorage : localStorage);
  const value = useSyncExternalStore(subscribe, () => store().getItem(key) === "1", () => false);
  const set = useCallback((on: boolean) => {
    const s = area === "session" ? sessionStorage : localStorage;
    if (on) s.setItem(key, "1");
    else s.removeItem(key);
    notify();
  }, [key, area]);
  return [value, set] as const;
}
