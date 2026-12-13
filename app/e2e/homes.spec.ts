import { expect, type Page, type Request, test } from "@playwright/test";

// Homes on the map, in the us-sc test region (Peterborough's data dressed as South Carolina).
// Its manifest names a stub of the listings service (e2e/stub-listings.mjs, started by the
// Playwright config), and Cloudflare Turnstile's script is replaced by a few lines that hand
// back a token. Nothing here reaches a real service.

const b64 = (o: unknown) => Buffer.from(JSON.stringify(o)).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const search = (region: string | null, minutes = 15) => `#s=${b64({ v: 3, ...(region ? { g: region } : {}), c: "all", t: [{ l: "PE1 1QL", a: [-0.2499, 52.57453], m: { walk: minutes } }], f: {}, p: { channel: "buy", propertyType: "any" } })}`;

const LISTINGS = "localhost:8797";
const TURNSTILE = "challenges.cloudflare.com";
// like the real one: render runs the check, reset runs it again, each handing back a new token
const FAKE_TURNSTILE = `window.turnstile = { render(el, o) { this.o = o; this.reset(); return "w"; }, reset() { setTimeout(() => this.o.callback("e2e-token-" + Math.random()), 30); }, remove() {} };`;

const answer = (page: Page) => page.getByRole("heading", { level: 2, name: /areas? match/ });
const sheet = (page: Page) => page.getByRole("dialog");
const pins = (page: Page) => page.locator(".home-pin");
const count = (page: Page) => page.locator(".homes-title");

interface Seen {
  turnstile: Request[];
  session: Request[];
  listings: Request[];
  chunk: Request[];
}

/** Open the region with a finished search, watching everything the homes feature could ask for. */
async function start(page: Page, opts: { turnstile?: string } = {}): Promise<Seen> {
  const seen: Seen = { turnstile: [], session: [], listings: [], chunk: [] };
  page.on("pageerror", (e) => console.log("pageerror:", e.message));
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (u.hostname === TURNSTILE) seen.turnstile.push(r);
    if (u.host === LISTINGS && r.method() === "POST") (u.pathname === "/v1/session" ? seen.session : seen.listings).push(r);
    if (/ListingsSheet/.test(u.pathname)) seen.chunk.push(r);
  });
  await page.route(`https://${TURNSTILE}/**`, (route) => route.fulfill({ contentType: "application/javascript", body: opts.turnstile ?? FAKE_TURNSTILE }));
  await page.goto(`/us/sc${search("us-sc")}`);
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  return seen;
}

async function showHomes(page: Page) {
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await page.getByRole("button", { name: "Show homes" }).click();
}

test("Homes opens a sheet that leaves the map usable, and nothing is asked of anyone before Show homes", async ({ page }) => {
  const seen = await start(page);
  expect(seen.chunk).toHaveLength(0); // the feature's code isn't even fetched until it is wanted
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await expect(sheet(page)).toBeVisible();
  await expect(sheet(page)).toHaveClass(/\bedit\b/);
  expect(await sheet(page).evaluate((d: HTMLDialogElement) => d.matches(":modal"))).toBe(false);
  await expect(sheet(page)).toContainText("Showing homes sends this area’s outline and the choices above to homearea.info’s own server, which fetches listings from property sites");
  await expect(sheet(page)).toContainText("Nothing else about your search is sent, there are no accounts and no cookies.");
  // the form is the region's: dollars, no British-only options, no portal links
  await expect(sheet(page).getByText("Price, $")).toBeVisible();
  await expect(sheet(page).getByRole("checkbox", { name: "Townhouse" })).toBeVisible();
  await expect(sheet(page).getByRole("checkbox", { name: "Semi-detached" })).toHaveCount(0);
  await expect(sheet(page).getByRole("checkbox", { name: "Garden" })).toHaveCount(0);
  await expect(sheet(page).getByRole("link")).toHaveCount(0);
  // changing what you're looking for asks nothing either
  await sheet(page).getByRole("radio", { name: "Rent" }).check();
  await sheet(page).getByRole("radio", { name: "Buy" }).check();
  await page.waitForTimeout(1200);
  expect(seen.turnstile).toHaveLength(0);
  expect(seen.session).toHaveLength(0);
  expect(seen.listings).toHaveLength(0);
  await expect(pins(page)).toHaveCount(0);

  await page.getByRole("button", { name: "Show homes" }).click();
  await expect(count(page)).toHaveText(/^\d+ homes? in view$/);
  expect(await pins(page).count()).toBeGreaterThan(0);
  expect(seen.turnstile).toHaveLength(1);
  expect(seen.session).toHaveLength(1);
  expect(seen.listings.length).toBeGreaterThan(0);
  // only the region, the channel, the outline and the filters leave the browser
  for (const r of seen.listings) {
    const body = r.postDataJSON();
    expect(Object.keys(body).sort()).toEqual(["channel", "filters", "polygon", "region"]);
    expect(body.filters).toEqual({ more: { senior: "hide" } }); // the one default for buying: 55+ communities hidden
    expect(body).toMatchObject({ region: "us-sc", channel: "buy", polygon: { type: "Polygon" } });
    expect(r.headers().authorization).toBe("Bearer stub-session");
    expect(r.postData()!.length).toBeLessThan(64 * 1024);
  }
  // the source is credited on the map, with a link, wherever homes are drawn
  const credit = page.getByTestId("map").getByRole("link", { name: "Listings via Redfin" });
  await expect(credit).toHaveAttribute("href", "https://www.redfin.com");
  await expect(credit).toHaveAttribute("rel", "noopener noreferrer");
  await expect(sheet(page)).toContainText("Listings via Redfin");
});

