import { expect, test } from "@playwright/test";

// Each region's address is its own pre-rendered page (scripts/prerender.mjs, src/seo/page.tsx):
// its own head and readable text without JavaScript, and the app starting on top of it as before.
// The e2e build writes the pages for every region in REGIONS; its data has only two (gb and us-sc,
// both Peterborough), so the app's own words below are the test regions'.

const b64 = (o: unknown) => Buffer.from(JSON.stringify(o)).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const LINK = `#s=${b64({ v: 3, c: "all", t: [{ l: "PE1 1QL", a: [-0.2499, 52.57453], m: { walk: 10 } }], f: {}, p: { channel: "rent", propertyType: "any" } })}`;

test("every address in the sitemap answers with its own page", async ({ request }) => {
  const sitemap = await (await request.get("/sitemap.xml")).text();
  const paths = [...sitemap.matchAll(/<loc>https:\/\/homearea\.info([^<]+)<\/loc>/g)].map((m) => m[1]).filter((p) => p !== "/");
  expect(paths.length).toBeGreaterThan(70);
  const titles = new Set<string>();
  for (const path of paths) {
    const res = await request.get(path);
    expect(res.status(), path).toBe(200);
    const html = await res.text();
    expect(html, path).toContain(`<link rel="canonical" href="https://homearea.info${path}" />`);
    const title = html.match(/<title>([^<]+)<\/title>/)?.[1] ?? "";
    expect(title, path).toMatch(/^Find the right area to rent or buy in .+ \| Home Area Helper$/);
    titles.add(title);
    expect(html, path).toContain("About the data in ");
    expect(html, path).toMatch(/<meta property="og:image" content="https:\/\/homearea\.info\/assets\/example-[^"]+\.jpg" \/>/);
  }
  expect(titles.size).toBe(paths.length);
  // the home page keeps the site's own head, and an address that isn't a region's is the app
  for (const path of ["/", "/alerts", "/us"]) {
    const html = await (await request.get(path)).text();
    expect(html, path).toContain("<title>Home Area Helper: find the right area to rent or buy in</title>");
    expect(html, path).toContain('<div id="root"></div>');
  }
});

test.describe("without JavaScript", () => {
  test.use({ javaScriptEnabled: false });

  test("a region's page reads as its first screen, with what its data is", async ({ page }) => {
    await page.goto("/us/sc");
    await expect(page.getByRole("heading", { name: "Is there somewhere you need to get to regularly?" })).toBeVisible();
    await expect(page.getByText("Looking in South Carolina.")).toBeVisible();
    const about = page.getByRole("region", { name: "About the data in South Carolina" });
    await expect(about).toContainText("Travel times");
    await expect(about).toContainText("Homes for sale and to rent are shown on the map inside each area.");
  });
});

test("the app starts on top of the page: the same first screen, and nothing moves", async ({ page }) => {
  // the data held back, to see the app's own first screen where the page's was
  await page.route("http://localhost:8799/**", () => undefined);
  await page.addInitScript(() => {
    const w = window as unknown as { shifts: number[] };
    w.shifts = [];
    new PerformanceObserver((l) => {
      for (const e of l.getEntries() as (PerformanceEntry & { value: number; hadRecentInput: boolean })[]) if (!e.hadRecentInput) w.shifts.push(e.value);
    }).observe({ type: "layout-shift", buffered: true });
  });
  await page.goto("/gb");
  // the app has mounted (the page's own copy of the pill does nothing, the app's names it)
  await expect(page.locator(".region-pill")).toContainText("Great Britain");
  await expect(page.getByText("Looking in Great Britain.")).toBeVisible();
  await page.waitForFunction(() => document.querySelector("#root .shell .map-wrap")?.children.length);
  const shifts = await page.evaluate(() => (window as unknown as { shifts: number[] }).shifts);
  // the web font replacing the fallback moves text a pixel or two; nothing else may move
  expect(shifts.reduce((a, b) => a + b, 0)).toBeLessThan(0.002);
});

test("once the region's data is in, its own words: the About block and the way to the explainer", async ({ page }) => {
  await page.goto("/gb");
  const about = page.getByRole("region", { name: "About the data in Peterborough (test region)" });
  await expect(about).toBeVisible();
  await about.getByRole("button", { name: "How the scores are made" }).click();
  await expect(page.getByRole("dialog")).toContainText("Overall deprivation");
});

test("a share link opened at a region's address still opens the search", async ({ page }) => {
  await page.goto(`/gb${LINK}`);
  await expect(page.getByRole("heading", { level: 2, name: /areas? match|Nowhere matches yet/ })).toBeVisible();
});
