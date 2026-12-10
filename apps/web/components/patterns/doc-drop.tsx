"use client";

import { FileText, Loader2, Trash2, UploadCloud } from "lucide-react";
import { useDropzone } from "react-dropzone";
import { bytes } from "@/lib/format";
import { cn } from "@/lib/utils";

export type DroppedDoc = { id: string; filename: string; bytes: number; page_count?: number | null };

/** Spec 0 §5.5 DocDrop, reduced to VivaVoce's single-PDF use. */
export function DocDrop({ label, hint, maxMb = 15, value, uploading, onFile, onRemove }: {
  label: string; hint?: string; maxMb?: number; value: DroppedDoc | null; uploading: boolean;
  onFile: (f: File) => void; onRemove: () => void;
}) {
  const { getRootProps, getInputProps, isDragActive, fileRejections } = useDropzone({
    accept: { "application/pdf": [".pdf"] }, maxFiles: 1, maxSize: maxMb * 1024 * 1024, multiple: false,
    onDropAccepted: (fs) => fs[0] && onFile(fs[0]),
  });
  if (value) {
    return (
      <div className="flex items-center gap-3 rounded-lg border p-3">
        <FileText className="size-5 text-primary" aria-hidden />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold">{value.filename}</p>
          <p className="text-xs text-muted-foreground">{bytes(value.bytes)}{value.page_count ? ` · ${value.page_count} pages` : ""}</p>
        </div>
        <button type="button" onClick={onRemove} className="rounded-md p-2 hover:bg-muted" aria-label="Remove report">
          <Trash2 className="size-4" />
        </button>
      </div>
    );
  }
  return (
    <div>
      <div {...getRootProps()} aria-label={label}
        className={cn("flex cursor-pointer flex-col items-center gap-2 rounded-lg border-2 border-dashed p-6 text-center transition-colors",
          isDragActive ? "border-primary bg-primary/5" : "hover:bg-muted/50")}>
        <input {...getInputProps()} />
        {uploading ? <Loader2 className="size-6 animate-spin text-primary" /> : <UploadCloud className="size-6 text-muted-foreground" aria-hidden />}
        <p className="text-sm font-semibold">{uploading ? "Uploading…" : "Drop your PDF here or browse"}</p>
        {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      </div>
      {fileRejections.length > 0 && <p role="alert" className="mt-2 text-sm text-danger">Only one PDF up to {maxMb} MB.</p>}
    </div>
  );
}