test("a pin has a name, opens a card for its home, and the card's one link goes to the listing", async ({ page }) => {
  await start(page);
  await showHomes(page);
  await expect(count(page)).toHaveText(/homes? in view/);
  const pin = pins(page).filter({ hasText: "$" }).first();
  await expect(pin).toHaveAccessibleName(/^\$[\d,]+, (\d+ beds?|Studio), \d+ \w+/);
  // reachable and pressable from the keyboard
  await pin.focus();
  await page.keyboard.press("Enter");
  const card = sheet(page).locator(".home-card");
  await expect(card).toBeFocused();
  await expect(card.getByRole("heading")).toHaveText(/^\$[\d,]+$/);
  await expect(pin).toHaveAttribute("aria-pressed", "true");
  const link = card.getByRole("link", { name: "View on Redfin" });
  await expect(link).toHaveAttribute("href", /^https:\/\/www\.redfin\.com\/SC\/Charleston\/home\/\d+$/);
  await expect(link).toHaveAttribute("target", "_blank");
  await expect(link).toHaveAttribute("rel", "noopener noreferrer");
  await expect(card.getByRole("link")).toHaveCount(1);
  // a photo, when there is one, comes straight from its host, lazily, and says nothing of where it is shown
  const img = card.locator("img");
  if (await img.count()) {
    await expect(img).toHaveAttribute("loading", "lazy");
    await expect(img).toHaveAttribute("referrerpolicy", "no-referrer");
  }
  // Escape closes the card first, and focus goes back to the pin; the sheet stays
  await page.keyboard.press("Escape");
  await expect(card).toHaveCount(0);
  await expect(sheet(page)).toBeVisible();
  await expect(pin).toBeFocused();
});

test("the same homes are in a list, cheapest first, each a link to its listing", async ({ page }) => {
  await start(page);
  await showHomes(page);
  await expect(count(page)).toHaveText(/homes? in view/);
  const n = Number((await count(page).textContent())!.match(/\d+/)![0]);
  const rows = sheet(page).getByRole("list", { name: "Homes in view, cheapest first" }).getByRole("link");
  await expect(rows).toHaveCount(Math.min(n, 20));
  const prices = (await rows.locator("b").allTextContents()).filter((t) => t.startsWith("$")).map((t) => Number(t.replace(/[^\d]/g, "")));
  expect(prices).toEqual([...prices].sort((a, b) => a - b));
  await expect(rows.first()).toHaveAttribute("href", /^https:\/\/www\.redfin\.com\//);
  await expect(rows.first()).toHaveAttribute("target", "_blank");
  await expect(rows.first()).toHaveAttribute("rel", "noopener noreferrer");
});

test("moving the map asks again, but only once it has stopped; filters ask again with the filter", async ({ page }) => {
  const seen = await start(page);
  // close in, so only part of the area is in view
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Zoom in" }).click();
  await page.waitForTimeout(800);
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await page.waitForTimeout(1200); // the map settles on the area
  for (let i = 0; i < 2; i++) await page.getByRole("button", { name: "Zoom in" }).click();
  await page.waitForTimeout(800);
  await page.getByRole("button", { name: "Show homes" }).click();
  await expect(count(page)).toHaveText(/in view|No homes listed/);
  const before = seen.listings.length;
  expect(before).toBeGreaterThan(0);
  const box = (await page.getByTestId("map").boundingBox())!;
  const [x, y] = [box.x + box.width * 0.6, box.y + box.height * 0.5];
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x - 120, y - 60, { steps: 6 });
  await page.waitForTimeout(1500); // still holding the map: nothing is asked
  expect(seen.listings.length).toBe(before);
  await page.mouse.up();
  await expect.poll(() => seen.listings.length, { timeout: 10_000 }).toBeGreaterThan(before);
  await expect(count(page)).toHaveText(/in view|No homes listed/);
  expect(seen.session).toHaveLength(1); // one human check covers them all

  const mid = seen.listings.length;
  await sheet(page).getByRole("textbox", { name: "Maximum price" }).fill("400000");
  await expect.poll(() => seen.listings.length, { timeout: 10_000 }).toBeGreaterThan(mid);
  expect(seen.listings.at(-1)!.postDataJSON()).toMatchObject({ channel: "buy", filters: { maxPrice: 400000 } });
  expect(Object.keys(seen.listings.at(-1)!.postDataJSON()).sort()).toEqual(["channel", "filters", "polygon", "region"]);
  await sheet(page).getByRole("radio", { name: "Rent" }).check();
  await expect.poll(() => seen.listings.at(-1)!.postDataJSON().channel, { timeout: 10_000 }).toBe("rent");
});

