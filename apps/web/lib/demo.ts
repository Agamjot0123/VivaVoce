/** Demo features (one-click logins, Examiner's notes, presenter bar); NEXT_PUBLIC_DEMO_MODE=false hides them. */
export const IS_DEMO = process.env.NEXT_PUBLIC_DEMO_MODE !== "false";

export type DemoBeat = { key: string; label: string; href: string };

/** Spec 3 §2.6 — PresenterBar beats (keys 1–8, Shift+R resets). */
export const DEMO_BEATS: DemoBeat[] = [
  { key: "1", label: "Landing", href: "/" },
  { key: "2", label: "New viva (sample)", href: "/vivas/new?sample=1" },
  { key: "3", label: "Prep trace", href: "/vivas" },
  { key: "4", label: "Room · Q1", href: "/vivas" },
  { key: "5", label: "Room · vague → follow-up", href: "/vivas" },
  { key: "6", label: "Finished report", href: "/vivas/VIVA-DEMO-01/report" },
  { key: "7", label: "Evidence + GitHub links", href: "/vivas/VIVA-DEMO-01/report?open=4" },
  { key: "8", label: "Judge's repo", href: "/vivas/new?quick=1" },
];

/** Shown wherever a visitor might share something: demo accounts are shared and wiped on reset. */
export const DEMO_NOTICE =
  "Public demo: everyone shares these accounts and the data is reset regularly. Don't upload anything private.";
