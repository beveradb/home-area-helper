// Take a region's example picture (app/src/assets/example-<id>.jpg; see assets/README.md), headless.
// The region's example must already be in src/examples.ts (with any picture: it is replaced).
//
//   1. serve the build:   (in pipeline/) uv run python -c "from hah.serve import serve; from pathlib import Path; serve(Path('out'), 8850)"
//   2. run the app on it: VITE_DATA_URL=http://localhost:8850 npx vite --port 4400
//   3. node scripts/capture-example.mjs nz /nz [http://localhost:4400] [zoom steps in, default 0]
//
// It opens the region at 390 px wide and 2x, presses "See an example first", waits for the answer,
// makes the map the card's shape (362 x 158), fits it to the largest area, hides the controls and
// the target's pin, and saves the map panel (724 x 316).
import { chromium } from "@playwright/test";

const [id, path, base = "http://localhost:4400", zoomIn = "0"] = process.argv.slice(2);
if (!id || !path) {
  console.error("usage: node scripts/capture-example.mjs <region id> <path> [app url] [zoom steps]");
  process.exit(2);
}
const out = new URL(`../src/assets/example-${id}.jpg`, import.meta.url).pathname;
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });
page.on("pageerror", (e) => console.error("page error:", e.message));
await page.goto(base + path, { waitUntil: "networkidle" });
await page.getByRole("button", { name: /See an example first/ }).click();
await page.getByRole("heading", { level: 2, name: /areas? match/ }).waitFor({ timeout: 120_000 });
const frame = await page.evaluate(async (steps) => {
  const { getMapInstance } = await import("/src/map/instance.ts");
  const state = window.__hah.getState();
  const wrap = document.querySelector(".map-wrap");
  const el = document.querySelector(".map");
  for (const e of [wrap, el]) Object.assign(e.style, { height: "158px", width: "362px", display: "block", position: "relative", inset: "auto" });
  const map = getMapInstance();
  map.resize();
  // the largest area's outer ring, fitted with a little room, then the steps asked for
  const polys = state.result.result.coordinates;
  let best = null;
  for (const rings of polys) {
    const xs = rings[0].map((p) => p[0]);
    const ys = rings[0].map((p) => p[1]);
    const box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
    const size = (box[2] - box[0]) * (box[3] - box[1]);
    if (!best || size > best.size) best = { box, size };
  }
  if (best) map.fitBounds([[best.box[0], best.box[1]], [best.box[2], best.box[3]]], { padding: 18, animate: false });
  if (steps) map.setZoom(map.getZoom() + steps);
  for (const sel of [".maplibregl-ctrl", ".map-why", ".target-pin", ".maplibregl-marker"]) for (const n of document.querySelectorAll(sel)) n.style.display = "none";
  await new Promise((r) => map.once("idle", r));
  return { zoom: map.getZoom(), areas: polys.length };
}, Number(zoomIn));
await page.waitForTimeout(1500);
await page.locator(".map").screenshot({ path: out, type: "jpeg", quality: 82 });
console.log(out, frame);
await browser.close();
