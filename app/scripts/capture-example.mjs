// The picture on a region's example card (src/assets/example-<region>.jpg), taken headless from
// the app's own map: assets/README.md says how they were made by hand. Needs the app running in
// dev mode against a build of the region (see docs/ADDING-A-REGION.md, step 6):
//
//   VITE_DATA_URL=http://localhost:8870 npx vite --port 4410 &
//   node scripts/capture-example.mjs http://localhost:4410 us-vt [more regions…]
//
// The region needs its row in src/examples.ts first (any picture will do as a stand-in). It
// prints how many areas the example found: a picture of none is not an example.
import { chromium } from "@playwright/test";

const [app, ...regions] = process.argv.slice(2);
const zoomSteps = Number(process.env.ZOOM_STEPS ?? 0);
const browser = await chromium.launch(); // headless: no window
for (const region of regions) {
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
  try {
    await page.goto(`${app}/${region.replace("-", "/")}`);
    await page.getByRole("button", { name: /See an example first/ }).click({ timeout: 60_000 });
    // the answer: area cards, or the note that nothing matched
    await page.waitForFunction(() => window.__hah.getState().result != null, null, { timeout: 180_000 }).catch(() => {});
    await page.waitForTimeout(1500);
    const areas = await page.locator(".area-main").count();
    // the map tab on a phone, shaped like the card's picture
    await page.addStyleTag({ content: ".map-wrap, .map { height: 158px !important; } .maplibregl-ctrl, .map-why, .target-pin, .maplibregl-marker { display: none !important; }" });
    const tab = page.getByRole("tab", { name: /Map/ });
    if (await tab.count()) await tab.first().click().catch(() => {});
    await page.waitForTimeout(800);
    const map = page.locator(".map").first();
    const box = await map.boundingBox();
    for (let i = 0; i < zoomSteps; i++) {
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
      await page.mouse.wheel(0, -300);
      await page.waitForTimeout(900);
    }
    await page.waitForLoadState("networkidle").catch(() => {});
    await page.waitForTimeout(2500);
    await map.screenshot({ path: `src/assets/example-${region}.jpg`, type: "jpeg", quality: 82 });
    console.log(`${region}: ${areas} areas, ${Math.round(box.width)}x${Math.round(box.height)}`);
  } catch (e) {
    console.log(`${region}: FAILED ${String(e).split("\n")[0]}`);
    await page.screenshot({ path: `/private/tmp/claude-502/s/288136211427/scratchpad/shots/fail-${region}.png` }).catch(() => {});
  }
  await page.close();
}
await browser.close();
