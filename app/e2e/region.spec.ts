import { expect, type Page, test } from "@playwright/test";

// The e2e data root has two regions (pipeline/scripts/make_e2e_region.py): "gb", and "us-sc",
// the same Peterborough data dressed as a US region (American English, ZIP codes, the
// hardship wording, no property portals, homes from a stub of the listings service).

const question = (page: Page) => page.getByRole("heading", { name: "Where are you looking?" });
const firstOfThree = (page: Page) => page.getByRole("button", { name: /Yes, one place/ });
const answer = (page: Page) => page.getByRole("heading", { level: 2, name: /areas? match|Nowhere matches yet/ });
const cards = (page: Page) => page.locator(".area-list > li");
const remember = (page: Page, id: string) => page.addInitScript((region) => localStorage.setItem("homearea.region", region), id);
const level = (page: Page, group: string, name: string) => page.getByRole("group", { name: group }).getByRole("radio", { name, exact: true });
const show = (page: Page) => page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ });

const b64 = (o: unknown) => Buffer.from(JSON.stringify(o)).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const fromLink = (url: string) => JSON.parse(Buffer.from(new URL(url).hash.replace(/^#s=/, ""), "base64url").toString());
/** A share link as the app made them before regions existed: no region in it. */
const OLD_GB_LINK = `#s=${b64({ v: 3, c: "all", t: [{ l: "PE1 1QL", a: [-0.2499, 52.57453], m: { walk: 10 } }], f: {}, p: { channel: "rent", propertyType: "any" } })}`;

test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => console.log("pageerror:", e.message));
});

