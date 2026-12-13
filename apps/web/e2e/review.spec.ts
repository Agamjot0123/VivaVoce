import { expect, test } from "@playwright/test";
import { expectAccessible, loginAs, resetDemo } from "./helpers";

// D68: an instructor adjusts a mark with a reason; the student sees it on their report.
test.afterEach(async ({ page }) => { await resetDemo(page); });

test("instructor adjusts a mark and the student sees why", async ({ page }) => {
  await resetDemo(page);
  await loginAs(page, "instructor");
  await page.goto("/vivas/VIVA-DEMO-01/report?open=4");
  await expect(page.getByRole("heading", { name: "Viva report" })).toBeVisible();

  await page.getByRole("button", { name: "Adjust mark" }).click();
  await page.getByText("4", { exact: true }).filter({ has: page.locator("input[type=radio]") }).click();
  await page.getByLabel(/Reason/).fill("Explained the queue invariant clearly when asked in person.");
  await page.getByRole("button", { name: "Save mark" }).click();
  await expect(page.getByText("Adjusted by you")).toBeVisible();
  await expectAccessible(page);

  await page.context().clearCookies();
  await loginAs(page, "student");
  await page.goto("/vivas/VIVA-DEMO-01/report?open=4");
  await expect(page.getByText("Adjusted by your instructor")).toBeVisible();
  await expect(page.getByText("Explained the queue invariant clearly")).toBeVisible();
  await expect(page.getByRole("button", { name: "Adjust mark" })).toHaveCount(0);
});
