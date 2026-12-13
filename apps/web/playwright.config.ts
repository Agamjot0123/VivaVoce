import { defineConfig, devices } from "@playwright/test";

const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000";

/** Runs against a seeded API (mock AI providers) and the Next server; reuses them if already running. */
export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: {
    baseURL: BASE,
    trace: "retain-on-failure",
    permissions: ["microphone"],
    launchOptions: { args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"] },
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /smoke\.spec\.ts/ },
  ],
  webServer: process.env.E2E_NO_SERVER ? undefined : [
    {
      command: "cd ../api && .venv/bin/python -m scripts.seed && .venv/bin/uvicorn app.main:app --port 8000",
      // tests never call real AI/speech services, even when the root .env has keys
      env: { AI_PROVIDER: "mock", SPEECH_PROVIDER: "mock", GEMINI_API_KEY: "", GROQ_API_KEY: "", SARVAM_API_KEY: "",
        ADMIN_EMAIL: "e2e-admin@vivavoce.test", ADMIN_PASSWORD: "e2e-admin-pass", ADMIN_NAME: "E2E Admin" },
      url: "http://127.0.0.1:8000/healthz",
      reuseExistingServer: true,
      timeout: 60_000,
    },
    { command: "npm run start -- -p 3000", url: BASE, reuseExistingServer: true, timeout: 60_000 },
  ],
});
