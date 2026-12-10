import { expect, test, type Locator, type Page } from "@playwright/test";
import { resetDemo } from "./helpers";

test.beforeEach(async ({ page }) => resetDemo(page));

/** Reach `target` with Tab only (proves it's in the focus order), then activate it with `key`. */
async function tabTo(page: Page, target: Locator, key = "Enter", maxTabs = 60) {
  await expect(target).toBeVisible({ timeout: 30_000 });
  for (let i = 0; i < maxTabs; i++) {
    if (await target.evaluate((el) => el === document.activeElement)) {
      await page.keyboard.press(key);
      return;
    }
    await page.keyboard.press("Tab");
  }
  throw new Error(`not reachable with Tab: ${target}`);
}

test("a whole viva can be done with the keyboard alone", async ({ page }) => {
  await page.goto("/login");
  await tabTo(page, page.getByRole("button", { name: /Arjun/ }));
  await expect(page).toHaveURL(/\/vivas$/);

  await page.goto("/vivas/new?sample=1");
  await expect(page.getByText("canteen_report.pdf")).toBeVisible();
  await tabTo(page, page.getByRole("button", { name: "Prepare my viva" }));
  await tabTo(page, page.getByRole("button", { name: /Type your answers/ }));
  await expect(page).toHaveURL(/room\?typed=1/);
  await tabTo(page, page.getByRole("button", { name: "Begin viva" }));

  const box = page.getByLabel("Your answer");
  await tabTo(page, box, "a");      // focus the answer box via Tab, start typing
  await page.keyboard.type("ssign_token locks the latest token row with select for update so concurrent orders are serialised, and the token and order are inserted in one transaction.");
  await page.keyboard.press("Control+Enter");
  await expect(page.getByText(/^Q2$/)).toBeVisible({ timeout: 30_000 });

  await tabTo(page, page.getByRole("button", { name: "End" }));
  await expect(page).toHaveURL(/report/, { timeout: 30_000 });
  const q1 = page.getByRole("button", { name: /^Q1/ });
  await tabTo(page, q1);
  await expect(q1).toHaveAttribute("aria-expanded", "true");
});
