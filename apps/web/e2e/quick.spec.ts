import { expect, test } from "@playwright/test";
import { loginAs, resetDemo } from "./helpers";

test.beforeEach(async ({ page }) => resetDemo(page));

test("quick viva: one question on a cached repo", async ({ page }) => {
  await loginAs(page, "student");
  await page.goto("/vivas/new?quick=1");
  await page.getByRole("button", { name: "vivavoce-demo/campus-canteen-queue" }).click();
  await expect(page.getByText(/main/).first()).toBeVisible();
  await page.getByRole("button", { name: "Ask me a question" }).click();
  await expect(page.getByText("Before you start")).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: /Type your answers/ }).click();
  await page.getByRole("button", { name: "Begin viva" }).click();
  await page.getByLabel("Your answer").fill("The assign_token function locks the latest token row and increments the token number inside one transaction so that two orders never share a token.");
  await page.getByRole("button", { name: "Submit answer" }).click();
  await expect(page.getByRole("heading", { name: "How you did" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/\/ 4/)).toBeVisible();
});
