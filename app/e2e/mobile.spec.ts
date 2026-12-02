import { expect, type Page, test } from "@playwright/test";

/** Every visible control outside the map that is under 44 px in either direction. */
const tooSmall = (page: Page) =>
  page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>("button, a, select, input")]
      .filter((el) => !el.closest(".map") && el.offsetParent !== null)
      .map((el) => ({ name: el.getAttribute("aria-label") ?? el.textContent?.trim().slice(0, 30), r: el.getBoundingClientRect() }))
      .filter((x) => x.r.width < 44 || x.r.height < 44)
      .map((x) => `${x.name} ${Math.round(x.r.width)}x${Math.round(x.r.height)}`),
  );

test("on a phone: a first visit asks where you are looking, with finger-sized rows and no map", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
  await expect(page.getByRole("img", { name: "Step 1 of 4" })).toBeVisible();
  await expect(page.getByTestId("map")).toBeHidden();
  const rows = page.locator(".option");
  await expect(rows).toHaveCount(2);
  for (const box of await rows.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().height))) expect(box).toBeGreaterThanOrEqual(66);
  expect(await tooSmall(page)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole("button", { name: /South Carolina/ }).click();
  await expect(page.getByRole("button", { name: /Yes, one place/ })).toBeVisible();
  await expect(page.getByRole("img", { name: "Step 2 of 4" })).toBeVisible();
  // the back arrow returns to the question
  await page.getByRole("button", { name: "Back" }).click();
  await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
});

test("on a phone: one question at a time, then the map above the area cards, all targets finger-sized", async ({ page }) => {
  await page.goto("/gb");
  const map = page.getByTestId("map");
  await expect(page.getByRole("button", { name: /Yes, one place/ })).toBeVisible();
  await expect(map).toBeHidden(); // the questions have the screen to themselves
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  const input = page.getByRole("combobox", { name: "Where do you need to get to?" });
  await input.fill("PE1 1QL");
  await page.getByRole("option", { name: /PE1 1QL/ }).first().click();
  await page.getByRole("checkbox", { name: "Walk" }).check();
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
  const heading = page.getByRole("heading", { level: 2, name: /areas? match/ });
  await expect(heading).toBeVisible({ timeout: 30_000 });
  const mapBox = (await map.boundingBox())!;
  const headBox = (await heading.boundingBox())!;
  expect(mapBox.y).toBeLessThan(headBox.y);
  expect(mapBox.width).toBeGreaterThan(300);
  // every control outside the map is at least 44 px in both directions
  expect(await tooSmall(page)).toEqual([]);
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await expect(page.getByRole("link", { name: "Zoopla" })).toBeVisible();
});

// Homes on the map (homes.spec.ts has the behaviour; this is the phone's layout and sizes).
const b64 = (o: unknown) => Buffer.from(JSON.stringify(o)).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const SC_SEARCH = `#s=${b64({ v: 3, g: "us-sc", c: "all", t: [{ l: "PE1 1QL", a: [-0.2499, 52.57453], m: { walk: 15 } }], f: {}, p: { channel: "buy", propertyType: "any" } })}`;

test("on a phone: homes show on the map above a short sheet, with every control finger-sized", async ({ page }) => {
  await page.route("https://challenges.cloudflare.com/**", (route) =>
    route.fulfill({ contentType: "application/javascript", body: `window.turnstile = { render(el, o) { this.o = o; this.reset(); return "w"; }, reset() { setTimeout(() => this.o.callback("t" + Math.random()), 30); }, remove() {} };` }),
  );
  await page.goto(`/us/sc${SC_SEARCH}`);
  await expect(page.getByRole("heading", { level: 2, name: /areas? match/ })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  const sheet = page.getByRole("dialog");
  await expect(sheet.getByRole("button", { name: "Show homes" })).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
  await sheet.getByRole("button", { name: "Show homes" }).click();
  await expect(page.locator(".homes-title")).toHaveText(/homes? in view/);
  // what "Show homes" covers stays on show in the short sheet, next to the way out
  await expect(sheet.getByText("Homes load for each area you open. Hide homes to stop.")).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
  // the map is the answer: the sheet leaves all of it, and every pin, in the clear
  const map = (await page.getByTestId("map").boundingBox())!;
  const top = async () => (await sheet.boundingBox())!.y;
  expect(await top()).toBeGreaterThanOrEqual(map.y + map.height);
  for (const pin of await page.locator(".home-pin").all()) expect((await pin.boundingBox())!.y).toBeLessThan(await top());
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  // a home's card is still clear of the map
  await page.locator(".home-pin").filter({ hasText: "$" }).first().click();
  await expect(sheet.getByRole("link", { name: "View on Redfin" })).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
  expect(await top()).toBeGreaterThanOrEqual(map.y + map.height);
  await sheet.getByRole("button", { name: "All homes" }).click();
  // filters and the list open on request
  await sheet.getByRole("button", { name: "Filters" }).click();
  await expect(sheet.getByRole("textbox", { name: "Maximum price" })).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
  await sheet.getByRole("button", { name: "List" }).click();
  await expect(sheet.getByRole("list", { name: "Homes in view, cheapest first" }).getByRole("link").first()).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
  // changing the search (a chip above the map) takes the homes away with the old answer
  await page.getByRole("button", { name: /15 min walk to/ }).click();
  await expect(page.locator(".home-pin")).toHaveCount(0);
  await expect(page.getByRole("combobox", { name: "Walk: longest journey" })).toBeVisible();
});
