import { expect, type Page, test } from "@playwright/test";

const LEGACY_DEMO =
  "/#%7B%22saved_date%22%3A%222022-08-03T08%3A58%3A23.453Z%22%2C%22targets%22%3A%5B%7B%22target%22%3A%22Peterborough%20railway%20station%2C%20PE1%201QL%22%2C%22walking%22%3A%2220%22%2C%22cycling%22%3A%2220%22%2C%22bus%22%3A%2220%22%2C%22coach%22%3A0%2C%22train%22%3A0%2C%22driving%22%3A%2220%22%2C%22deprivation%22%3A%227%22%2C%22income%22%3A0%2C%22crime%22%3A0%2C%22health%22%3A0%2C%22education%22%3A0%2C%22services%22%3A0%2C%22environment%22%3A0%2C%22fallbackradius%22%3A%221.%22%2C%22maxradius%22%3A%220.%22%2C%22minarea%22%3A%220.00001%22%2C%22simplify%22%3A%220.0001%22%2C%22buffer%22%3A%220.0001%22%7D%5D%7D";

const place = (page: Page) => page.getByRole("combobox", { name: "Where do you need to get to?" });
/** The Areas heading once a search has an answer (matching or not). */
const answer = (page: Page) => page.getByRole("heading", { level: 2, name: /areas? match|Nowhere matches yet/ });
const cards = (page: Page) => page.locator(".area-list > li");
const tab = (page: Page, name: string) => page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: new RegExp(`^${name}`) });

/** Total size of the listed areas, from the cards' "… · 1.2 sq miles". */
async function listedSize(page: Page): Promise<number> {
  const texts = await cards(page).allTextContents();
  return texts.reduce((a, t) => a + Number(/([\d.]+) sq miles/.exec(t)?.[1] ?? 0), 0);
}

/** Step 1 "one place", then the place and one way of travelling. Leaves the flow on step 2. */
async function onePlace(page: Page, text: string, option: RegExp, mode: string, minutes: string) {
  await page.goto("/");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  await place(page).fill(text);
  await page.getByRole("option", { name: option }).first().click();
  await page.getByRole("checkbox", { name: mode }).check();
  await page.getByRole("combobox", { name: `${mode}: longest journey` }).selectOption(minutes);
}

async function showAreas(page: Page) {
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
}

const level = (page: Page, group: string, name: string) => page.getByRole("group", { name: group }).getByRole("radio", { name, exact: true });

// The data root has two regions, so a first visit starts with "Where are you looking?"
// (region.spec.ts). These tests are about searching: they start as someone who chose
// Great Britain last time.
test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => console.log("pageerror:", e.message));
  await page.addInitScript(() => {
    try {
      localStorage.setItem("homearea.region", "gb");
    } catch {
      // about:blank has no storage
    }
  });
});

