/**
 * What people do besides the main journey (docs/LAUNCH.md): share, refresh, go back, mistype, lose
 * signal, use a small phone, compare towns. Same rules as launch.spec.ts: the live data, no visit
 * counted, "Show homes" never pressed.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { expect, type Page, test } from "@playwright/test";
import { fingers } from "./fingers";

const OUT = `test-results/launch/${process.env.HAH_RUN ?? "latest"}`;
mkdirSync(OUT, { recursive: true });
const answer = (p: Page) => p.getByRole("heading", { level: 2, name: /areas? match|Nowhere matches yet/ });
const link = (o: object) => `#s=${Buffer.from(JSON.stringify(o)).toString("base64url")}`;
const LEEDS = link({ v: 3, c: "all", t: [{ l: "Leeds", a: [-1.5476, 53.7946], m: { cycle: 20 } }], f: {}, p: { channel: "rent", propertyType: "any" } });
const shot = (p: Page, n: string) => p.screenshot({ path: `${OUT}/flow-${n}.jpg`, type: "jpeg", quality: 60 });
const only = (...names: string[]) => test.beforeEach(({ page: _ }, info) => test.skip(!names.includes(info.project.name), "another device"));

let errors: string[];
test.beforeEach(async ({ page }, info) => {
  fingers(page, info);
  errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.route(/goatcounter\.com|gc\.zgo\.at|cloudflareinsights\.com/, (r) => r.abort());
});
test.afterEach(() => expect(errors).toEqual([]));

test.describe("arriving at the bare address", () => {
  only("iphone");
  for (const [tz, first] of [["Europe/London", "Great Britain"], ["America/Chicago", "United States"], ["America/Toronto", /Canada|United States/], ["Europe/Paris", "France"], ["Asia/Tokyo", /./], ["Africa/Lagos", /./], ["Australia/Sydney", "Australia"], ["America/Sao_Paulo", "Brazil"]] as const)
    test.describe(tz, () => {
      test.use({ timezoneId: tz });
      test(`sees their own place first (${tz})`, async ({ page }) => {
        await page.goto("/");
        await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
        await expect(page.locator(".option").first()).toContainText(first);
        await page.locator(".option").first().click();
        await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible();
      });
    });
});

test.describe("comparing towns", () => {
  only("pixel");
  const TOWNS: [string, string, string | null][] = [
    ["/gb", "London Kings Cross", "Peterborough"], ["/us/ny", "Grand Central", null], ["/us/tx", "Downtown Austin", null], ["/fr", "Gare de Lyon", null], ["/de", "Frankfurt Hauptbahnhof", null],
    ["/es", "Atocha", null], ["/nl", "Utrecht Centraal", "Amersfoort"], ["/ie", "Heuston Station", null], ["/au", "Central Station, Sydney", null], ["/ca", "Union Station, Toronto", null], ["/br", "Avenida Paulista", null], ["/it", "Milano Centrale", null],
  ];
  for (const [path, near, expects] of TOWNS)
    test(`${path}: towns within an hour of ${near}, then one town's areas`, async ({ page }) => {
      await page.goto(`${path}/cities`);
      const count = page.getByRole("heading", { name: /\d.* towns? fit/ });
      await expect(count).toBeVisible({ timeout: 30_000 });
      const all = await count.innerText();
      await page.getByLabel("Near enough to somewhere you need to get to?").fill(near);
      await page.getByRole("listbox").getByRole("option").first().click();
      await page.getByLabel("For at most").selectOption("60");
      await expect(page.getByText(/Working out the (journey|trip)s/)).toHaveCount(0, { timeout: 60_000 });
      await expect(page.locator(".town").first()).toContainText(/min (by|on)/, { timeout: 60_000 });
      const near60 = await count.innerText();
      const names = await page.locator(".town b").allInnerTexts();
      writeFileSync(`${OUT}/flow-towns${path.replace(/\//g, "-")}.txt`, `${near}: ${all} -> ${near60}: ${names.slice(0, 12).join(", ")}\n`);
      if (expects) {
        const more = page.getByRole("button", { name: /^Show all/ });
        if (await more.count()) await more.click();
        await expect(page.locator(".town b", { hasText: expects }).first()).toBeAttached();
      }
      await shot(page, `towns${path.replace(/\//g, "-")}`);
      await page.getByRole("button", { name: /^Find areas in/ }).first().click();
      await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
      await expect(answer(page)).toContainText(/areas? match/, { timeout: 90_000 });
    });
});

test.describe("sharing and coming back", () => {
  only("iphone", "firefox");
  test("a friend's link opens on the answer, survives a refresh, and Back leaves nothing broken", async ({ page }) => {
    await page.goto("/gb");
    await page.goto(`/gb${LEEDS}`);
    await expect(answer(page)).toContainText(/areas? match/, { timeout: 60_000 });
    const said = await answer(page).innerText();
    await page.reload();
    await expect(answer(page)).toHaveText(said, { timeout: 60_000 });
    await expect(page.getByRole("button", { name: /^Homes/ }).first()).toBeVisible();
    await page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: /^Search/ }).click();
    await page.goBack();
    await expect(page.getByRole("heading", { level: 2 }).first()).toBeVisible();
  });
  test("a link pasted into a tab that's already on the site opens", async ({ page }) => {
    await page.goto("/gb");
    await expect(page.getByRole("button", { name: /Yes, one place/ })).toBeVisible();
    await page.waitForTimeout(3000);
    await page.goto(`/gb${LEEDS}`);
    await expect(answer(page)).toContainText(/areas? match/, { timeout: 60_000 });
  });
  test("saved, closed, and found again", async ({ page }) => {
    await page.goto(`/gb${LEEDS}`);
    await expect(answer(page)).toContainText(/areas? match/, { timeout: 60_000 });
    await page.getByRole("button", { name: "Save", exact: true }).click();
    await page.locator(".save-form").getByRole("button", { name: "Save" }).click();
    await expect(page.getByText("Saved on this device.", { exact: true })).toBeVisible();
    await page.goto("about:blank");
    await page.goto("/gb");
    await page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: /^Saved/ }).click();
    await expect(page.getByText(/Leeds/).first()).toBeVisible();
  });
});

test.describe("getting it wrong", () => {
  only("iphone", "desktop");
  test("a place in another country is offered there", async ({ page }) => {
    await page.goto("/gb");
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    await page.getByRole("combobox", { name: "Where do you need to get to?" }).fill("Eiffel Tower, Paris");
    await shot(page, "elsewhere");
    await expect(page.getByText(/France/).first()).toBeVisible({ timeout: 30_000 });
  });
  test("nonsense says so, and offers to tell us", async ({ page }) => {
    await page.goto("/gb");
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    await page.getByRole("combobox", { name: "Where do you need to get to?" }).fill("zxqv blorptown 99");
    await expect(page.getByText(/Nothing in .* matches/).first()).toBeVisible({ timeout: 40_000 });
    await expect(page.getByRole("button", { name: /Tell us/ }).first()).toBeVisible();
  });
  test("asking for too much: told why, and one press loosens it", async ({ page }) => {
    await page.goto(`/gb${link({ v: 3, c: "all", t: [{ l: "Barking", a: [0.08, 51.54], m: { walk: 5 } }], f: { overall: 10 }, p: { channel: "rent", propertyType: "any" } })}`);
    await expect(answer(page)).toHaveText("Nowhere matches yet", { timeout: 60_000 });
    await shot(page, "nowhere");
    for (let i = 0; i < 6 && /Nowhere/.test(await answer(page).innerText()); i++) {
      await page.getByRole("button", { name: /^(Loosen|Drop)/ }).first().click();
      await page.waitForTimeout(2500);
    }
    await expect(answer(page)).toContainText(/areas? match/, { timeout: 30_000 });
  });
});

test.describe("a bad signal", () => {
  only("pixel");
  test("slow 4G on a cheap phone: the first screen and a London answer, timed", async ({ page, context }) => {
    const cdp = await context.newCDPSession(page);
    await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: (1.6e6) / 8, uploadThroughput: (7.5e5) / 8 });
    await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
    let t = Date.now();
    await page.goto("/gb");
    await page.getByRole("button", { name: /Yes, one place/ }).click({ timeout: 60_000 });
    await page.getByRole("combobox", { name: "Where do you need to get to?" }).waitFor({ timeout: 90_000 });
    const first = Date.now() - t;
    await page.goto(`/gb${link({ v: 3, c: "all", t: [{ l: "Canary Wharf", a: [-0.0186, 51.5035], m: { transit: 45 } }], f: {}, p: { channel: "rent", propertyType: "any" } })}`);
    await page.reload();
    t = Date.now();
    await expect(answer(page)).toContainText(/areas? match/, { timeout: 180_000 });
    writeFileSync(`${OUT}/flow-slow.txt`, `first question answered ${first} ms; London, 45 min by public transport ${Date.now() - t} ms\n`);
    await shot(page, "slow");
  });
  test("the signal drops during a search: it says so, and works once it's back", async ({ page }) => {
    await page.goto("/gb");
    await expect(page.getByRole("button", { name: /Yes, one place/ })).toBeEnabled();
    await page.waitForTimeout(3000);
    await page.context().route(/data\.homearea\.info\/.*(roads|transit)/, (r) => r.abort());
    await page.evaluate((h) => { location.hash = h; }, LEEDS);
    await page.reload();
    await expect(page.getByRole("button", { name: "Try again" })).toBeVisible({ timeout: 90_000 });
    await expect(page.getByText(/Check your connection/)).toBeVisible();
    await shot(page, "dropped");
    await expect(page.getByText(/failed to fetch|load failed|networkerror/i)).toHaveCount(0); // the browser's words, not ours
    await page.context().unroute(/data\.homearea\.info\/.*(roads|transit)/);
    await page.getByRole("button", { name: "Try again" }).click();
    await expect(answer(page)).toContainText(/areas? match/, { timeout: 90_000 });
  });
});

test.describe("a very small phone", () => {
  only("iphone");
  test.use({ viewport: { width: 320, height: 568 } });
  test("nothing runs off the side, and the first area's Homes button is on the first screen or a short scroll", async ({ page }) => {
    for (const path of ["/", "/gb", "/gb/cities", `/gb${LEEDS}`]) {
      await page.goto(path);
      if (path.includes("#")) await expect(answer(page)).toContainText(/areas? match/, { timeout: 60_000 });
      await page.waitForTimeout(1500);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth), path).toBeLessThanOrEqual(1);
    }
    await shot(page, "tiny");
    const y = await page.getByRole("button", { name: /^Homes/ }).first().evaluate((b) => b.getBoundingClientRect().top);
    expect(y).toBeLessThan(568 * 1.5);
  });
});

test.describe("by keyboard alone", () => {
  only("desktop");
  test("from the first question to an answer without a mouse", async ({ page }) => {
    await page.goto("/gb");
    await page.getByRole("button", { name: /Yes, one place/ }).focus();
    await page.keyboard.press("Enter");
    await page.getByRole("combobox", { name: "Where do you need to get to?" }).focus();
    await page.keyboard.type("Leeds station");
    await page.getByRole("listbox").getByRole("option").first().waitFor();
    await expect(page.getByRole("listbox")).toHaveAttribute("aria-busy", "false", { timeout: 20_000 });
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("Enter");
    await page.getByRole("checkbox", { name: "Cycle" }).focus();
    await page.keyboard.press("Space");
    await page.getByRole("button", { name: "Next" }).focus();
    await page.keyboard.press("Enter");
    const show = page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ });
    await show.waitFor();
    await show.focus();
    await page.keyboard.press("Enter");
    await expect(answer(page)).toContainText(/areas? match/, { timeout: 60_000 });
  });
});
