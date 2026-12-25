import { defineConfig, devices } from "@playwright/test";

const DATA_PORT = 8799;
const APP_PORT = 4317;
// the us-sc test region's manifest names this address as its listings service
const LISTINGS_PORT = 8797;

export default defineConfig({
  testDir: "e2e",
  testMatch: /.*\.spec\.ts/,
  testIgnore: [/prod\.spec\.ts/, /live\//, /e2e\/launch\//],
  timeout: 60_000,
  retries: process.env.CI ? 1 : 0,
  // GitHub's runners have 4 cores; Playwright's default would use 2
  workers: process.env.CI ? 4 : undefined,
  use: { baseURL: `http://localhost:${APP_PORT}`, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1400, height: 900 } }, testIgnore: [/(mobile|prod)\.spec\.ts/, /live\//, /e2e\/launch\//] },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /mobile\.spec\.ts/ },
  ],
  webServer: [
    { command: `node e2e/serve-data.mjs`, port: DATA_PORT, env: { PORT: String(DATA_PORT) }, reuseExistingServer: !process.env.CI },
    { command: `node e2e/stub-listings.mjs`, port: LISTINGS_PORT, env: { PORT: String(LISTINGS_PORT), STUB_DELAY_MS: "50" }, reuseExistingServer: !process.env.CI },
    {
      command: `VITE_DATA_URL=http://localhost:${DATA_PORT} npx vite build --outDir dist-e2e && npx vite build --ssr && node scripts/prerender.mjs dist-e2e && npx vite preview --outDir dist-e2e --port ${APP_PORT} --strictPort`,
      port: APP_PORT,
      timeout: 120_000,
      reuseExistingServer: !process.env.CI,
    },
  ],
});