test("three questions lead to named areas, and Homes carries preferences into portal links", async ({ page }) => {
  await onePlace(page, "PE1 1QL", /PE1 1QL/, "Walk", "15");
  await page.getByRole("button", { name: "Next" }).click();
  await level(page, "Overall deprivation", "Avoid the worst 30%").check();
  await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
  await expect(answer(page)).toContainText(/areas? match/, { timeout: 30_000 });
  // areas are named from places, not numbered or described by distance
  const first = cards(page).first();
  await expect(first.locator("b")).not.toHaveText(/^Area \d|miles? .* of /, { timeout: 15_000 });
  await expect(first).toContainText(/from \d+ min on foot/);
  await expect(first).toContainText(/walkability \d+/, { timeout: 15_000 });
  await first.getByRole("button", { name: /^Homes/ }).click();
  const zoopla = page.getByRole("link", { name: "Zoopla" });
  await expect(zoopla).toHaveAttribute("href", /zoopla\.co\.uk\/to-rent\/map\/property\/uk\/\?.*polyenc=/);
  await expect(page.getByRole("link", { name: "Rightmove" })).toHaveAttribute("href", /USERDEFINEDAREA/);
  await expect(page.getByRole("link", { name: "OnTheMarket" })).toHaveAttribute("href", /polygons0=/);
  await page.getByRole("radio", { name: "Buy" }).check();
  await page.getByRole("textbox", { name: "Maximum price" }).fill("300000");
  await expect(zoopla).toHaveAttribute("href", /for-sale.*price_max=300000/);
  expect(new URL(page.url()).hash).toMatch(/^#s=/); // the URL carries the search
});

test("there is no run button: editing a chip re-runs the search, and 'why' layers are opt-in", async ({ page }) => {
  await onePlace(page, "peterborough station", /Peterborough.*Station/, "Walk", "10");
  await showAreas(page);
  const before = await listedSize(page);
  await page.getByRole("button", { name: /10 min walk to/ }).click();
  await page.getByRole("combobox", { name: "Walk: longest journey" }).selectOption("20");
  await page.getByRole("button", { name: "Done" }).click();
  await expect.poll(() => listedSize(page), { timeout: 15_000 }).toBeGreaterThan(before);
  // "Why these areas?" turns its layers on, each named on the map; closing it puts them away
  await page.getByRole("button", { name: "Why these areas?" }).click();
  const reach = page.getByRole("checkbox", { name: "Walk · 20 min" });
  await expect(reach).toBeChecked();
  await expect(page.locator(".why-label", { hasText: "Walk · 20 min" })).toBeVisible();
  await reach.uncheck();
  await expect(page.locator(".why-label", { hasText: "Walk · 20 min" })).toHaveCount(0);
  await page.getByRole("button", { name: "Done" }).click();
  await page.getByRole("button", { name: "Why these areas?" }).click();
  await expect(reach).toBeChecked(); // a fresh look every time
  await page.getByRole("button", { name: "Done" }).click();
  await expect(page.locator(".why-label")).toHaveCount(0);
});

test("when nothing matches it says why and one tap loosens a choice", async ({ page }) => {
  await onePlace(page, "PE1 1QL", /PE1 1QL/, "Walk", "5");
  await page.getByRole("button", { name: "Next" }).click();
  await level(page, "Overall deprivation", "Best 10%").check();
  await page.getByText("More detail").click();
  await level(page, "Income", "Best 10%").check();
  await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
  await expect(answer(page)).toHaveText("Nowhere matches yet", { timeout: 30_000 });
  await expect(page.getByText(/Nothing near PE1 1QL fits “Deprivation: best 10%” or “Income: best 10%”\./)).toBeVisible();
  await expect(page.getByRole("button", { name: /^Homes/ })).toHaveCount(0);
  await page.getByRole("button", { name: /Loosen to “Income: best 30%”/ }).click();
  await expect(page.getByRole("button", { name: /Income: best 30%|Loosen to “Income: better half”/ }).first()).toBeVisible();
});

test("share link reproduces the search in a new tab", async ({ page, context }) => {
  await onePlace(page, "PE1 1QL", /PE1 1QL/, "Cycle", "10");
  await showAreas(page);
  const size = await listedSize(page);
  const p2 = await context.newPage();
  await p2.goto(page.url());
  await expect(answer(p2)).toBeVisible({ timeout: 30_000 });
  expect(await listedSize(p2)).toBeCloseTo(size, 1);
  await expect(p2.getByRole("button", { name: "10 min cycle to PE1 1QL" })).toBeVisible();
});

test("2019 share links still open, converted, bus included now there are timetables", async ({ page }) => {
  await page.goto(LEGACY_DEMO);
  await expect(page.getByText(/made with the 2019 version/)).toBeVisible({ timeout: 30_000 });
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  // the link asked for 20 min by bus too: the test region has Peterborough's buses, so it's kept
  await expect(page.getByRole("button", { name: /20 min walk or 20 min cycle or 20 min bus or 20 min drive to Peterborough railway station, PE1 1QL|20 min walk or 20 min cycle or 20 min drive or 20 min bus to Peterborough railway station, PE1 1QL/ })).toBeVisible();
  await expect(page.getByText(/Bus isn't available yet/)).toHaveCount(0);
  await page.getByRole("button", { name: /Deprivation: best 40%/ }).click();
  await expect(level(page, "Overall deprivation", "Best 40%")).toBeChecked();
});

test("clicking the map drops the pin for the place being asked about", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  await expect(page.getByRole("button", { name: "Next" })).toBeDisabled();
  const map = page.getByTestId("map");
  await expect(map).toBeVisible();
  await page.waitForTimeout(1000); // map load
  const box = (await map.boundingBox())!;
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(place(page)).toHaveValue("Dropped pin");
  await page.getByRole("checkbox", { name: "Walk" }).check();
  await showAreas(page);
});

test("saved searches persist across reloads, and start again can be undone", async ({ page }) => {
  await onePlace(page, "PE1 1QL", /PE1 1QL/, "Walk", "10");
  await showAreas(page);
  await tab(page, "Saved").click();
  await page.getByRole("textbox", { name: "Save the current search as" }).fill("Office walk");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await page.goto("/");
  await tab(page, "Saved").click();
  await page.getByRole("button", { name: /^Office walk/ }).click();
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  await tab(page, "Search").click();
  await page.getByRole("button", { name: "Start again" }).click();
  await expect(page.getByRole("button", { name: /Yes, one place/ })).toBeVisible();
  await page.getByRole("button", { name: "Undo" }).click();
  await tab(page, "Areas").click();
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
});

test("two places: near all of them vs any of them", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Yes, two or more/ }).click();
  await place(page).fill("PE1 1QL");
  await page.getByRole("option", { name: /PE1 1QL/ }).first().click();
  await page.getByRole("checkbox", { name: "Walk" }).first().check();
  await page.getByRole("combobox", { name: "Walk: longest journey" }).first().selectOption("10");
  await page.getByRole("combobox", { name: "And where else?" }).fill("peterborough station");
  await page.getByRole("option", { name: /Peterborough.*Station/ }).first().click();
  await page.getByRole("checkbox", { name: "Walk" }).nth(1).check();
  await page.getByRole("combobox", { name: "Walk: longest journey" }).nth(1).selectOption("10");
  await showAreas(page);
  await expect(cards(page).first()).toContainText(/min on foot to PE1 1QL, from \d+ min on foot to Peterborough/);
  const all = await listedSize(page);
  await tab(page, "Search").click();
  await page.getByRole("radio", { name: "Near any of them" }).check();
  await tab(page, "Areas").click();
  await expect.poll(() => listedSize(page), { timeout: 15_000 }).toBeGreaterThan(all);
});