test.describe("first visit", () => {
  test.use({ timezoneId: "Europe/London" });

  test("asks where you are looking; choosing South Carolina goes to step 1 at /us/sc and is remembered", async ({ page }) => {
    await page.goto("/");
    await expect(question(page)).toBeVisible();
    await expect(page.getByRole("img", { name: "Step 1 of 4" })).toBeVisible();
    await expect(firstOfThree(page)).toHaveCount(0); // one question at a time
    const rows = page.locator(".option");
    await expect(rows).toHaveText([/Peterborough \(test region\)\s*England, Scotland and Wales/, /United States\s*Maps of 1 state/]);
    await rows.nth(1).click();
    await expect(page.getByRole("heading", { name: "Where in the United States?" })).toBeVisible();
    await expect(rows).toHaveText([/South Carolina \(test region\)$/]);
    await rows.nth(0).click();
    await expect(firstOfThree(page)).toBeVisible();
    await expect(page.getByRole("img", { name: "Step 2 of 4" })).toBeVisible();
    await expect(page).toHaveURL(/\/us\/sc$/);
    expect(await page.evaluate(() => document.documentElement.lang)).toBe("en-US");
    // the bare address now goes straight there, with three steps
    await page.goto("/");
    await expect(firstOfThree(page)).toBeVisible();
    await expect(page.getByRole("img", { name: "Step 1 of 3" })).toBeVisible();
    await expect(page).toHaveURL(/\/us\/sc$/);
    await expect(question(page)).toHaveCount(0);
  });

  test("says what the site is and who it's for on the first screen, every time", async ({ page }) => {
    const pitch = page.getByRole("heading", { name: "Looking for a place to rent or buy? Find the right area first." });
    await page.goto("/");
    await expect(pitch).toBeVisible();
    await expect(page.getByRole("region", { name: "How it works" }).getByRole("listitem")).toHaveCount(3);
    await expect(page.getByRole("region", { name: "Coming soon" })).toContainText("Email alerts when a home that fits is listed");
    // the info button answers before a region is chosen, too
    await page.getByRole("button", { name: "How this works" }).click();
    await expect(page.getByRole("dialog")).toContainText("Home Area Helper is for anyone looking for a place to rent or buy");
    await page.getByRole("dialog").getByRole("button", { name: "Done" }).click();
    // a country chosen: the next question keeps How it works, and the pitch has made its point
    await page.locator(".option").nth(0).click();
    await expect(firstOfThree(page)).toBeVisible();
    await expect(pitch).toHaveCount(0);
    await expect(page.getByRole("region", { name: "How it works" })).toBeVisible();
    // a question later How it works is gone too
    await firstOfThree(page).click();
    await expect(page.getByRole("region", { name: "How it works" })).toHaveCount(0);
    // after an answer has been seen, the site's address still opens on the same first screen
    await page.goto(`/${OLD_GB_LINK}`);
    await expect(answer(page)).toBeVisible();
    await page.goto("/gb");
    await expect(firstOfThree(page)).toBeVisible();
    await expect(pitch).toBeVisible();
  });

  test("on a desktop the map pane shows where there are maps: countries, then a country's states", async ({ page }) => {
    await page.goto("/");
    await expect(question(page)).toBeVisible();
    const overview = page.locator(".overview");
    await expect(overview).toBeVisible();
    await expect(overview).toHaveAttribute("data-level", "world");
    // the world: Great Britain (a region) and the USA (a country of them), no states
    await expect(overview.locator(".overview-region")).toHaveCount(2);
    await expect(overview.locator('[data-region="us-sc"]')).toHaveCount(0);
    await expect(page.locator(".overview-caption")).toHaveText("Press a highlighted place to start there");
    // pointing at a row lights up its shape, and the other way round
    await page.locator(".option").nth(1).hover();
    await expect(overview.locator('[data-country="us"]')).toHaveAttribute("data-hover", "1");
    await overview.locator('[data-region="gb"]').hover();
    await expect(page.locator(".overview-caption")).toHaveText("Peterborough (test region)");
    await expect(page.locator(".option").nth(0)).toHaveAttribute("data-hover", "1");
    await overview.locator('[data-country="us"]').hover();
    await expect(page.locator(".overview-caption")).toHaveText("United States: maps of 1 state");
    await expect(page.locator(".option").nth(1)).toHaveAttribute("data-hover", "1");
    // pressing the USA opens its states, on the map and in the list; either way back goes back for both
    await overview.locator('[data-country="us"]').click();
    await expect(overview).toHaveAttribute("data-level", "us");
    await expect(page.getByRole("heading", { name: "Where in the United States?" })).toBeVisible();
    await expect(page.locator(".overview-caption")).toHaveText("Press a highlighted state to start there");
    await page.locator(".back-countries").click();
    await expect(overview).toHaveAttribute("data-level", "world");
    await expect(question(page)).toBeVisible();
    await page.getByRole("button", { name: /United States/ }).click();
    await expect(overview).toHaveAttribute("data-level", "us");
    await page.locator(".overview-back").click();
    await expect(overview).toHaveAttribute("data-level", "world");
    await overview.locator('[data-country="us"]').click();
    await overview.locator('[data-region="us-sc"]').click();
    await expect(firstOfThree(page)).toBeVisible();
    await expect(page).toHaveURL(/\/us\/sc$/);
    await expect(overview).toHaveCount(0);
  });

  test("the overview map zooms, by the buttons and the wheel, and a drag isn't a choice", async ({ page }) => {
    await page.goto("/");
    const overview = page.locator(".overview");
    await expect(overview.locator(".overview-region")).toHaveCount(2);
    const map = overview.locator(".overview-map");
    const start = await map.getAttribute("viewBox");
    const zoomOut = page.getByRole("button", { name: "Zoom out", includeHidden: true });
    await expect(zoomOut).toBeDisabled();
    await page.getByRole("button", { name: "Zoom in", includeHidden: true }).click();
    await expect(overview).toHaveAttribute("data-zoomed", "1");
    const width = (v: string | null) => Number(v?.split(" ")[2]);
    expect(width(await map.getAttribute("viewBox"))).toBeCloseTo(width(start) / 2, 0);
    // dragging pans, and lets go without choosing what was under it
    const b = (await map.boundingBox())!;
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
    await page.mouse.down();
    await page.mouse.move(b.x + b.width / 2 - 80, b.y + b.height / 2 - 40, { steps: 6 });
    await page.mouse.up();
    await expect(question(page)).toBeVisible();
    await zoomOut.click();
    await expect(overview).not.toHaveAttribute("data-zoomed", "1");
    expect(await map.getAttribute("viewBox")).toBe(start);
    // the wheel zooms the map, not the page
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
    await page.mouse.wheel(0, -400);
    await expect(overview).toHaveAttribute("data-zoomed", "1");
    // a new level starts from its own view
    await page.getByRole("button", { name: /United States/ }).click();
    await expect(overview).toHaveAttribute("data-level", "us");
    await expect(overview).not.toHaveAttribute("data-zoomed", "1");
  });

  test("a shaky press on the overview map still chooses, when there is nothing to pan", async ({ page }) => {
    await page.goto("/");
    const gb = page.locator('.overview [data-region="gb"]');
    const b = (await gb.boundingBox())!;
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
    await page.mouse.down();
    await page.mouse.move(b.x + b.width / 2 + 4, b.y + b.height / 2 + 7, { steps: 3 });
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2 + 2, { steps: 2 });
    await page.mouse.up();
    await expect(firstOfThree(page)).toBeVisible();
    await expect(page).toHaveURL(/\/gb$/);
  });

  test("clear and start again: everything kept here goes, and the site opens as on a first visit", async ({ page }) => {
    await page.goto("/");
    await page.locator(".option").nth(0).click();
    await firstOfThree(page).click();
    await page.goto("/gb");
    await expect(page.locator(".pitch")).toBeVisible(); // the first screen always says what the site is
    await page.getByRole("button", { name: "How this works" }).click();
    await page.getByRole("button", { name: "Clear and start again" }).click();
    await page.getByRole("button", { name: "Clear everything" }).click();
    await expect(page).toHaveURL(/\/$/);
    await expect(question(page)).toBeVisible();
    await expect(page.locator(".pitch")).toBeVisible();
    expect(await page.evaluate(() => Object.keys(localStorage).filter((k) => k.startsWith("homearea.")))).toEqual([]);
  });

  test("an address names its region: no question at /gb or /us/sc", async ({ page }) => {
    await page.goto("/gb");
    await expect(firstOfThree(page)).toBeVisible();
    await expect(page.getByRole("img", { name: "Step 1 of 3" })).toBeVisible();
    await expect(question(page)).toHaveCount(0);
    await firstOfThree(page).click();
    await expect(page.getByRole("combobox", { name: "Where do you need to get to?" })).toHaveAttribute("placeholder", "Address, place or postcode");
    await page.goto("/us/sc");
    await firstOfThree(page).click();
    await expect(page.getByRole("combobox", { name: "Where do you need to get to?" })).toHaveAttribute("placeholder", "Address, place or ZIP code");
  });
});

