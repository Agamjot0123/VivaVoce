"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type SpeechRec = {
  lang: string; continuous: boolean; interimResults: boolean;
  onresult: ((e: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null;
  onerror: (() => void) | null; start: () => void; stop: () => void;
};

function pickMime(): string {
  if (typeof MediaRecorder === "undefined") return "";
  for (const m of ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"]) {
    if (MediaRecorder.isTypeSupported(m)) return m;
  }
  return "";
}

/** Live RMS level (0..1) for a MediaStream — mic check meter and recording waveform. */
export function useLevel(stream: MediaStream | null, onLevel?: (level: number) => void) {
  const [level, setLevel] = useState(0);
  const cb = useRef(onLevel);
  useEffect(() => { cb.current = onLevel; });
  useEffect(() => {
    if (!stream) return;
    const ctx = new AudioContext();
    const src = ctx.createMediaStreamSource(stream);
    const an = ctx.createAnalyser();
    an.fftSize = 512;
    src.connect(an);
    const buf = new Uint8Array(an.fftSize);
    let raf = 0;
    const loop = () => {
      an.getByteTimeDomainData(buf);
      let sum = 0;
      for (const v of buf) sum += ((v - 128) / 128) ** 2;
      // 20 steps is all the meter can show; equal values let React skip the re-render
      const l = Math.round(Math.min(1, Math.sqrt(sum / buf.length) * 4) * 20) / 20;
      setLevel(l);
      cb.current?.(l);
      raf = requestAnimationFrame(loop);
    };
    loop();
    return () => {
      cancelAnimationFrame(raf);
      ctx.close();
    };
  }, [stream]);
  return stream ? level : 0;
}

export type Recording = { blob: Blob; durationMs: number; interim: string };

/** Spec 3 §7.5 — MediaRecorder (webm/opus, Safari mp4), 1 s chunks, one upload on stop, max 90 s. */
export function useRecorder(maxSeconds = 90) {
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [recording, setRecording] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState<string | null>(null);
  const rec = useRef<MediaRecorder | null>(null);
  const chunks = useRef<Blob[]>([]);
  const started = useRef(0);
  const speech = useRef<SpeechRec | null>(null);
  const resolver = useRef<((r: Recording | null) => void) | null>(null);
  const finalText = useRef("");
  const level = useLevel(recording ? stream : null);

  const stopTracks = (s: MediaStream | null) => s?.getTracks().forEach((t) => t.stop());

  const stop = useCallback(() => {
    if (rec.current && rec.current.state !== "inactive") rec.current.stop();
    try { speech.current?.stop(); } catch { /* ignore */ }
  }, []);

  const start = useCallback(async (): Promise<Recording | null> => {
    setError(null);
    setInterim("");
    finalText.current = "";
    let s: MediaStream;
    try {
      s = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, sampleRate: 48000, echoCancellation: true } });
    } catch {
      setError("Microphone permission was denied. Allow it in the address bar, or type your answers instead.");
      return null;
    }
    const mime = pickMime();
    const mr = new MediaRecorder(s, mime ? { mimeType: mime } : undefined);
    chunks.current = [];
    mr.ondataavailable = (e) => e.data.size && chunks.current.push(e.data);
    const done = new Promise<Recording | null>((resolve) => (resolver.current = resolve));
    mr.onstop = () => {
      const durationMs = performance.now() - started.current;
      stopTracks(s);
      setStream(null);
      setRecording(false);
      resolver.current?.({ blob: new Blob(chunks.current, { type: mr.mimeType || "audio/webm" }), durationMs, interim: finalText.current });
    };
    rec.current = mr;
    setStream(s);
    started.current = performance.now();
    mr.start(1000);
    setRecording(true);
    setElapsed(0);

    const W = window as unknown as { SpeechRecognition?: new () => SpeechRec; webkitSpeechRecognition?: new () => SpeechRec };
    const Ctor = W.SpeechRecognition ?? W.webkitSpeechRecognition;
    if (Ctor) {
      try {
        const sr = new Ctor();
        sr.lang = "en-IN";
        sr.continuous = true;
        sr.interimResults = true;
        sr.onresult = (e) => {
          let live = "";
          for (let i = e.resultIndex; i < e.results.length; i++) {
            const r = e.results[i];
            if (r.isFinal) finalText.current += r[0].transcript + " ";
            else live += r[0].transcript;
          }
          setInterim((finalText.current + live).trim());
        };
        sr.onerror = () => undefined;
        sr.start();
        speech.current = sr;
      } catch { /* interim transcript is optional */ }
    }
    return done;
  }, []);

  useEffect(() => {
    if (!recording) return;
    const id = setInterval(() => {
      const s = (performance.now() - started.current) / 1000;
      setElapsed(s);
      if (s >= maxSeconds) stop();
    }, 200);
    return () => clearInterval(id);
  }, [recording, maxSeconds, stop]);

  useEffect(() => () => { stop(); }, [stop]);

  return { start, stop, recording, elapsed, interim, error, level };
}