test("no commute: the most walkable parts around a place", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /No, just a good area/ }).click();
  await page.getByRole("combobox", { name: "Which town or area do you want to look in?" }).fill("PE1 1QL");
  await page.getByRole("option", { name: /PE1 1QL/ }).first().click();
  await page.getByRole("combobox", { name: "How far around it?" }).selectOption("1");
  await page.getByRole("button", { name: "Next" }).click();
  await level(page, "Walkability", "Very walkable").check();
  await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
  await expect(answer(page)).toContainText(/areas? match/, { timeout: 30_000 });
  await expect(page.getByRole("button", { name: "Within 1 mile of PE1 1QL" })).toBeVisible();
  await cards(page).first().getByRole("button", { name: /^Homes/ }).click();
  await expect(page.getByRole("link", { name: "Zoopla" })).toHaveAttribute("href", /polyenc=/);
  await page.getByRole("button", { name: "Done" }).click();
  await page.getByRole("button", { name: "Why these areas?" }).click();
  await expect(page.getByRole("checkbox", { name: "Within 1 mile of PE1 1QL" })).toBeChecked();
  await expect(page.locator(".why-label", { hasText: "Within 1 mile of PE1 1QL" })).toBeVisible();
  await expect(page.getByRole("checkbox", { name: /Ruled out/ })).toBeEnabled();
  // the link carries the area and the choice, and reproduces the search
  const url = page.url();
  const size = await listedSize(page);
  await page.goto("about:blank");
  await page.goto(url);
  await expect(answer(page)).toBeVisible({ timeout: 30_000 });
  expect(await listedSize(page)).toBeCloseTo(size, 1);
  await expect(page.getByRole("button", { name: "Very walkable" })).toBeVisible();
});

test("no commute: deprivation alone across the area the map shows", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1000); // map load reports its view
  await page.getByRole("button", { name: /No, just a good area/ }).click();
  await page.getByRole("button", { name: "Use the area shown on the map" }).click();
  await page.getByRole("button", { name: "Next" }).click();
  await level(page, "Overall deprivation", "Better half").check();
  await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
  await expect(answer(page)).toContainText(/areas? match/, { timeout: 30_000 });
  await expect(page.getByRole("button", { name: "In the map area" })).toBeVisible();
});

test("a walkability choice narrows a commute search", async ({ page }) => {
  await onePlace(page, "peterborough station", /Peterborough.*Station/, "Cycle", "15");
  await showAreas(page);
  const before = await listedSize(page);
  await page.getByRole("button", { name: "Any neighbourhood" }).click();
  await level(page, "Walkability", "Very walkable").check();
  await page.getByRole("button", { name: "Done" }).click();
  await expect.poll(() => listedSize(page), { timeout: 15_000 }).toBeLessThan(before);
});

test("in a search without a commute, a map click places the area, not a commute pin", async ({ page }) => {
  await page.goto("/");
  const map = page.getByTestId("map");
  await page.waitForTimeout(1000); // map load
  await page.getByRole("button", { name: /No, just a good area/ }).click();
  const box = (await map.boundingBox())!;
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(page.getByRole("combobox", { name: "Which town or area do you want to look in?" })).toHaveValue("Dropped pin");
  await expect(page.getByRole("button", { name: "Next" })).toBeEnabled();
});