test.describe("first visit from the Americas", () => {
  test.use({ timezoneId: "America/New_York" });

  test("the US region is offered first", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator(".option")).toHaveText([/United States/, /Peterborough/]);
  });
});

test("South Carolina: a ZIP code, a bike ride, the neighborhood and hardship, in American English", async ({ page }) => {
  await page.goto("/us/sc");
  await expect(firstOfThree(page)).toContainText("Work, a school, a hospital");
  await firstOfThree(page).click();
  const place = page.getByRole("combobox", { name: "Where do you need to get to?" });
  // part of a ZIP code finds nothing and breaks nothing
  await place.fill("2940");
  await expect(page.getByRole("listbox").getByText(/^Nothing in South Carolina \(test region\) matches that\. Try a ZIP code/)).toBeVisible();
  await place.fill("29401");
  await page.getByRole("option", { name: /29401\s*ZIP code/ }).click();
  await page.getByRole("checkbox", { name: "Bike" }).check();
  await page.getByRole("combobox", { name: "Bike: longest journey" }).selectOption("10");
  await expect(page.getByText(/Times are for arriving by 9 am on a weekday\./)).toBeVisible();
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByRole("heading", { name: "What should the neighborhood be like?" })).toBeVisible();
  const hardship = page.getByRole("group", { name: "Economic hardship" });
  await expect(hardship.getByRole("radio")).toHaveCount(5);
  for (const name of ["Any", "Avoid the highest 30%", "Lower half", "Lowest 30%", "Lowest 10%"]) await expect(level(page, "Economic hardship", name)).toBeAttached();
  await expect(page.getByText(/only measured inside South Carolina/)).toHaveCount(0);
  await level(page, "Economic hardship", "Avoid the highest 30%").check();
  await expect(page.getByText("Economic hardship is only measured inside South Carolina. Places over the state line are left out when you use it.")).toBeVisible();
  await expect(page.locator(".panel")).not.toContainText(/neighbourhood|deprivation|best|worst/i);
  await show(page).click();
  await expect(answer(page)).toContainText(/areas? match/, { timeout: 30_000 });
  await expect(page.getByRole("button", { name: "10 min bike ride to 29401" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Hardship: avoid the highest 30%" })).toBeVisible();
  await expect(cards(page).first()).toContainText(/from \d+ min by bike/);
  // no property site to hand an area to, but homes can be shown on the map (homes.spec.ts)
  await expect(page.getByRole("button", { name: /^Homes/ }).first()).toBeVisible();
  // the link says which region it is for
  await expect(page).toHaveURL(/\/us\/sc#s=/);
  expect(fromLink(page.url())).toMatchObject({ v: 3, g: "us-sc" });
  // the map key speaks of hardship, not best and worst
  await page.getByRole("button", { name: "Why these areas?" }).click();
  await page.getByRole("combobox", { name: "Color the whole map by" }).selectOption("overall");
  await expect(page.getByText("Most hardship")).toBeVisible();
  await page.getByRole("button", { name: "Done" }).click();
  // How this works describes this region's data
  await page.getByRole("button", { name: "How this works" }).click();
  const sheet = page.getByRole("dialog");
  await expect(sheet).toContainText("Showing: South Carolina (test region)");
  await expect(sheet).toContainText("Economic hardship: Ten Census survey measures");
  await expect(sheet).toContainText("U.S. Census Bureau");
  await expect(sheet).not.toContainText(/deprivation|neighbourhood/i);
});

test("a Great Britain link from before regions still opens Great Britain, whatever was chosen last", async ({ page }) => {
  await remember(page, "us-sc");
  await page.goto(`/${OLD_GB_LINK}`);
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: "10 min walk to PE1 1QL" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Any neighbourhood" })).toBeVisible();
  await expect(page.getByRole("button", { name: /^Homes/ }).first()).toBeVisible();
  await expect(page).toHaveURL(/\/gb#s=/);
  expect(fromLink(page.url())).not.toHaveProperty("g"); // and a Great Britain link still carries no region
  expect(await page.evaluate(() => localStorage.getItem("homearea.region"))).toBe("us-sc"); // their own choice is kept
});

test("a South Carolina link opens South Carolina for someone who last used Great Britain", async ({ page, context }) => {
  await page.goto("/us/sc");
  await firstOfThree(page).click();
  await page.getByRole("combobox", { name: "Where do you need to get to?" }).fill("29403");
  await page.getByRole("option", { name: /29403/ }).click();
  await page.getByRole("checkbox", { name: "Walk" }).check();
  await page.getByRole("button", { name: "Next" }).click();
  await show(page).click();
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  const link = page.url();
  const p2 = await context.newPage();
  await remember(p2, "gb");
  await p2.goto(link.replace("/us/sc", "/gb")); // even with another region's address in front of it
  await expect(answer(p2)).toBeVisible({ timeout: 30_000 });
  await expect(p2.getByRole("button", { name: "20 min walk to 29403" })).toBeVisible();
  await expect(p2.getByRole("button", { name: "Any neighborhood" })).toBeVisible();
  await expect(p2).toHaveURL(/\/us\/sc#s=/);
});

test("changing region from How this works clears the search, and Undo brings both back", async ({ page }) => {
  await page.goto(`/gb${OLD_GB_LINK}`);
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: "How this works" }).click();
  await expect(page.getByRole("dialog")).toContainText("Showing: Peterborough (test region)");
  await page.getByRole("button", { name: "Change", exact: true }).click();
  await expect(question(page)).toBeVisible();
  await expect(page.getByText("You’re looking in Peterborough (test region) now. Choosing somewhere else clears your search.")).toBeVisible();
  // keeping the region keeps the search
  await expect(page.getByRole("button", { name: /^Peterborough/ })).toHaveAccessibleDescription("Now");
  await page.getByRole("button", { name: "Keep Peterborough (test region)" }).click();
  await expect(answer(page)).toBeVisible();
  await page.getByRole("button", { name: "How this works" }).click();
  await page.getByRole("button", { name: "Change", exact: true }).click();
  await page.getByRole("button", { name: /^United States/ }).click();
  await page.getByRole("button", { name: /^South Carolina/ }).click();
  await expect(firstOfThree(page)).toBeVisible();
  await expect(page.getByRole("img", { name: "Step 2 of 4" })).toBeVisible();
  await expect(page).toHaveURL(/\/us\/sc$/);
  await expect(page.getByText("Search cleared.")).toBeVisible();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: "10 min walk to PE1 1QL" })).toBeVisible();
  await expect(page).toHaveURL(/\/gb#s=/);
});

test("saved searches are kept per region", async ({ page }) => {
  await page.goto(`/gb${OLD_GB_LINK}`);
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  const tab = (name: string) => page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: new RegExp(`^${name}`) });
  await tab("Saved").click();
  await page.getByRole("textbox", { name: "Save the current search as" }).fill("Office walk");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByRole("button", { name: /^Office walk/ })).toBeVisible();
  await page.goto("/us/sc");
  await tab("Saved").click();
  await expect(page.getByText(/Nothing saved yet/)).toBeVisible();
  await expect(page.getByRole("button", { name: /^Office walk/ })).toHaveCount(0);
  await page.goto("/gb");
  await tab("Saved").click();
  await expect(page.getByRole("button", { name: /^Office walk/ })).toBeVisible();
});

