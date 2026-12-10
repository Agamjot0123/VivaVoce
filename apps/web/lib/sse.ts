"use client";

import { useEffect, useState } from "react";
import { API_BASE } from "./api/client";

export type JobEvent = {
  job_id: string;
  seq: number;
  step: string;
  label: string;
  status: "started" | "progress" | "done" | "warning" | "failed";
  detail: Record<string, unknown>;
  at: string | null;
};

/**
 * Spec 0 §5.4 — one job's progress stream. The server replays history first, so a refresh loses nothing;
 * events are de-duplicated by seq. `onEnd` fires once: with the job's status, or "failed" when the stream
 * is closed for good (a non-200 answer such as 401 or 404; network blips reconnect). Returns a closer.
 */
function openJobStream(jobId: string, onStep: (ev: JobEvent) => void, onEnd: (status: string) => void): () => void {
  const seen = new Set<number>();
  const es = new EventSource(`${API_BASE}/api/v1/jobs/${jobId}/events`, { withCredentials: true });
  es.addEventListener("step", (e) => {
    const ev = JSON.parse((e as MessageEvent).data) as JobEvent;
    if (!seen.has(ev.seq)) { seen.add(ev.seq); onStep(ev); }
  });
  es.addEventListener("end", (e) => { es.close(); onEnd(JSON.parse((e as MessageEvent).data).status); });
  es.onerror = () => { if (es.readyState === EventSource.CLOSED) onEnd("failed"); };
  return () => es.close();
}

/** Job progress as React state (prep trace, scoring). */
export function useJobEvents(jobId?: string | null) {
  const [events, setEvents] = useState<JobEvent[]>([]);
  const [done, setDone] = useState<null | "succeeded" | "failed">(null);
  const [prevJob, setPrevJob] = useState(jobId);
  if (prevJob !== jobId) {
    setPrevJob(jobId);
    setEvents([]);
    setDone(null);
  }
  useEffect(() => {
    if (!jobId) return;
    return openJobStream(jobId,
      (ev) => setEvents((xs) => [...xs, ev].sort((a, b) => a.seq - b.seq)),
      (status) => setDone(status === "succeeded" ? "succeeded" : "failed"));
  }, [jobId]);
  return { events, done };
}

/** Wait for a job to finish and return its events (used by the viva room). */
export function waitForJob(jobId: string, onEvent?: (ev: JobEvent) => void): Promise<{ status: string; events: JobEvent[] }> {
  return new Promise((resolve) => {
    const events: JobEvent[] = [];
    openJobStream(jobId, (ev) => { events.push(ev); onEvent?.(ev); }, (status) => resolve({ status, events }));
  });
}
