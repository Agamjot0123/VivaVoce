import { expect, test } from "@playwright/test";
import { expectAccessible } from "./helpers";

// The API is started with ADMIN_EMAIL/ADMIN_PASSWORD (playwright.config.ts), which creates this instructor.
const ADMIN = { email: "e2e-admin@vivavoce.test", password: "e2e-admin-pass" };

async function signIn(page: import("@playwright/test").Page, email: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/vivas$/);
}

test("admin adds a student, who signs in and changes their password", async ({ page }) => {
  const email = `student-${Date.now()}@uni.test`;
  await signIn(page, ADMIN.email, ADMIN.password);
  await page.getByRole("link", { name: "People" }).click();
  await expect(page.getByRole("heading", { name: "People", level: 1 })).toBeVisible();
  const form = page.locator("form", { hasText: "Add a student or instructor" });
  await form.getByLabel("Name").fill("Riya Sharma");
  await form.getByLabel("Email").fill(email);
  await form.getByRole("button", { name: "Generate" }).click();
  const password = await form.getByLabel("First password").inputValue();
  expect(password).toHaveLength(12);
  await form.getByRole("button", { name: "Save account" }).click();
  await expect(page.getByText(`Riya Sharma can now sign in as ${email}`)).toBeVisible();
  await expect(page.getByRole("cell", { name: email })).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("button", { name: "Sign out" }).click();
  await signIn(page, email, password);
  await expect(page.getByRole("link", { name: "People" })).toHaveCount(0);
  await page.getByRole("button", { name: "Change password" }).click();
  await page.getByLabel("Current password").fill(password);
  await page.getByLabel("New password").fill("a-new-password");
  await page.getByRole("button", { name: "Save password" }).click();
  await expect(page.getByText("Password changed")).toBeVisible();
});
