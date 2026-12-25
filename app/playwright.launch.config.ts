import { defineConfig, devices } from "@playwright/test";

/** The launch rehearsal (e2e/launch, docs/LAUNCH.md): the live site, on phones first and in three browsers. */
const chrome = process.env.HAH_CHROME_ARGS ? { launchOptions: { args: [process.env.HAH_CHROME_ARGS] } } : {};
export default defineConfig({
  testDir: "e2e/launch",
  outputDir: "test-results/launch-traces",
  timeout: 240_000,
  workers: Number(process.env.HAH_WORKERS ?? 4),
  fullyParallel: true,
  reporter: "line",
  use: { baseURL: process.env.HAH_APP_URL ?? "https://homearea.info", locale: "en-GB", actionTimeout: 20_000 },
  projects: [
    { name: "iphone", use: { ...devices["iPhone 13"] } },
    { name: "pixel", use: { ...devices["Pixel 7"], ...chrome } },
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1400, height: 900 }, ...chrome } },
    { name: "safari", use: { ...devices["Desktop Safari"], hasTouch: true } /* pressed with taps: e2e/launch/fingers.ts */ },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
  ],
});
