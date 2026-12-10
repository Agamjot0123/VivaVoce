/** Highlights verified quotes inside the transcript (green). Quotes are fuzzy-verified, so ones that are
 *  not exact substrings are still listed under the transcript by the caller. */
export function TranscriptHighlight({ transcript, quotes }: { transcript: string; quotes: string[] }) {
  const lower = transcript.toLowerCase();
  const ranges: [number, number][] = [];
  for (const q of quotes) {
    const i = lower.indexOf(q.toLowerCase());
    if (i >= 0) ranges.push([i, i + q.length]);
  }
  ranges.sort((a, b) => a[0] - b[0]);
  const parts: { text: string; hit: boolean }[] = [];
  let pos = 0;
  for (const [s, e] of ranges) {
    if (s < pos) continue;
    if (s > pos) parts.push({ text: transcript.slice(pos, s), hit: false });
    parts.push({ text: transcript.slice(s, e), hit: true });
    pos = e;
  }
  if (pos < transcript.length) parts.push({ text: transcript.slice(pos), hit: false });
  return (
    <p className="text-sm leading-relaxed">
      “{parts.map((p, i) => p.hit
        ? <mark key={i} className="rounded bg-success/20 px-0.5 text-foreground">{p.text}</mark>
        : <span key={i}>{p.text}</span>)}”
    </p>
  );
}