test("selecting an area in the list and on the map stay in step", async ({ page }) => {
  await onePlace(page, "PE1 1QL", /PE1 1QL/, "Cycle", "15");
  await showAreas(page);
  const first = cards(page).first().locator(".area-main");
  await first.click();
  await expect(first).toHaveAttribute("aria-pressed", "true");
  await first.click();
  await expect(first).toHaveAttribute("aria-pressed", "false");
});

test("an edit sheet leaves the map usable: add a place from a chip and click the map to pin it", async ({ page }) => {
  await onePlace(page, "PE1 1QL", /PE1 1QL/, "Walk", "10");
  await showAreas(page);
  await page.getByRole("button", { name: /Place$/ }).click();
  const sheet = page.getByRole("dialog");
  await expect(sheet.getByRole("combobox", { name: "And where else?" })).toBeVisible();
  const box = (await page.getByTestId("map").boundingBox())!;
  await page.mouse.click(box.x + box.width * 0.7, box.y + box.height * 0.7);
  await expect(sheet.getByRole("combobox", { name: "And where else?" })).toHaveValue("Dropped pin");
  // Escape closes it and focus goes back to the chip that opened it
  await page.keyboard.press("Escape");
  await expect(sheet).toHaveCount(0);
});

test("public transport: a bus search uses the region's timetable, and says which day it is", async ({ page }) => {
  // the test region carries Peterborough's buses for one Tuesday morning (make_e2e_region.py --transit-only)
  await onePlace(page, "PE1 1QL", /PE1 1QL/, "Bus", "20");
  await expect(page.locator("fieldset.modes .hint")).toContainText(/Public transport times follow the timetable for Tuesday \d+ \w+/);
  await expect(page.getByRole("checkbox", { name: "Train, Tube & tram" })).toHaveCount(0); // no trains inside the test region
  await showAreas(page);
  await expect(answer(page)).toContainText(/areas? match/);
  await expect(cards(page).first()).toContainText(/from \d+ min by bus/);
  // a longer bus journey reaches further
  const before = await listedSize(page);
  await page.getByRole("button", { name: /20 min bus to/ }).click();
  await page.getByRole("combobox", { name: "Bus: longest journey" }).selectOption("40");
  await page.getByRole("button", { name: "Done" }).click();
  await expect.poll(() => listedSize(page), { timeout: 15_000 }).toBeGreaterThan(before);
});

test("the Areas tab before a way to travel is chosen asks for one, rather than working it out for ever", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  await place(page).fill("PE1 1QL");
  await page.getByRole("option", { name: /PE1 1QL/ }).first().click();
  await page.getByRole("button", { name: /^Areas/ }).click();
  await expect(page.getByRole("heading", { name: "How would you get to PE1 1QL?" })).toBeVisible();
  await page.getByRole("button", { name: "Choose how you’d travel" }).click();
  await page.getByRole("dialog").getByRole("checkbox", { name: "Walk" }).check();
  await page.getByRole("dialog").getByRole("button", { name: "Done" }).click();
  await expect(page.getByRole("heading", { name: /\d+ areas? match|Nowhere matches/ })).toBeVisible({ timeout: 30_000 });
});

test("a shared link pasted into a tab already on the site opens, here and in another region", async ({ page }) => {
  const link = (o: object) => `#s=${Buffer.from(JSON.stringify({ v: 3, c: "all", f: {}, p: { channel: "rent", propertyType: "any" }, ...o })).toString("base64url")}`;
  const t = [{ l: "PE1 1QL", a: [-0.2499, 52.57453], m: { walk: 15 } }];
  await page.goto("/gb");
  await expect(page.getByRole("button", { name: "Yes, one place" })).toBeVisible();
  await page.waitForTimeout(500);
  await page.goto(`/gb${link({ t })}`); // only the part after # differs: the page isn't loaded again
  await expect(page.locator(".chips")).toContainText("15 min walk to PE1 1QL");
  await expect(page.getByRole("heading", { level: 2, name: /areas? match/ })).toBeVisible({ timeout: 30_000 });
  // another link over that answer: the new search, and the old one is a press away
  await page.goto(`/gb${link({ t: [{ ...t[0], m: { walk: 30 } }] })}`);
  await expect(page.locator(".chips")).toContainText("30 min walk to PE1 1QL");
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(page.locator(".chips")).toContainText("15 min walk to PE1 1QL");
  // one from another region starts there
  await page.goto(`/gb${link({ g: "us-sc", t })}`);
  await expect(page).toHaveURL(/\/us\/sc/, { timeout: 20_000 });
  await expect(page.locator(".chips")).toContainText("PE1 1QL", { timeout: 20_000 });
});
