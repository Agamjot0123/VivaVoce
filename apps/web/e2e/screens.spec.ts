import { expect, test } from "@playwright/test";
import { loginAs, resetDemo } from "./helpers";

// Visual capture for manual review; run with: SCREENS_DIR=/some/dir npx playwright test screens
const DIR = process.env.SCREENS_DIR;
test.skip(!DIR, "set SCREENS_DIR to capture screenshots");

test("capture key screens", async ({ page }) => {
  await resetDemo(page);
  await page.goto("/");
  await page.screenshot({ path: `${DIR}/1-landing.png`, fullPage: true });
  await loginAs(page, "student");
  await expect(page.getByText("VIVA-DEMO-01")).toBeVisible();
  await page.screenshot({ path: `${DIR}/2-list.png` });
  await page.goto("/vivas/VIVA-DEMO-01/report?open=4");
  await expect(page.getByText("Evidence")).toBeVisible();
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${DIR}/3-report.png`, fullPage: true });
  await page.goto("/vivas/new?sample=1");
  await expect(page.getByText("canteen_report.pdf")).toBeVisible();
  await page.getByRole("button", { name: "Prepare my viva" }).click();
  await expect(page.getByText("What VivaVoce read")).toBeVisible({ timeout: 30_000 });
  await page.screenshot({ path: `${DIR}/4-prep.png`, fullPage: true });
  await page.getByRole("button", { name: /Type your answers/ }).click();
  await page.getByRole("button", { name: "Begin viva" }).click();
  await expect(page.getByLabel("Your answer")).toBeVisible({ timeout: 30_000 });
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${DIR}/5-room.png` });
});

test("capture instructor screens", async ({ page }) => {
  await resetDemo(page);
  await loginAs(page, "instructor");
  await page.goto("/cohort");
  await expect(page.getByRole("table")).toBeVisible();
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${DIR}/6-cohort.png`, fullPage: true });
  await page.goto("/vivas/VIVA-DEMO-02/report?open=6");
  await expect(page.getByText("You named")).toBeVisible();
  await page.waitForTimeout(800);
  await page.screenshot({ path: `${DIR}/7-report-instructor.png`, fullPage: true });
});
