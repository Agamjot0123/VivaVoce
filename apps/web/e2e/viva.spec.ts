import { expect, test } from "@playwright/test";
import { expectAccessible, loginAs, resetDemo } from "./helpers";

test.beforeEach(async ({ page }) => resetDemo(page));

const VAGUE = "It basically handles the requests and stores the data in the database and then returns it.";
const GOOD = "The assign_token function locks the latest token row with select for update so two orders never get the same token, and it increments the number inside the same transaction.";

test("sample project: prepare, typed viva with follow-up, scored report", async ({ page }) => {
  await loginAs(page, "student");
  await page.goto("/vivas/new?sample=1");
  await expect(page.getByText("canteen_report.pdf")).toBeVisible();
  await expect(page.getByText("vivavoce-demo/campus-canteen-queue")).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("button", { name: "Prepare my viva" }).click();

  // prep trace → ready
  await expect(page.getByText("What VivaVoce read")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText(/23 files/)).toBeVisible();
  await page.getByRole("button", { name: /Type your answers/ }).click();

  // room
  await expect(page).toHaveURL(/room\?typed=1/);
  await page.getByRole("button", { name: "Begin viva" }).click();
  const box = page.getByLabel("Your answer");
  await expect(box).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("timer")).toBeVisible();

  // Q1 vague → follow-up
  await box.fill(VAGUE);
  await page.getByRole("button", { name: "Submit answer" }).click();
  await expect(page.getByText("Follow-up to Q1")).toBeVisible({ timeout: 30_000 });
  await page.getByLabel("Your answer").fill(GOOD);
  await page.getByRole("button", { name: "Submit answer" }).click();
  await expect(page.getByText(/^Q2$/)).toBeVisible({ timeout: 30_000 });

  // practice hint (sample viva is created in exam mode by default → no hint button)
  await expect(page.getByRole("button", { name: /Hint/ })).toHaveCount(0);

  // Repeat reads the question again and keeps a typed draft
  await page.getByLabel("Your answer").fill("half an answer");
  await page.getByRole("button", { name: "Repeat question" }).click();
  await expect(page.getByLabel("Your answer")).toHaveValue("half an answer", { timeout: 30_000 });

  // skip Q2, then end
  await page.getByRole("button", { name: "Skip" }).click();
  await expect(page.getByText(/^Q3$/)).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: "End" }).click();
  await expect(page).toHaveURL(/report/, { timeout: 30_000 });
  await expect(page.getByRole("img", { name: /Score \d+ out of 16/ })).toBeVisible();
  await page.getByRole("button", { name: /^Q1/ }).click();
  await expect(page.getByText(/Follow-up:/)).toBeVisible();
  await expect(page.getByText("Not asked — time ran out.").first()).toBeHidden();
});

test("voice path records with a fake microphone and submits", async ({ page }) => {
  await loginAs(page, "student");
  await page.goto("/vivas/new?sample=1");
  await expect(page.getByText("canteen_report.pdf")).toBeVisible();
  await page.getByRole("radio", { name: /Practice/ }).check();
  await page.getByRole("button", { name: "Prepare my viva" }).click();
  await expect(page.getByText("Your 8 topics")).toBeVisible({ timeout: 30_000 });

  await page.getByRole("button", { name: "Check my microphone" }).click();
  await page.getByRole("button", { name: "Sounds good" }).click({ timeout: 15_000 });
  await expect(page.getByText("Microphone ready")).toBeVisible();
  await page.getByRole("button", { name: "Start viva" }).click();
  await page.getByRole("button", { name: "Begin viva" }).click();

  // question is spoken (browser voice fallback), then recording starts automatically
  await expect(page.getByRole("button", { name: /Stop recording/ })).toBeVisible({ timeout: 40_000 });
  await page.getByRole("button", { name: /Hint/ }).click();
  await expect(page.getByRole("dialog", { name: "Hint" })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.waitForTimeout(1500);
  await page.getByRole("button", { name: /Stop recording/ }).click();
  // the fake device has no words → "no answer"; the room moves on (no follow-up for no_answer)
  await expect(page.getByText(/couldn't hear that answer/i)).toBeVisible({ timeout: 30_000 });
});

test("practice walkthrough: after the hint, the cited code lights up the lines the student names", async ({ page }) => {
  await loginAs(page, "student");
  await page.goto("/vivas/new?sample=1");
  await page.getByRole("radio", { name: /Practice/ }).check();
  await page.getByRole("button", { name: "Prepare my viva" }).click();
  await page.getByRole("button", { name: /Type your answers/ }).click({ timeout: 30_000 });
  await page.getByRole("button", { name: "Begin viva" }).click();
  await expect(page.getByLabel("Your answer")).toBeVisible({ timeout: 30_000 });

  await page.getByRole("button", { name: /Hint/ }).click();
  await page.keyboard.press("Escape");
  const code = page.getByRole("region", { name: "Your code" });
  await expect(code.locator(".hl")).toHaveCount(0);
  const ident = (await code.innerText()).match(/\b[a-z]+_[a-z_]+\b|\b[a-z]+[A-Z]\w*\b/)![0];
  await page.getByLabel("Your answer").fill(`It calls ${ident} first.`);
  await expect(code.locator(".hl").first()).toBeVisible();
  await expectAccessible(page);
});
