import { defineConfig, devices } from "@playwright/test";

/** Smoke test against the live site: `npx playwright test --config playwright.prod.config.ts` */
export default defineConfig({
  testDir: "e2e",
  testMatch: /prod\.spec\.ts/,
  timeout: 90_000,
  use: { baseURL: process.env.PROD_URL ?? "https://homearea.info", ...devices["Desktop Chrome"], viewport: { width: 1400, height: 900 } },
});
