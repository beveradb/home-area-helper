import { expect, type Page, test } from "@playwright/test";

/** Every visible control outside the map that is under 44 px in either direction. */
const tooSmall = (page: Page) =>
  page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>("button, a, select, input")]
      .filter((el) => !el.closest(".map") && el.offsetParent !== null && !el.closest("details:not([open]) > :not(summary)"))
      // a box inside its label is pressed anywhere on the label: that's the target to measure
      .map((el) => ({ name: el.getAttribute("aria-label") ?? el.closest("label")?.textContent?.trim().slice(0, 30) ?? el.textContent?.trim().slice(0, 30), r: (el.matches("input[type=checkbox], input[type=radio]") && el.closest("label") ? el.closest("label")! : el).getBoundingClientRect() }))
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
  // the same two levels as on a desktop: the country, then its state
  await page.getByRole("button", { name: /United States/ }).click();
  await expect(page.getByRole("heading", { name: "Where in the United States?" })).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
  await page.getByRole("button", { name: /South Carolina/ }).click();
  await expect(page.getByRole("button", { name: /Yes, one place/ })).toBeVisible();
  await expect(page.getByRole("img", { name: "Step 2 of 4" })).toBeVisible();
  // the back arrow returns to the question, at the state's country
  await page.getByRole("button", { name: "Back" }).click();
  await expect(page.getByRole("heading", { name: "Where in the United States?" })).toBeVisible();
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
  await page.keyboard.press("Escape");
  // "+ Area" closed without choosing a place leaves no empty limit behind
  await page.getByRole("button", { name: "Area", exact: true }).click();
  await page.getByRole("button", { name: "Close" }).click();
  await expect(page.locator(".chips")).not.toContainText("Within");
  await expect(page.getByRole("button", { name: "Area", exact: true })).toBeVisible();
  // under the answer, a way to begin a new search (the region pill in the header changes country)
  await page.getByRole("button", { name: "Start again" }).click();
  await expect(page.getByRole("button", { name: /Yes, one place/ })).toBeVisible();
  await expect(page.getByText("Search cleared.")).toBeVisible();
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
  // every filter section, opened, is finger-sized too, and nothing runs off the side
  await sheet.getByText(/^More filters/).click();
  for (const section of ["Size", "Must haves", "Kinds of housing", "The listing"]) await sheet.getByText(section, { exact: true }).click();
  await expect(sheet.getByRole("group", { name: "Senior (55+)" })).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await sheet.getByRole("button", { name: "List" }).click();
  await expect(sheet.getByRole("list", { name: "Homes in view, cheapest first" }).getByRole("link").first()).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
  // changing the search (a chip above the map) takes the homes away with the old answer
  await page.getByRole("button", { name: /15 min walk to/ }).click();
  await expect(page.locator(".home-pin")).toHaveCount(0);
  await expect(page.getByRole("combobox", { name: "Walk: longest journey" })).toBeVisible();
});

/** Anything visible (outside the map) that runs off the side of the screen, and sideways scroll. */
const offScreen = (page: Page) =>
  page.evaluate(() => {
    const w = window.innerWidth;
    const out = [...document.querySelectorAll<HTMLElement>("body *")]
      .filter((el) => !el.closest(".map, .maplibregl-map") && el.offsetParent !== null && el.getClientRects().length)
      .filter((el) => {
        const r = el.getBoundingClientRect();
        // inside a strip that scrolls sideways (the chips), each item need only fit the screen itself
        let s: HTMLElement | null = el.parentElement;
        while (s && !(["auto", "scroll"].includes(getComputedStyle(s).overflowX) && s.scrollWidth > s.clientWidth + 1)) s = s.parentElement;
        if (s && s !== document.documentElement && s !== document.body) return r.width > w - 8;
        return r.width > 0 && (r.left < -1 || r.right > w + 1);
      })
      // report the outermost offenders only
      .filter((el, _, all) => !all.some((o) => o !== el && o.contains(el)))
      .map((el) => `${el.tagName.toLowerCase()}.${[...el.classList].join(".")} "${el.textContent?.trim().slice(0, 30)}" ${Math.round(el.getBoundingClientRect().left)}..${Math.round(el.getBoundingClientRect().right)}`);
    if (document.documentElement.scrollWidth > w) out.push(`page scrolls sideways: ${document.documentElement.scrollWidth} > ${w}`);
    return out;
  });

