"use client";

import { useSyncExternalStore } from "react";
import { DEFAULT_THEME, EVENT, KEY_MODE, KEY_THEME } from "./theme-script";

/** D74: colour themes (tokens in globals.css) × appearance. Stored in localStorage, applied to <html> before paint. */
export const THEMES = [
  { id: "peacock", name: "Peacock", note: "Ink on warm paper, peacock teal and marigold", swatch: ["oklch(0.985 0.008 85)", "oklch(0.48 0.10 205)", "oklch(0.72 0.15 70)"] },
  { id: "chalk", name: "Chalkboard", note: "Slate green and chalk yellow — the viva room", swatch: ["oklch(0.26 0.03 165)", "oklch(0.88 0.12 95)", "oklch(0.82 0.08 15)"] },
  { id: "inkwell", name: "Inkwell", note: "Ivory, oxblood and gold — the examination hall", swatch: ["oklch(0.98 0.012 80)", "oklch(0.45 0.14 22)", "oklch(0.70 0.12 85)"] },
  { id: "phosphor", name: "Phosphor", note: "Terminal amber for people who live in code", swatch: ["oklch(0.15 0.008 80)", "oklch(0.82 0.15 75)", "oklch(0.85 0.18 145)"] },
  { id: "classic", name: "Classic", note: "The original indigo", swatch: ["oklch(1 0 0)", "oklch(0.52 0.19 275)", "oklch(0.55 0.15 220)"] },
] as const;
export type ThemeId = (typeof THEMES)[number]["id"];
export type Mode = "system" | "light" | "dark";
function read(): { theme: ThemeId; mode: Mode; dark: boolean } {
  const theme = (localStorage.getItem(KEY_THEME) as ThemeId | null) ?? (DEFAULT_THEME as ThemeId);
  const mode = (localStorage.getItem(KEY_MODE) as Mode | null) ?? "system";
  const dark = mode === "dark" || (mode === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  return { theme: THEMES.some((t) => t.id === theme) ? theme : (DEFAULT_THEME as ThemeId), mode, dark };
}

function apply() {
  const { theme, dark } = read();
  document.documentElement.dataset.theme = theme;
  document.documentElement.classList.toggle("dark", dark);
  window.dispatchEvent(new Event(EVENT));
}

export function setTheme(id: ThemeId) { localStorage.setItem(KEY_THEME, id); apply(); }
export function setMode(m: Mode) { localStorage.setItem(KEY_MODE, m); apply(); }

function subscribe(cb: () => void) {
  const mq = matchMedia("(prefers-color-scheme: dark)");
  const onSystem = () => { if (read().mode === "system") apply(); };
  mq.addEventListener("change", onSystem);
  window.addEventListener(EVENT, cb);
  window.addEventListener("storage", apply);        // another tab changed it
  return () => { mq.removeEventListener("change", onSystem); window.removeEventListener(EVENT, cb); window.removeEventListener("storage", apply); };
}

// Snapshot as a string so useSyncExternalStore gets a stable value.
const snap = () => { const r = read(); return `${r.theme}|${r.mode}|${r.dark ? 1 : 0}`; };
const serverSnap = () => `${DEFAULT_THEME}|system|0`;

export function useAppearance() {
  const [theme, mode, dark] = useSyncExternalStore(subscribe, snap, serverSnap).split("|");
  return { theme: theme as ThemeId, mode: mode as Mode, dark: dark === "1" };
}
