import { defineConfig, devices } from "@playwright/test";

/**
 * Persona journeys against real data (e2e/live/). Two ways to run:
 *
 *   HAH_APP_URL=https://homearea.info npx playwright test -c playwright.live.config.ts   # the live site
 *   npx playwright test -c playwright.live.config.ts                                    # this checkout, live data
 *
 * The second builds the app with VITE_DATA_URL pointing at the live data host, so a change can be
 * checked against real data before it ships.
 */
const APP = process.env.HAH_APP_URL;
const PORT = 4318;

export default defineConfig({
  testDir: "e2e/live",
  timeout: 180_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["line"], ["json", { outputFile: "test-results/live.json" }]] : "line",
  use: { baseURL: APP ?? `http://localhost:${PORT}`, trace: "retain-on-failure", ...devices["Desktop Chrome"], viewport: { width: 1400, height: 900 } },
  webServer: APP
    ? undefined
    : {
        command: `VITE_DATA_URL=${process.env.HAH_DATA_URL ?? "https://data.homearea.info"} npx vite build --outDir dist-live && npx vite preview --outDir dist-live --port ${PORT} --strictPort`,
        port: PORT,
        timeout: 180_000,
        reuseExistingServer: !process.env.CI,
      },
});