// The header overflow of 2026-12-02 was caught by luck. Every screen and sheet at phone width,
// with the longest things people paste, must fit across the screen.
test("on a phone: every screen and sheet fits across the screen, even with a long pasted place", async ({ page }) => {
  const long = "John R. Welsh Humanities Building, 1620 College Street, Columbia, South Carolina 29208, United States of America";
  const search = `#s=${b64({ v: 3, g: "us-sc", c: "all", t: [{ l: long, a: [-0.2499, 52.57453], m: { walk: 15, cycle: 10 } }], f: { overall: 5 }, p: { channel: "buy", propertyType: "any" } })}`;
  const check = async (where: string) => expect(await offScreen(page), where).toEqual([]);
  await page.goto(`/us/sc${search}`);
  await expect(page.getByRole("heading", { level: 2, name: /areas? match|Nowhere matches yet/ })).toBeVisible({ timeout: 30_000 });
  await check("areas, with the long place in a chip");
  await page.getByRole("button", { name: "Why these areas?" }).click();
  await check("why these areas");
  await page.getByRole("button", { name: "Done" }).click();
  await page.getByRole("button", { name: "Check a place" }).click();
  await page.getByRole("dialog").getByRole("combobox").fill(long);
  await page.waitForTimeout(500);
  await check("check a place, long text typed");
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "How this works" }).click();
  await check("how this works");
  await page.getByRole("dialog").getByRole("button", { name: "How the scores are made" }).click();
  await expect(page.getByRole("dialog").getByRole("heading", { level: 3, name: "Travel times" })).toBeVisible();
  await check("how the scores are made");
  // polled: once in CI the sheet's Close measured just under 44 px while the sheet was settling
  await expect.poll(() => tooSmall(page)).toEqual([]);
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog").getByRole("heading", { level: 2, name: "How this works" })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: /^Showing South Carolina/ }).click();
  await check("region menu");
  await page.getByRole("button", { name: /^Keep South Carolina/ }).click();
  await page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: /^Search/ }).click();
  await check("search summary");
  await page.getByRole("button", { name: new RegExp(`walk.*to ${long.slice(0, 20)}`) }).first().click();
  await check("place edit sheet");
  await page.keyboard.press("Escape");
  await page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: /^Saved/ }).click();
  await page.getByRole("textbox", { name: "Save the current search as" }).fill(long);
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await check("saved, with a long name");
  // the questions from the start, with the long place typed in
  await page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: /^Search/ }).click();
  await page.getByRole("button", { name: "Start again" }).click();
  await check("step 1");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  await page.getByRole("combobox", { name: "Where do you need to get to?" }).fill(long);
  await page.waitForTimeout(500);
  await check("step 2, long text typed");
});

test("on a phone: when homes can't be fetched, the apology and its email are finger-sized too", async ({ page }) => {
  await page.route("https://challenges.cloudflare.com/**", (route) =>
    route.fulfill({ contentType: "application/javascript", body: `window.turnstile = { render(el, o) { this.o = o; this.reset(); return "w"; }, reset() { setTimeout(() => this.o.callback("t" + Math.random()), 30); }, remove() {} };` }),
  );
  await page.route("**/v1/listings", (route) => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ error: "unavailable", retryAfter: 600 }) }));
  await page.goto(`/us/sc${SC_SEARCH}`);
  await expect(page.getByRole("heading", { level: 2, name: /areas? match/ })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  const sheet = page.getByRole("dialog");
  await sheet.getByRole("button", { name: "Show homes" }).click();
  await expect(sheet.getByRole("note").getByRole("button", { name: "Report a problem" })).toBeVisible();
  expect(await tooSmall(page)).toEqual([]);
});

test("on a phone: comparing towns, the map above the choices, every control a finger wide", async ({ page }) => {
  await page.goto("/gb/cities");
  await expect(page.getByRole("heading", { name: "4 towns fit" })).toBeVisible();
  await expect(page.getByTestId("map")).toBeVisible();
  for (const name of ["More to compare", "How these are counted"]) await page.getByText(name).click();
  expect(await tooSmall(page)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
});
