import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

export async function loginAs(page: Page, role: "student" | "instructor") {
  await page.goto("/login");
  await page.getByRole("button", { name: role === "student" ? /Arjun/ : /Iyer/ }).click();
  await expect(page).toHaveURL(/\/vivas$/);
}

export async function resetDemo(page: Page) {
  await page.request.post("/api/v1/auth/demo", { data: { role: "student" } });
  const r = await page.request.post("/api/v1/demo/reset");
  expect(r.status()).toBe(204);
}

/** Spec 0 §5.8: no serious or critical axe violations. */
export async function expectAccessible(page: Page) {
  // Scan the settled page: with reduced motion the scroll-reveal / entrance animations don't run, so axe
  // never measures text mid-fade (partial opacity). Real contrast problems still show up.
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.waitForFunction(() => document.getAnimations().every(
    (a) => a.playState !== "running" || a.effect?.getTiming().iterations === Infinity));
  await page.waitForTimeout(150);
  const res = await new AxeBuilder({ page }).analyze();
  const bad = res.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  if (process.env.AXE_DEBUG) for (const v of bad) for (const n of v.nodes.slice(0, 4)) console.log(v.id, n.target.join(" "), n.failureSummary);
  expect(bad.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(", ")}`)).toEqual([]);
}
