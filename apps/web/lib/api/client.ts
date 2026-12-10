import type { components } from "./schema";

export type S = components["schemas"];
export type Problem = { title: string; detail?: string; code: string; request_id?: string; status: number; errors?: { field: string; message: string }[] };

export class ApiError extends Error {
  constructor(public problem: Problem) {
    super(problem.detail || problem.title);
  }
}

/** The problem's short title for toasts and inline errors, or `fallback` for non-API errors. */
export const errorTitle = (e: unknown, fallback: string) => (e instanceof ApiError ? e.problem.title : fallback);

// Requests go to the same origin; next.config.ts rewrites /api/* to FastAPI.
export const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "";

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = init;
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    ...rest,
    headers: json !== undefined ? { "Content-Type": "application/json", ...headers } : headers,
    body: json !== undefined ? JSON.stringify(json) : rest.body,
  });
  if (!res.ok) {
    let problem: Problem;
    try {
      problem = await res.json();
    } catch {
      problem = { title: "Request failed", code: "app.unknown", status: res.status };
    }
    throw new ApiError({ ...problem, status: res.status });
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}
