"use client";

import { CheckCircle2, Mic } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { useLevel } from "@/lib/viva/recorder";

/** Spec 3 §1.4 — "Say: 'My project is called…'" + level meter + "Sounds good". */
export function MicCheck({ passed, onPass }: { passed: boolean; onPass: () => void }) {
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [heard, setHeard] = useState(false);
  const level = useLevel(stream, (l) => { if (l > 0.12) setHeard(true); });
  useEffect(() => () => stream?.getTracks().forEach((t) => t.stop()), [stream]);

  const begin = async () => {
    setError(null);
    try {
      setStream(await navigator.mediaDevices.getUserMedia({ audio: true }));
    } catch {
      setError("We couldn't use your microphone. Allow access in the address bar, or type your answers instead.");
    }
  };
  const finish = () => {
    stream?.getTracks().forEach((t) => t.stop());
    setStream(null);
    onPass();
  };

  if (passed) {
    return <p className="flex items-center gap-2 text-sm font-semibold text-success"><CheckCircle2 className="size-4" aria-hidden /> Microphone ready</p>;
  }
  return (
    <div className="flex flex-col gap-3">
      {!stream ? (
        <Button variant="outline" onClick={begin}><Mic className="size-4" aria-hidden /> Check my microphone</Button>
      ) : (
        <>
          <p className="text-sm">Say: <q>My project is called…</q></p>
          <div role="meter" aria-label="Microphone level" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(level * 100)}
            className="h-3 w-full overflow-hidden rounded-full bg-muted">
            <div className="h-full bg-success transition-[width] duration-75" style={{ width: `${Math.round(level * 100)}%` }} />
          </div>
          <Button onClick={finish} disabled={!heard}>{heard ? "Sounds good" : "Waiting to hear you…"}</Button>
        </>
      )}
      {error && <p role="alert" className="text-sm text-danger">{error}</p>}
    </div>
  );
}
