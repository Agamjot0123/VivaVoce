"use client";

import { GitBranch, Loader2, Star } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { DocDrop, type DroppedDoc } from "@/components/patterns/doc-drop";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { ApiError } from "@/lib/api/client";
import { DEMO_NOTICE, IS_DEMO } from "@/lib/demo";
import { createQuickViva, createViva, repoPreview, sampleReport, uploadReport, useCachedRepos, type RepoPreview } from "@/lib/api/hooks";
import { cn } from "@/lib/utils";

const URL_RE = /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+\/?$/;

export function LanguagesBar({ languages }: { languages: Record<string, number> }) {
  const total = Object.values(languages).reduce((a, b) => a + b, 0) || 1;
  const entries = Object.entries(languages).sort((a, b) => b[1] - a[1]).slice(0, 5);
  const shades = ["bg-primary", "bg-info", "bg-success", "bg-warning", "bg-muted-foreground"];
  return (
    <div>
      <div className="flex h-2 overflow-hidden rounded-full" aria-hidden>
        {entries.map(([l, n], i) => <span key={l} className={shades[i]} style={{ width: `${(n / total) * 100}%` }} />)}
      </div>
      <ul className="mt-2 flex flex-wrap gap-x-3 text-xs text-muted-foreground">
        {entries.map(([l, n], i) => <li key={l} className="flex items-center gap-1"><span className={cn("size-2 rounded-full", shades[i])} />{l} {Math.round((n / total) * 100)}%</li>)}
      </ul>
    </div>
  );
}

