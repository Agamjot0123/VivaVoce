/** D74: theme constants shared by the server layout (pre-paint script) and lib/theme.ts. */
export const DEFAULT_THEME = "peacock";

export const KEY_THEME = "vv-theme";
export const KEY_MODE = "vv-mode";
export const EVENT = "vv-appearance";

/** Same logic as the inline <head> script in app/layout.tsx (kept tiny so it runs before first paint). */
export const APPLY_SCRIPT = `(function(){try{var d=document.documentElement,t=localStorage.getItem("${KEY_THEME}")||"${DEFAULT_THEME}",m=localStorage.getItem("${KEY_MODE}")||"system",k=m==="dark"||(m==="system"&&matchMedia("(prefers-color-scheme: dark)").matches);d.dataset.theme=t;d.classList.toggle("dark",k)}catch(e){}})()`;

