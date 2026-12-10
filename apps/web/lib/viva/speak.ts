"use client";

export type SpeakHandle = { done: Promise<void>; cancel: () => void };

/** Play the examiner's question: server TTS audio if present, otherwise the browser voice (D14).
 *  onFrame reports (progress 0..1, level 0..1) for the word sync and the orb. */
export function speakQuestion(text: string, audioUrl: string | null | undefined, onFrame: (p: number, level: number) => void): SpeakHandle {
  let cancelled = false;
  let cleanup = () => {};
  const done = new Promise<void>((resolve) => {
    const finish = () => { cleanup(); onFrame(1, 0); resolve(); };
    if (audioUrl) {
      const audio = new Audio(audioUrl);
      audio.crossOrigin = "use-credentials";
      let raf = 0;
      let ctx: AudioContext | null = null;
      let an: AnalyserNode | null = null;
      try {
        ctx = new AudioContext();
        const src = ctx.createMediaElementSource(audio);
        an = ctx.createAnalyser();
        an.fftSize = 256;
        src.connect(an);
        an.connect(ctx.destination);
      } catch { ctx = null; }
      const buf = new Uint8Array(256);
      const loop = () => {
        let level = 0;
        if (an) {
          an.getByteTimeDomainData(buf);
          let s = 0;
          for (const v of buf) s += ((v - 128) / 128) ** 2;
          level = Math.min(1, Math.sqrt(s / buf.length) * 4);
        }
        onFrame(audio.duration ? audio.currentTime / audio.duration : 0, level);
        raf = requestAnimationFrame(loop);
      };
      cleanup = () => { cancelAnimationFrame(raf); audio.pause(); ctx?.close().catch(() => {}); };
      audio.onended = finish;
      audio.onerror = () => { cleanup(); browserVoice(text, onFrame).then(resolve); };
      audio.play().then(loop).catch(() => { cleanup(); browserVoice(text, onFrame).then(resolve); });
    } else {
      const h = browserVoiceHandle(text, onFrame);
      cleanup = h.cancel;
      h.done.then(() => { onFrame(1, 0); resolve(); });
    }
  });
  return { done, cancel: () => { if (!cancelled) { cancelled = true; cleanup(); } } };
}

function browserVoiceHandle(text: string, onFrame: (p: number, level: number) => void) {
  const words = text.split(/\s+/).length;
  const est = Math.max(1500, words * 380);
  const t0 = performance.now();
  let raf = 0;
  const loop = () => {
    const t = performance.now() - t0;
    onFrame(Math.min(0.99, t / est), 0.35 + 0.25 * Math.abs(Math.sin(t / 110)));
    raf = requestAnimationFrame(loop);
  };
  let timer: ReturnType<typeof setTimeout> | undefined;
  const done = new Promise<void>((resolve) => {
    const end = () => { cancelAnimationFrame(raf); clearTimeout(timer); resolve(); };
    loop();
    if (typeof speechSynthesis !== "undefined") {
      const u = new SpeechSynthesisUtterance(text);
      u.lang = "en-IN";
      u.rate = 1;
      const voice = speechSynthesis.getVoices().find((v) => v.lang === "en-IN") ?? speechSynthesis.getVoices().find((v) => v.lang.startsWith("en"));
      if (voice) u.voice = voice;
      u.onend = end;
      u.onerror = end;
      speechSynthesis.cancel();
      speechSynthesis.speak(u);
      timer = setTimeout(end, est * 2 + 4000); // safety net when no voice is installed
    } else {
      timer = setTimeout(end, est);
    }
  });
  return { done, cancel: () => { cancelAnimationFrame(raf); clearTimeout(timer); if (typeof speechSynthesis !== "undefined") speechSynthesis.cancel(); } };
}

const browserVoice = (text: string, onFrame: (p: number, level: number) => void) => browserVoiceHandle(text, onFrame).done;

/** D15 filler after the student stops ("Okay.", "Right.", "I see."). */
export function filler() {
  if (typeof speechSynthesis === "undefined") return;
  const pick = ["Okay.", "Right.", "I see."][Math.floor(Math.random() * 3)];
  const u = new SpeechSynthesisUtterance(pick);
  u.lang = "en-IN";
  speechSynthesis.speak(u);
}