test("with the area off the map nothing is asked, and one button brings it back", async ({ page }) => {
  test.setTimeout(150_000);
  const seen = await start(page);
  await showHomes(page);
  await expect(count(page)).toHaveText(/homes? in view/);
  const before = seen.listings.length;
  // well away from the area (the test region's map lets you go a few degrees)
  for (let i = 0; i < 3; i++) {
    await page.getByRole("button", { name: "Zoom in" }).click();
    await page.waitForTimeout(450); // let each zoom settle: a drag during the animation is dropped
  }
  // pan with the keyboard until the area has left the view: a mouse drag can start on a pin,
  // which presses the pin instead of moving the map
  await page.locator(".maplibregl-canvas").focus();
  for (let i = 0; i < 80; i++) {
    if ((await count(page).textContent())?.includes("isn’t on the map")) break;
    for (let k = 0; k < 15; k++) await page.keyboard.press("ArrowRight");
    await page.waitForTimeout(900); // past the 600 ms settle
  }
  await expect(count(page)).toHaveText("This area isn’t on the map", { timeout: 15_000 });
  await expect(pins(page)).toHaveCount(0);
  const prompt = page.locator(".map-prompt");
  await expect(prompt).toContainText("This area isn’t on the map");
  await page.waitForTimeout(1000);
  expect(seen.listings.length).toBe(before);
  await prompt.getByRole("button", { name: /Zoom to this area|Go to this area/ }).click();
  await expect(count(page)).toHaveText(/homes? in view/, { timeout: 15_000 });
  expect(await pins(page).count()).toBeGreaterThan(0);
});

test("the service saying the view is too wide becomes a prompt to zoom in, on the map", async ({ page }) => {
  await start(page);
  await page.route(`http://${LISTINGS}/v1/listings`, (route) => route.fulfill({ status: 400, contentType: "application/json", body: JSON.stringify({ error: "too_wide" }) }));
  await showHomes(page);
  await expect(count(page)).toHaveText("Zoom in to see homes");
  await expect(page.locator(".map-prompt")).toContainText("Zoom in to see homes");
  await expect(page.locator(".map-prompt").getByRole("button")).toBeVisible();
  await expect(pins(page)).toHaveCount(0);
});

test("the service being down is said plainly, and Try again works once it is back", async ({ page }) => {
  await start(page);
  await page.route(`http://${LISTINGS}/v1/listings`, (route) => route.fulfill({ status: 503, contentType: "application/json", body: JSON.stringify({ error: "unavailable", retryAfter: 600 }) }));
  await showHomes(page);
  await expect(count(page)).toHaveText("Homes aren’t available right now");
  await expect(sheet(page).getByRole("status")).toContainText("Try again in a little while.");
  // the apology, and where to send a source (HomesFallback): even a region that has homes says it
  const note = sheet(page).getByRole("note");
  await expect(note.getByRole("heading", { name: /can’t fetch homes right now/ })).toBeVisible();
  await expect(note).toContainText("Everything else on this site still works.");
  await expect(note.getByRole("link", { name: "Email feedback@homearea.info" })).toHaveAttribute("href", /^mailto:feedback@homearea\.info/);
  await expect(pins(page)).toHaveCount(0);
  await page.unroute(`http://${LISTINGS}/v1/listings`);
  await sheet(page).getByRole("button", { name: "Try again" }).click();
  await expect(count(page)).toHaveText(/homes? in view/);
  await expect(sheet(page).getByRole("note")).toHaveCount(0); // back: the apology goes
});