test("a region that fails to load says so, with a way back to the question", async ({ page }) => {
  await page.route("**/us-sc/manifest.json", (route) => route.abort());
  await page.goto("/");
  await page.getByRole("button", { name: /United States/ }).click();
  await page.getByRole("button", { name: /South Carolina/ }).click();
  await expect(page.getByRole("alert")).toContainText("The map data didn’t load.");
  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
  await page.getByRole("button", { name: "Choose somewhere else" }).click();
  // back at the country it was in: another state is one press, the countries one more
  await expect(page.getByRole("heading", { name: "Where in the United States?" })).toBeVisible();
  await page.getByRole("button", { name: "All countries" }).click();
  await expect(question(page)).toBeVisible();
  await page.getByRole("button", { name: /Peterborough/ }).click();
  await expect(firstOfThree(page)).toBeVisible();
  await expect(page).toHaveURL(/\/gb$/);
});

test("nothing is fetched from anywhere but the app and its data host", async ({ page }) => {
  const elsewhere: string[] = [];
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (!["localhost", "127.0.0.1"].includes(u.hostname) && !["data:", "blob:"].includes(u.protocol)) elsewhere.push(r.url());
  });
  await page.goto("/");
  await page.getByRole("button", { name: /United States/ }).click();
  await page.getByRole("button", { name: /South Carolina/ }).click();
  await firstOfThree(page).click();
  await page.getByRole("combobox", { name: "Where do you need to get to?" }).fill("29401");
  await page.getByRole("option", { name: /29401/ }).click();
  await page.getByRole("checkbox", { name: "Walk" }).check();
  await page.getByRole("button", { name: "Next" }).click();
  await show(page).click();
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  expect(elsewhere).toEqual([]);
});

