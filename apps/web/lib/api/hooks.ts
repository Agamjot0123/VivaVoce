"use client";

import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { api, type S } from "./client";

export type User = S["UserOut"];
export type VivaSummary = S["VivaSummary"];
export type VivaDetail = S["VivaDetail"];
export type QuestionOut = S["QuestionOut"];
/** Sent inside the assess job's final SSE event, so it isn't in the OpenAPI schema. Mirrors app/schemas/product.py. */
export type AssessmentOut = {
  classification: "specific" | "vague" | "wrong" | "no_answer" | "skipped";
  transcript: string;
  covered: S["CoveredOut"][];
  score: number;
  will_follow_up: boolean;
  feedback?: string | null;
};
export type ReportOut = Omit<S["ReportOut"], "repo"> & { repo: { owner: string; name: string; commit_sha: string } };
export type QuestionReport = S["QuestionReport"];
export type RepoPreview = S["RepoPreviewOut"];
export type JobStarted = S["JobStarted"];
export type CohortOut = S["CohortOut"];
export type Person = S["PersonOut"];
export type PersonIn = S["PersonIn"];

export const useMe = () =>
  useQuery({ queryKey: ["me"], queryFn: () => api<User>("/api/v1/auth/me"), retry: false, staleTime: 60_000 });

/** A new session: drop everything cached for the previous user, then seed "me". */
export function signedIn(qc: QueryClient, u: User) {
  qc.clear();
  qc.setQueryData(["me"], u);
}

export function useDemoLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (role: "student" | "instructor") => api<User>("/api/v1/auth/demo", { method: "POST", json: { role } }),
    onSuccess: (u) => signedIn(qc, u),
  });
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api<void>("/api/v1/auth/logout", { method: "POST" }),
    onSuccess: () => qc.clear(),
  });
}

export const useCohort = () => useQuery({ queryKey: ["cohort"], queryFn: () => api<CohortOut>("/api/v1/cohort"), retry: false });

export const useVivas = () => useQuery({ queryKey: ["vivas"], queryFn: () => api<VivaSummary[]>("/api/v1/vivas") });

export const useViva = (id?: string, opts: { notes?: boolean; poll?: boolean } = {}) =>
  useQuery({
    queryKey: ["viva", id, opts.notes ?? false],
    queryFn: () => api<VivaDetail>(`/api/v1/vivas/${id}${opts.notes ? "?notes=1" : ""}`),
    enabled: !!id,
    refetchInterval: (q) => (opts.poll && q.state.data?.status === "preparing" ? 2000 : false),
  });

const reportQuery = (id?: string) =>
  ({ queryKey: ["report", id], queryFn: () => api<ReportOut>(`/api/v1/vivas/${id}/report`) }) as const;

export const useReport = (id?: string) => useQuery({ ...reportQuery(id), enabled: !!id, retry: false });

/** Intent prefetch: warm the report on hover/focus so the page (and its shared-element morph) renders instantly. */
export const prefetchReport = (qc: QueryClient, id: string) => qc.prefetchQuery({ ...reportQuery(id), staleTime: 30_000 });

export const repoPreview = (url: string) => api<RepoPreview>(`/api/v1/repos/preview?url=${encodeURIComponent(url)}`);

export const useCachedRepos = () =>
  useQuery({ queryKey: ["cached-repos"], queryFn: () => api<{ owner: string; name: string; url: string; description?: string }[]>("/api/v1/repos/cached") });

export const createViva = (body: { repo_url: string; github_username?: string | null; report_document_id: string; mode: "exam" | "practice"; language?: "en" | "hinglish" }) =>
  api<JobStarted>("/api/v1/vivas", { method: "POST", json: body });

export const createQuickViva = (repo_url: string) => api<JobStarted>("/api/v1/vivas/quick", { method: "POST", json: { repo_url } });

export const sampleReport = () =>
  api<{ repo_url: string; report_document_id: string; filename: string; page_count: number; bytes: number }>("/api/v1/vivas/sample-report", { method: "POST" });

export const retakeViva = (id: string) => api<JobStarted>(`/api/v1/vivas/${id}/retake`, { method: "POST", json: { mode: "practice" } });

export async function uploadReport(file: File) {
  const fd = new FormData();
  fd.append("file", file);
  fd.append("kind", "report");
  fd.append("parent_type", "viva");
  return api<{ id: string; filename: string; bytes: number; page_count: number | null }>("/api/v1/documents", { method: "POST", body: fd });
}

export const startViva = (id: string, notes: boolean) =>
  api<S["StartOut"]>(`/api/v1/vivas/${id}/start${notes ? "?notes=1" : ""}`, { method: "POST" });

export const tick = (id: string, seconds_used: number) =>
  api<S["TickOut"]>(`/api/v1/vivas/${id}/tick`, { method: "POST", json: { seconds_used } });

export async function answerAudio(id: string, qid: string, blob: Blob, durationMs: number, browserTranscript = "") {
  const fd = new FormData();
  if (browserTranscript) fd.append("browser_transcript", browserTranscript); // D45 fallback when no ASR key
  fd.append("audio", blob, blob.type.includes("mp4") ? "answer.m4a" : "answer.webm");
  fd.append("duration_ms", String(Math.round(durationMs)));
  return api<{ job_id: string }>(`/api/v1/vivas/${id}/questions/${qid}/answer`, { method: "POST", body: fd });
}

export const answerText = (id: string, qid: string, text: string) =>
  api<{ job_id: string }>(`/api/v1/vivas/${id}/questions/${qid}/answer`, { method: "POST", json: { text } });

export const skipQuestion = (id: string, qid: string, notes: boolean) =>
  api<S["NextOut"]>(`/api/v1/vivas/${id}/questions/${qid}/skip${notes ? "?notes=1" : ""}`, { method: "POST" });

export const endViva = (id: string) => api<{ job_id: string | null }>(`/api/v1/vivas/${id}/end`, { method: "POST" });

/** D68: instructor adjusts one question's mark (score null clears it); returns the recomputed report. */
export const overrideMark = (id: string, qid: string, score: number | null, note: string) =>
  api<ReportOut>(`/api/v1/vivas/${id}/questions/${qid}/override`, { method: "PUT", json: { score, note } });

export const usePeople = () => useQuery({ queryKey: ["people"], queryFn: () => api<Person[]>("/api/v1/people") });
export const addPerson = (body: PersonIn) => api<Person>("/api/v1/people", { method: "POST", json: body });
export const changePassword = (current: string, next: string) =>
  api<void>("/api/v1/auth/password", { method: "POST", json: { current, new: next } });

export const demoReset = () => api<void>("/api/v1/demo/reset", { method: "POST" });
