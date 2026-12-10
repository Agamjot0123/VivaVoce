/**
 * Scroll-lit paragraph: every word gets `--p` (its position 0…1 in the text) and the CSS in
 * globals.css (.lit-copy .w) maps it to its own slice of the paragraph's view timeline, so the words
 * light up one after another as you scroll. Without scroll-timeline support the text is just shown.
 */
export function LitCopy({ text, className }: { text: string; className?: string }) {
  const words = text.split(" ");
  return (
    <p className={`lit-copy ${className ?? ""}`}>
      {words.map((w, i) => (
        <span key={i} className="w" style={{ "--p": i / Math.max(1, words.length - 1) } as React.CSSProperties}>
          {w}{i < words.length - 1 ? " " : ""}
        </span>
      ))}
    </p>
  );
}
