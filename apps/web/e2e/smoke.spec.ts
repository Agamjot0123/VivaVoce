import { expect, test } from "@playwright/test";
import { expectAccessible, loginAs, resetDemo } from "./helpers";

test.beforeEach(async ({ page }) => resetDemo(page));

test("landing explains the product and is accessible", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("examiner that has read your code");
  await expect(page.getByText("Limitations")).toBeVisible();
  await expectAccessible(page);
});

test("seeded report VIVA-DEMO-01 shows 10/16 with evidence", async ({ page }) => {
  await loginAs(page, "student");
  await expect(page.getByText("VIVA-DEMO-01")).toBeVisible();
  await page.getByText("VIVA-DEMO-01").click();
  await expect(page).toHaveURL(/report/);
  await expect(page.getByRole("img", { name: "Score 10 out of 16" })).toBeVisible();
  await expect(page.getByText("Solid, polish a few areas", { exact: true })).toBeVisible();
  await expect(page.getByText("Revise these before your viva")).toBeVisible();
  await page.getByRole("button", { name: /^Q4/ }).click();
  await expect(page.getByText("Evidence").first()).toBeVisible();
  await expect(page.getByRole("link", { name: /Open on GitHub/ }).first()).toHaveAttribute("href", /github\.com\/vivavoce-demo\/campus-canteen-queue\/blob\/.+#L\d+-L\d+/);
  await expectAccessible(page);
});

test("instructor sees all vivas and no New viva button", async ({ page }) => {
  await loginAs(page, "instructor");
  await expect(page.getByRole("heading", { name: "All vivas" })).toBeVisible();
  await expect(page.getByText("Arjun Mehta").first()).toBeVisible();
  await expect(page.getByRole("link", { name: "New viva" })).toHaveCount(0);
});

test("instructor cohort: stats, heatmap, common gaps, CSV and a student's report", async ({ page }) => {
  await loginAs(page, "instructor");
  await page.goto("/cohort");                // the nav link sits behind the menu button on mobile
  await expect(page.getByRole("heading", { name: "Cohort", level: 1 })).toBeVisible();
  await expect(page.getByText("Vivas completed")).toBeVisible();
  const table = page.getByRole("table");
  await expect(table.getByRole("rowheader")).toHaveCount(6);
  await expect(table.getByRole("link", { name: "Priya Nair" })).toBeVisible();
  await expect(page.getByText("*/eta.py").first()).toBeVisible();
  await expect(page.getByRole("link", { name: "Export CSV" })).toHaveAttribute("href", /\/api\/v1\/cohort\.csv$/);
  await expectAccessible(page);

  await table.getByRole("link", { name: "Priya Nair" }).click();
  await expect(page).toHaveURL(/report/);
  await expect(page.getByRole("img", { name: "Score 15 out of 16" })).toBeVisible();
  await expect(page.getByText(/33% of recent commits\. Share of the repo/)).toBeVisible();
  await page.getByRole("button", { name: /^Q1/ }).click();
  await expect(page.getByText("You named")).toBeVisible();
});