test("a place only another region has is offered there, and choosing it moves the search with the place filled in", async ({ page }) => {
  await page.goto("/gb");
  await firstOfThree(page).click();
  const place = page.getByRole("combobox", { name: "Where do you need to get to?" });
  // a ZIP code means nothing in Great Britain, but South Carolina has it
  await place.fill("29401");
  await expect(page.getByText("Not in Peterborough (test region). In South Carolina (test region), and choosing one moves your search there:")).toBeVisible();
  await page.getByRole("option", { name: /29401.*Switch to South Carolina \(test region\)/ }).click();
  await expect(page).toHaveURL(/\/us\/sc$/);
  await expect(page.getByRole("button", { name: /^Showing South Carolina \(test region\)/ })).toBeVisible();
  await expect(page.getByRole("combobox", { name: "Where do you need to get to?" })).toHaveValue("29401");
  await expect(page.getByRole("checkbox", { name: "Bike" })).toBeVisible(); // still on the same question
  // pasted coordinates are read without any lookup
  const again = page.getByRole("combobox", { name: "Where do you need to get to?" });
  await again.fill("52.5745, -0.2499");
  await expect(page.getByRole("option", { name: /52\.57450, -0\.24990\s*Coordinates/ })).toBeVisible();
});

test("why not here: a spot is checked against each part of the search, from a tap or a search, and the pin goes with the sheet", async ({ page }) => {
  await page.goto(`/gb${OLD_GB_LINK}`);
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  // look a spot up: 1.4 km north of the postcode, too far for a 10 minute walk
  await page.getByRole("button", { name: "Check a place" }).click();
  const sheet = page.getByRole("dialog");
  await expect(sheet).toHaveAccessibleName("Check a place");
  await sheet.getByRole("combobox", { name: "Look up an address or place" }).fill("52.5875, -0.2499");
  await sheet.getByRole("option", { name: /52\.58750, -0\.24990/ }).click();
  await expect(sheet).toHaveAccessibleName("Why not here?");
  await expect(sheet).toContainText("It misses one thing:");
  await expect(sheet.getByRole("listitem").first()).toContainText(/(More than 10 min|\d+ min) on foot to PE1 1QL/);
  await expect(page.locator(".check-pin")).toBeVisible();
  // the postcode itself is in the answer
  await sheet.getByRole("combobox", { name: "Look up an address or place" }).fill("52.57453, -0.2499");
  await sheet.getByRole("option", { name: /52\.57453, -0\.24990/ }).click();
  await expect(page.getByRole("dialog", { name: "Why here?" })).toContainText("This spot is in your areas");
  await page.getByRole("dialog").getByRole("button", { name: "Done" }).click();
  await expect(page.locator(".check-pin")).toHaveCount(0);
  // tapping the map away from the answer asks the same question
  const map = page.getByTestId("map");
  const box = (await map.boundingBox())!;
  await page.mouse.click(box.x + 12, box.y + box.height - 12);
  await expect(page.getByRole("dialog", { name: /Why (not )?here\?|Checking this spot/ })).toBeVisible();
});
