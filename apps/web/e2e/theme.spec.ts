import { expect, test } from "@playwright/test";
import { expectAccessible, loginAs } from "./helpers";

// D74: the theme picker applies a palette + appearance instantly, persists it, and every theme stays accessible.
test("theme picker switches palette and appearance and remembers it", async ({ page }) => {
  await loginAs(page, "student");
  const html = page.locator("html");
  await expect(html).toHaveAttribute("data-theme", "peacock");            // default

  await page.getByRole("button", { name: "Theme and appearance" }).click();
  await page.getByText("Chalkboard").click();
  await page.getByText("Dark", { exact: true }).click();
  await expect(html).toHaveAttribute("data-theme", "chalk");
  await expect(html).toHaveClass(/\bdark\b/);
  await page.keyboard.press("Escape");

  await page.goto("/vivas/VIVA-DEMO-01/report?open=4");                   // applied before paint on a fresh load
  await expect(html).toHaveAttribute("data-theme", "chalk");
  await expect(html).toHaveClass(/\bdark\b/);
  await expect(page.getByText("Evidence")).toBeVisible();
  await expectAccessible(page);
});
