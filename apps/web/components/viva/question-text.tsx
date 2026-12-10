/** Spec 3 §2.4 — words appear in sync with the audio: word i at duration × i / wordCount. */
export function QuestionText({ text, progress }: { text: string; progress: number }) {
  const words = text.split(/\s+/);
  const shown = progress >= 1 ? words.length : Math.floor(progress * words.length) + 1;
  return (
    <p className="text-balance text-center text-2xl font-semibold leading-snug">
      <span className="sr-only">{text}</span>
      <span aria-hidden>
        {words.map((w, i) => (
          <span key={i} className={i < shown ? "opacity-100 transition-opacity duration-150" : "opacity-0"}>{w} </span>
        ))}
      </span>
    </p>
  );
}