export function NewVivaView() {
  const router = useRouter();
  const params = useSearchParams();
  const quick = params.get("quick") === "1";
  const [url, setUrl] = useState("");
  const [username, setUsername] = useState("");
  const [mode, setMode] = useState<"exam" | "practice">("exam");
  const [hinglish, setHinglish] = useState(false);
  const [preview, setPreview] = useState<RepoPreview | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [checking, setChecking] = useState(false);
  const [doc, setDoc] = useState<DroppedDoc | null>(null);
  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const cached = useCachedRepos();

  const check = useCallback(async (value: string) => {
    setPreview(null);
    setPreviewError(null);
    if (!value) return;
    if (!URL_RE.test(value.trim())) return setPreviewError("Enter a URL like https://github.com/owner/repo");
    setChecking(true);
    try {
      setPreview(await repoPreview(value.trim()));
    } catch (e) {
      setPreviewError(e instanceof ApiError && e.problem.code === "repo.rate_limited" ? e.message : "Repo not found or private");
    } finally {
      setChecking(false);
    }
  }, []);

  const applySample = useCallback((s: Awaited<ReturnType<typeof sampleReport>>) => {
    setUrl(s.repo_url);
    setDoc({ id: s.report_document_id, filename: s.filename, bytes: s.bytes, page_count: s.page_count });
    return check(s.repo_url);
  }, [check]);
  const loadSample = () => sampleReport().then(applySample);

  const autoSampled = useRef(false);
  useEffect(() => {
    if (params.get("sample") !== "1" || quick || autoSampled.current) return;
    autoSampled.current = true;
    sampleReport().then(applySample);
  }, [params, quick, applySample]);

  const onFile = async (f: File) => {
    setUploading(true);
    try {
      const d = await uploadReport(f);
      setDoc({ id: d.id, filename: d.filename, bytes: d.bytes, page_count: d.page_count });
    } catch (e) {
      setPreviewError(e instanceof ApiError ? e.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const r = quick
        ? await createQuickViva(url.trim())
        : await createViva({ repo_url: url.trim(), github_username: username || null, report_document_id: doc!.id, mode, language: hinglish ? "hinglish" : "en" });
      router.push(`/vivas/${r.viva_id}?job=${r.job_id}`);
    } catch (err) {
      setPreviewError(err instanceof ApiError ? err.message : "Couldn't start");
      setSubmitting(false);
    }
  };

  const ready = !!preview && (quick || !!doc) && !submitting;

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6">
      <h1 className="text-2xl font-semibold">{quick ? "Try it on your repo" : "New viva"}</h1>
      <Card>
        <CardHeader>
          <CardTitle>{quick ? "One question about your own code" : "Share your repo and report"}</CardTitle>
          <CardDescription>
            {quick ? "Paste a public GitHub repository. VivaVoce reads it and asks you one walkthrough question."
              : "VivaVoce reads your code and report, then plans 8 questions about what you actually built."}
            {IS_DEMO && <span className="mt-1 block">{DEMO_NOTICE}</span>}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="flex flex-col gap-5">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="repo">GitHub repository URL</Label>
              <Input id="repo" inputMode="url" placeholder="https://github.com/owner/repo" value={url}
                onChange={(e) => { setUrl(e.target.value); setPreview(null); }} onBlur={() => check(url.trim())}
                aria-invalid={!!previewError} aria-describedby="repo-status" />
              <div id="repo-status" aria-live="polite">
                {checking && <p className="flex items-center gap-2 text-sm text-muted-foreground"><Loader2 className="size-4 animate-spin" /> Checking repository…</p>}
                {previewError && <p role="alert" className="text-sm text-danger">{previewError}</p>}
              </div>
              {preview && (
                <div className="mt-1 flex flex-col gap-2 rounded-lg border p-3">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">{preview.owner}/{preview.name}</span>
                    <span className="flex items-center gap-1 text-xs text-muted-foreground"><Star className="size-3" aria-hidden />{preview.stars ?? 0}</span>
                    <span className="flex items-center gap-1 text-xs text-muted-foreground"><GitBranch className="size-3" aria-hidden />{preview.default_branch}</span>
                  </div>
                  {preview.description && <p className="text-sm text-muted-foreground">{preview.description}</p>}
                  <LanguagesBar languages={preview.languages} />
                </div>
              )}
            </div>

            {!quick && (
              <>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="gh-user">Your GitHub username (optional, for contribution stats)</Label>
                  <Input id="gh-user" maxLength={39} value={username} onChange={(e) => setUsername(e.target.value)} />
                </div>
                <div className="flex flex-col gap-1.5">
                  <span className="text-sm font-semibold" id="report-label">Project report (PDF, up to 15 MB)</span>
                  <DocDrop label="Project report (PDF, up to 15 MB)" hint="Your final project report" value={doc} uploading={uploading}
                    onFile={onFile} onRemove={() => setDoc(null)} />
                </div>
                <fieldset className="flex flex-col gap-2">
                  <legend className="mb-1 text-sm font-semibold">Mode</legend>
                  {([["exam", "Exam (recommended)", "No hints; topics stay hidden until you start."],
                     ["practice", "Practice", "See the 8 topics and get one hint per question."]] as const).map(([v, label, desc]) => (
                    <label key={v} className={cn("flex cursor-pointer items-start gap-3 rounded-lg border p-3", mode === v && "border-primary bg-primary/5")}>
                      <input type="radio" name="mode" value={v} checked={mode === v} onChange={() => setMode(v)} className="mt-1 accent-[var(--primary)]" />
                      <span><span className="block text-sm font-semibold">{label}</span><span className="text-sm text-muted-foreground">{desc}</span></span>
                    </label>
                  ))}
                </fieldset>
                <label className="flex cursor-pointer items-start gap-3 text-sm">
                  <input type="checkbox" checked={hinglish} onChange={(e) => setHinglish(e.target.checked)} className="mt-1 accent-[var(--primary)]" />
                  <span>
                    <span className="block font-semibold">I&apos;ll answer in Hinglish</span>
                    <span className="text-muted-foreground">Mix Hindi and English freely. Questions and feedback stay in English; marks need the same detail either way.</span>
                  </span>
                </label>
              </>
            )}

            <div className="flex flex-wrap items-center gap-3">
              <Button type="submit" size="lg" disabled={!ready}>
                {submitting && <Loader2 className="size-4 animate-spin" />} {quick ? "Ask me a question" : "Prepare my viva"}
              </Button>
              {!quick && <button type="button" onClick={loadSample} className="text-sm font-semibold text-primary underline-offset-4 hover:underline">Use the sample project</button>}
              <Link href={quick ? "/vivas/new" : "/vivas/new?quick=1"} className="text-sm font-semibold text-primary underline-offset-4 hover:underline">
                {quick ? "Do a full 8-question viva" : "Just one question? Try a quick viva"}
              </Link>
            </div>
          </form>
        </CardContent>
      </Card>
      {quick && !!cached.data?.length && (
        <div className="text-sm">
          <p className="mb-2 text-muted-foreground">Try one of these instead:</p>
          <ul className="flex flex-wrap gap-2">
            {cached.data.map((r) => (
              <li key={r.url}><button type="button" className="rounded-md border px-3 py-1 hover:bg-muted" onClick={() => { setUrl(r.url); void check(r.url); }}>{r.owner}/{r.name}</button></li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
