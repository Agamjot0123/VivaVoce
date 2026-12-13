"use client";

import { Check, Monitor, Moon, Palette, Sun } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { setMode, setTheme, THEMES, useAppearance, type Mode } from "@/lib/theme";
import { cn } from "@/lib/utils";

const MODES: { id: Mode; label: string; Icon: typeof Sun }[] = [
  { id: "system", label: "System", Icon: Monitor },
  { id: "light", label: "Light", Icon: Sun },
  { id: "dark", label: "Dark", Icon: Moon },
];

/** D74: theme + appearance picker (header button → side sheet). Choices apply instantly and persist. */
export function ThemePicker() {
  const [open, setOpen] = useState(false);
  const { theme, mode } = useAppearance();
  return (
    <>
      <Button variant="ghost" size="icon" aria-label="Theme and appearance" title="Theme" onClick={() => setOpen(true)}>
        <Palette className="size-4" aria-hidden />
      </Button>
      <Dialog open={open} onClose={() => setOpen(false)} title="Theme" side="right">
        <div className="flex flex-col gap-6">
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Appearance</legend>
            <div className="grid grid-cols-3 gap-2">
              {MODES.map(({ id, label, Icon }) => (
                <label key={id} className={cn("flex cursor-pointer flex-col items-center gap-1 rounded-md border p-2 text-sm font-semibold has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring",
                  mode === id ? "border-primary bg-primary/10 text-primary-text" : "hover:bg-muted")}>
                  <input type="radio" name="vv-mode" className="sr-only" checked={mode === id} onChange={() => setMode(id)} />
                  <Icon className="size-4" aria-hidden />{label}
                </label>
              ))}
            </div>
          </fieldset>
          <fieldset className="flex flex-col gap-2">
            <legend className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">Colour theme</legend>
            {THEMES.map((t) => (
              <label key={t.id} className={cn("flex cursor-pointer items-center gap-3 rounded-lg border p-3 has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring",
                theme === t.id ? "border-primary bg-primary/5" : "hover:bg-muted")}>
                <input type="radio" name="vv-theme" className="sr-only" checked={theme === t.id} onChange={() => setTheme(t.id)} />
                <span aria-hidden className="flex shrink-0 overflow-hidden rounded-md border">
                  {t.swatch.map((c) => <span key={c} className="size-6" style={{ background: c }} />)}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block font-semibold">{t.name}{t.id === "peacock" && <span className="ml-2 text-xs font-normal text-muted-foreground">Default</span>}</span>
                  <span className="block text-xs text-muted-foreground">{t.note}</span>
                </span>
                {theme === t.id && <Check className="size-4 shrink-0 text-primary-text" aria-hidden />}
              </label>
            ))}
          </fieldset>
          <p className="text-xs text-muted-foreground">Saved on this device. Every theme meets WCAG AA contrast in light and dark.</p>
        </div>
      </Dialog>
    </>
  );
}