test("a spent allowance says when to come back", async ({ page }) => {
  await start(page);
  await page.route(`http://${LISTINGS}/v1/listings`, (route) => route.fulfill({ status: 429, contentType: "application/json", body: JSON.stringify({ error: "quota", retryAfter: 1500 }) }));
  await showHomes(page);
  await expect(count(page)).toHaveText("You’ve looked up a lot of homes");
  await expect(sheet(page).getByRole("status")).toContainText("Try again in 25 minutes.");
});

test("a session that has run out is renewed without a word", async ({ page }) => {
  const seen = await start(page);
  let refused = false;
  await page.route(`http://${LISTINGS}/v1/listings`, (route) => {
    if (refused) return route.continue();
    refused = true;
    return route.fulfill({ status: 401, contentType: "application/json", body: JSON.stringify({ error: "session" }) });
  });
  await showHomes(page);
  await expect(count(page)).toHaveText(/homes? in view/);
  expect(seen.session).toHaveLength(2);
  // each session was opened with its own token from the check
  expect(seen.session[0].postDataJSON().turnstileToken).not.toBe(seen.session[1].postDataJSON().turnstileToken);
});

test("a human check that fails is explained, with a way to try again", async ({ page }) => {
  const seen = await start(page, { turnstile: `window.turnstile = { render(el, o) { setTimeout(() => o["error-callback"]("110200"), 30); return "w"; }, reset() {}, remove() {} };` });
  await showHomes(page);
  await expect(count(page)).toHaveText("Couldn’t check that you’re a person");
  await expect(sheet(page).getByRole("button", { name: "Try again" })).toBeVisible();
  expect(seen.session).toHaveLength(0);
  expect(seen.listings).toHaveLength(0);
});

test("the close icon and Hide homes both take the pins away and stop asking; only Hide homes means being asked again", async ({ page }) => {
  const seen = await start(page);
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  const reminder = sheet(page).getByText("Homes load for each area you open. Hide homes to stop.");
  await expect(reminder).toHaveCount(0); // nothing has been agreed to yet
  await page.getByRole("button", { name: "Show homes" }).click();
  await expect(count(page)).toHaveText(/homes? in view/);
  // what that press covers stays on show, with the way out
  await expect(reminder).toBeVisible();
  const gone = async () => {
    await expect(sheet(page)).toHaveCount(0);
    await expect(pins(page)).toHaveCount(0);
    await expect(page.getByTestId("map").getByText("Listings via Redfin")).toHaveCount(0);
    const before = seen.listings.length;
    await page.getByRole("button", { name: "Zoom in" }).click();
    await page.waitForTimeout(1500);
    await page.getByRole("button", { name: "Zoom out" }).click(); // back to where the homes are
    await page.waitForTimeout(1500);
    expect(seen.listings.length).toBe(before);
  };

  // the close icon: gone, and nothing more asked
  await sheet(page).getByRole("button", { name: "Close" }).click();
  await gone();
  // asked for once already this visit: no second "Show homes", no second human check
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await expect(count(page)).toHaveText(/homes? in view/);
  await expect(reminder).toBeVisible();
  expect(seen.session).toHaveLength(1);

  // Hide homes: the same, and the go-ahead is withdrawn
  await sheet(page).getByRole("button", { name: "Hide homes" }).click();
  await gone();
  const before = seen.listings.length;
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await expect(sheet(page).getByRole("button", { name: "Show homes" })).toBeVisible();
  await expect(reminder).toHaveCount(0);
  await page.waitForTimeout(1200);
  expect(seen.listings.length).toBe(before);
  await expect(pins(page)).toHaveCount(0);
  await page.getByRole("button", { name: "Show homes" }).click();
  await expect(count(page)).toHaveText(/homes? in view/);
  expect(seen.listings.length).toBeGreaterThan(before);
  expect(seen.session).toHaveLength(1); // the person was checked once; that session is still good
  // and the share link says nothing about homes
  const link = JSON.parse(Buffer.from(new URL(page.url()).hash.replace(/^#s=/, ""), "base64url").toString());
  expect(Object.keys(link).sort()).toEqual(["c", "f", "g", "p", "t", "v"]);
});

test("the count is on show but not read out as the map moves: the live region is separate and polite", async ({ page }) => {
  await start(page);
  await showHomes(page);
  await expect(count(page)).toHaveText(/homes? in view/);
  const status = sheet(page).getByRole("status");
  await expect(status).toHaveAttribute("aria-live", "polite");
  await expect(status).toHaveText(/homes? in view/);
  expect(await status.evaluate((el) => !!el.querySelector(".homes-title") || !!el.closest(".homes-title"))).toBe(false);
});

test("Great Britain's Homes sheet is as it was: a modal with the property sites", async ({ page }) => {
  const elsewhere: string[] = [];
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (u.host === LISTINGS || u.hostname === TURNSTILE || /ListingsSheet/.test(u.pathname)) elsewhere.push(r.url());
  });
  await page.goto(`/gb${search(null)}`);
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await expect(sheet(page)).toBeVisible();
  expect(await sheet(page).evaluate((d: HTMLDialogElement) => d.matches(":modal"))).toBe(true);
  await expect(sheet(page).getByRole("link", { name: "Zoopla" })).toBeVisible();
  await expect(sheet(page).getByRole("link", { name: "Rightmove" })).toBeVisible();
  await expect(sheet(page).getByRole("link", { name: "OnTheMarket" })).toBeVisible();
  await expect(sheet(page).getByRole("checkbox", { name: "Semi-detached" })).toBeVisible();
  await sheet(page).getByText(/^More filters/).click();
  await sheet(page).getByText("Kinds of housing").click();
  await expect(sheet(page).getByRole("group", { name: "Retirement homes" }).getByRole("radio", { name: "Hide" })).toBeChecked();
  await sheet(page).getByRole("checkbox", { name: "Semi-detached" }).check();
  await expect(sheet(page).getByRole("link", { name: "Rightmove" })).toHaveAttribute("href", /propertyTypes=semi-detached/);
  await expect(sheet(page).getByText("Price, £")).toBeVisible();
  await expect(sheet(page).getByRole("button", { name: "Done" })).toBeVisible();
  await expect(sheet(page).getByRole("button", { name: "Show homes" })).toHaveCount(0);
  expect(elsewhere).toEqual([]);
});

test("a renter after a whole house: students hidden by default, said so, and the filters narrow at once", async ({ page }) => {
  const seen = await start(page);
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await sheet(page).getByRole("radio", { name: "Rent" }).check();
  await page.getByRole("button", { name: "Show homes" }).click();
  await expect(count(page)).toHaveText(/homes? in view/);
  expect(seen.listings.at(-1)!.postDataJSON().filters.more).toEqual({ student: "hide", incomeRestricted: "hide", senior: "hide", bait: "hide" });
  await expect(sheet(page).getByText(/student housing or possible bait homes? (is|are) hidden here/)).toBeVisible();
  const all = Number((await count(page).textContent())!.replace(/\D/g, ""));

  const asked = seen.listings.length;
  await sheet(page).getByRole("checkbox", { name: "House", exact: true }).check();
  await sheet(page).getByText(/^More filters/).click();
  await sheet(page).getByText("Size").click();
  await sheet(page).getByRole("checkbox", { name: "Whole house only" }).check();
  await expect.poll(() => seen.listings.length, { timeout: 10_000 }).toBeGreaterThan(asked);
  expect(seen.listings.at(-1)!.postDataJSON().filters.more).toMatchObject({ types: "house", wholeHouse: true, student: "hide" });
  await expect(count(page)).toHaveText(/homes? in view/);
  const houses = Number((await count(page).textContent())!.replace(/\D/g, ""));
  expect(houses).toBeGreaterThan(0);
  expect(houses).toBeLessThan(all);
  await expect(sheet(page).getByText(/^More filters · 1 on/)).toBeVisible();
});

test("possible bait listings are hidden by default; shown, each says so in the list", async ({ page }) => {
  const seen = await start(page);
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await sheet(page).getByRole("radio", { name: "Rent" }).check();
  await page.getByRole("button", { name: "Show homes" }).click();
  await expect(count(page)).toHaveText(/homes? in view/);
  const rows = sheet(page).getByRole("list", { name: "Homes in view, cheapest first" }).getByRole("link");
  await expect(rows.first()).not.toContainText("Possible bait");
  const asked = seen.listings.length;
  await sheet(page).getByRole("button", { name: "Show them" }).click();
  await expect.poll(() => seen.listings.length, { timeout: 10_000 }).toBeGreaterThan(asked);
  // shown again: neither is asked to be hidden ("either" isn't sent)
  expect(seen.listings.at(-1)!.postDataJSON().filters.more).toEqual({ incomeRestricted: "hide", senior: "hide" });
  // the stub's bait listings are its cheapest rentals
  await expect(rows.first()).toContainText("Possible bait");
});
