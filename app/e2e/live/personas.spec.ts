/**
 * The people in PRODUCT.md, as scripts, against REAL data: the live site, or a local build of
 * the app pointed at the live data host (playwright.live.config.ts). Every input is something
 * a real person would type or paste, from a real place, and each journey checks a sanity bound
 * on the answer, not exact polygons. Nightly (.github/workflows/nightly.yml) and after deploys.
 *
 * Nothing here presses "Show homes": the listings service and Turnstile are not exercised.
 */
import { expect, type Page, test } from "@playwright/test";

const answer = (page: Page) => page.getByRole("heading", { level: 2, name: /areas? match|Nowhere matches yet/ });
const cards = (page: Page) => page.locator(".area-list > li");
const level = (page: Page, group: string, name: string) => page.getByRole("group", { name: group }).getByRole("radio", { name, exact: true });
const show = (page: Page) => page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ });
const place = (page: Page) => page.getByRole("combobox", { name: "Where do you need to get to?" });
const tab = (page: Page, name: string) => page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: new RegExp(`^${name}`) });
const remember = (page: Page, id: string) => page.addInitScript((region) => localStorage.setItem("homearea.region", region), id);

/** Type what the person types, wait for suggestions, and pick the one they'd pick. */
async function choose(page: Page, box: ReturnType<typeof place>, text: string, option: RegExp) {
  await box.fill(text);
  await page.getByRole("option", { name: option }).first().click({ timeout: 20_000 });
}

/** Minutes and destination from a "Why (not) here?" line: "18 min by bike to …". */
async function minutesTo(page: Page, dest: RegExp): Promise<number> {
  const line = page.getByRole("dialog").getByRole("listitem").filter({ hasText: dest }).first();
  const text = (await line.textContent()) ?? "";
  const m = /(\d+) min/.exec(text);
  if (!m) throw new Error(`no minutes in: ${text}`);
  return Number(m[1]);
}

/** Press Show and wait for the answer, logging how long it took (nightly runs keep the log). */
async function showAndWait(page: Page, who: string) {
  const t0 = Date.now();
  await show(page).click();
  await expect(answer(page)).toContainText(/areas? match/, { timeout: 120_000 });
  console.log(`[timing] ${who}: first answer in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
}

let offsite: string[];
test.beforeEach(async ({ page }) => {
  offsite = [];
  page.on("pageerror", (e) => console.log("pageerror:", e.message));
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (["data:", "blob:"].includes(u.protocol)) return;
    if (!/(^|\.)homearea\.info$|\.pages\.dev$|^localhost$|^127\.0\.0\.1$/.test(u.hostname)) offsite.push(r.url());
  });
});
test.afterEach(() => {
  // before "Show homes", nothing leaves the site
  expect(offsite).toEqual([]);
});

test.describe("Andrew: moving from Britain to Columbia, bikes to the Welsh Humanities Building", () => {
  test.use({ timezoneId: "America/New_York" });

  test("pastes the building's Google address, wants walkable lower-hardship areas within 20 minutes, and checks his own street", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
    // the Americas: the USA first (the clock can't say which state), the other countries after it
    // (not "Great Britain last": the list grows, as the Netherlands showed on 2026-12-05)
    await expect(page.locator(".option").first()).toContainText("United States");
    await expect(page.locator(".option", { hasText: "Great Britain" })).toHaveCount(1);
    await page.getByRole("button", { name: /United States/ }).click();
    await page.getByRole("button", { name: /South Carolina/ }).click();
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    await choose(page, place(page), "John R. Welsh Humanities Building, 1620 College St, Columbia, SC 29208", /Welsh Humanities/);
    await page.getByRole("checkbox", { name: "Bike" }).check();
    await page.getByRole("combobox", { name: "Bike: longest journey" }).selectOption("20");
    await page.getByRole("button", { name: "Next" }).click();
    await level(page, "Economic hardship", "Lower half").check();
    await showAndWait(page, "andrew");
    expect(await cards(page).count()).toBeGreaterThan(0);
    await expect(cards(page).first()).toContainText(/from \d+ min by bike/);
    // his house: 612 Joan St is about 5 km north of campus, roughly a quarter of an hour by bike
    await page.getByRole("button", { name: "Check a place" }).click();
    const sheet = page.getByRole("dialog");
    await choose(page, sheet.getByRole("combobox", { name: "Look up an address or place" }), "612 Joan St, Columbia, SC 29203", /612 Joan Street/);
    await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 30_000 });
    const mins = await minutesTo(page, /by bike/);
    expect(mins).toBeGreaterThanOrEqual(10);
    expect(mins).toBeLessThanOrEqual(30);
  });
});

// North Carolina (2026-12-04). These two need `us-nc` on the data host: they fail until it is published.
test.describe("A researcher moving to Durham for a job at Duke University Hospital", () => {
  test.use({ timezoneId: "America/New_York" });

  test("is asked where, picks North Carolina, pastes the hospital's address, bikes 20 minutes, and checks Ninth Street", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
    // the USA before the other countries; then its states, in a fixed order (by name)
    const options = page.locator(".option");
    await expect(options.first()).toContainText("United States");
    await expect(page.locator(".option", { hasText: "Great Britain" })).toHaveCount(1);
    await options.first().click();
    await expect(page.getByRole("heading", { name: "Where in the United States?" })).toBeVisible();
    // (by name: which state comes first depends on which are published, so none is assumed)
    await expect(options.filter({ hasText: "North Carolina" })).toHaveCount(1);
    const names = (await options.allTextContents()).map((t) => t.trim());
    expect(names).toEqual([...names].sort());
    // (every state is listed since 2026-12-08: North Dakota to Rhode Island come between the two)
    expect(names.indexOf("North Carolina")).toBeGreaterThan(-1);
    expect(names.indexOf("South Carolina")).toBeGreaterThan(names.indexOf("North Carolina"));
    await options.filter({ hasText: "North Carolina" }).click();
    await expect(page).toHaveURL(/\/us\/nc/);
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    // the hospital's address as its website gives it (27710 is the hospital's own ZIP, which has no area)
    await choose(page, place(page), "2301 Erwin Rd, Durham, NC 27710", /2301 Erwin Road/);
    await page.getByRole("checkbox", { name: "Bike" }).check();
    await page.getByRole("combobox", { name: "Bike: longest journey" }).selectOption("20");
    await page.getByRole("button", { name: "Next" }).click();
    await level(page, "Economic hardship", "Lower half").check();
    await showAndWait(page, "researcher");
    expect(await cards(page).count()).toBeGreaterThan(0);
    await expect(cards(page).first()).toContainText(/from \d+ min by bike/);
    // Ninth Street's shops are about a mile east of the hospital: a few minutes by bike
    await page.getByRole("button", { name: "Check a place" }).click();
    const sheet = page.getByRole("dialog");
    await choose(page, sheet.getByRole("combobox", { name: "Look up an address or place" }), "715 Ninth St, Durham, NC 27705", /715 Ninth Street/);
    await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 30_000 });
    const mins = await minutesTo(page, /by bike/);
    expect(mins).toBeGreaterThanOrEqual(2);
    expect(mins).toBeLessThanOrEqual(15);
  });
});

test("a family moving to the Charlotte suburbs: drives to an uptown ZIP, lowest-hardship areas, and checks Matthews", async ({ page }) => {
  await page.goto("/us/nc");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  await choose(page, place(page), "28202", /28202\s*ZIP code/);
  await page.getByRole("checkbox", { name: "Drive" }).check();
  await page.getByRole("combobox", { name: "Drive: longest journey" }).selectOption("30");
  await page.getByRole("button", { name: "Next" }).click();
  await level(page, "Economic hardship", "Lowest 30%").check();
  await showAndWait(page, "charlotte-family");
  // half an hour's drive from uptown reaches the suburbs on every side: at least one area of square miles
  await expect(cards(page).first()).toContainText(/sq miles/);
  // Matthews town hall, 10 miles south-east: inside half an hour, and never less than ten minutes
  await page.getByRole("button", { name: "Check a place" }).click();
  const sheet = page.getByRole("dialog");
  await choose(page, sheet.getByRole("combobox", { name: "Look up an address or place" }), "232 Matthews Station St, Matthews, NC 28105", /232 Matthews Station Street/);
  await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 30_000 });
  const mins = await minutesTo(page, /by car/);
  expect(mins).toBeGreaterThanOrEqual(10);
  expect(mins).toBeLessThanOrEqual(40);
});

test("a nurse starting at Prisma Health Richland: types the hospital's name, drives, 30 minutes", async ({ page }) => {
  await page.goto("/us/sc");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  await choose(page, place(page), "Prisma Health Richland", /Prisma Health Richland/);
  await page.getByRole("checkbox", { name: "Drive" }).check();
  await page.getByRole("combobox", { name: "Drive: longest journey" }).selectOption("30");
  await page.getByRole("button", { name: "Next" }).click();
  await showAndWait(page, "nurse");
  // 30 minutes' drive from central Columbia covers most of the metro area: one big area at least
  await expect(cards(page).first()).toContainText(/sq miles/);
  // then a ZIP code instead
  await tab(page, "Search").click();
  await page.getByRole("button", { name: /30 min drive to/ }).click();
  const sheet = page.getByRole("dialog");
  await choose(page, sheet.getByRole("combobox").first(), "29203", /29203\s*ZIP code/);
  await page.getByRole("button", { name: "Done" }).click();
  await tab(page, "Areas").click();
  await expect(answer(page)).toContainText(/areas? match/, { timeout: 60_000 });
});

test("a couple in Leeds: one cycles to the station, one drives to Capitol Park by postcode; near both, then either", async ({ page }) => {
  await remember(page, "gb");
  await page.goto("/gb");
  await page.getByRole("button", { name: /Yes, two or more/ }).click();
  await choose(page, place(page), "Leeds station", /Leeds\s*Station/);
  await page.getByRole("checkbox", { name: "Cycle" }).first().check();
  await page.getByRole("combobox", { name: "Cycle: longest journey" }).first().selectOption("20");
  await choose(page, page.getByRole("combobox", { name: "And where else?" }), "WF3 1EB", /WF3 1EB/);
  await page.getByRole("checkbox", { name: "Drive" }).nth(1).check();
  await page.getByRole("combobox", { name: "Drive: longest journey" }).selectOption("20"); // only place 2 drives
  await page.getByRole("button", { name: "Next" }).click();
  await showAndWait(page, "couple");
  await expect(cards(page).first()).toContainText(/min by bike to Leeds.*min by car to WF3 1EB|min by car to WF3 1EB.*min by bike to Leeds/);
  const both = await cards(page).count();
  await tab(page, "Search").click();
  await page.getByRole("radio", { name: "Near any of them" }).check();
  await tab(page, "Areas").click();
  await expect.poll(() => cards(page).count(), { timeout: 60_000 }).toBeGreaterThanOrEqual(both);
});

test("a family: drives to St Mary's in Menston, least deprived, good education, and opens Rightmove", async ({ page }) => {
  await remember(page, "gb");
  await page.goto("/gb");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  await choose(page, place(page), "St Mary's Menston", /St\. Mary's Menston/);
  await page.getByRole("checkbox", { name: "Drive" }).check();
  await page.getByRole("combobox", { name: "Drive: longest journey" }).selectOption("15");
  await page.getByRole("button", { name: "Next" }).click();
  await level(page, "Overall deprivation", "Better half").check();
  await page.getByText("More detail").click();
  await level(page, "Education", "Best 30%").check();
  await showAndWait(page, "family");
  await cards(page).first().getByRole("button", { name: /^Homes/ }).click();
  await expect(page.getByRole("link", { name: "Rightmove" })).toHaveAttribute("href", /rightmove\.co\.uk.*USERDEFINEDAREA/);
});

test("neighbourhood-first in Charleston: the most walkable parts, then why not King Street?", async ({ page }) => {
  await page.goto("/us/sc");
  await page.getByRole("button", { name: /No, just a good area/ }).click();
  await choose(page, page.getByRole("combobox", { name: "Which town or area do you want to look in?" }), "Charleston", /Charleston\s*City/);
  await page.getByRole("combobox", { name: "How far around it?" }).selectOption("3");
  await page.getByRole("button", { name: "Next" }).click();
  await level(page, "Walkability", "Very walkable").check();
  await showAndWait(page, "charleston");
  await page.getByRole("button", { name: "Check a place" }).click();
  const sheet = page.getByRole("dialog");
  await choose(page, sheet.getByRole("combobox", { name: "Look up an address or place" }), "King Street, Charleston", /King Street.*Charleston/);
  await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 30_000 });
  await expect(sheet).toContainText(/[Ww]alkability/);
});

test("a car-free student: walks, 15 minutes, to a campus building given as a Plus Code", async ({ page }) => {
  await page.goto("/us/sc");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  // the Welsh Humanities Building's Plus Code as Google shows it
  await choose(page, place(page), "XXXG+G6 Columbia, SC", /XXXG\+G6\s*Plus Code, near Columbia/);
  await page.getByRole("checkbox", { name: "Walk" }).check();
  await page.getByRole("combobox", { name: "Walk: longest journey" }).selectOption("15");
  await page.getByRole("button", { name: "Next" }).click();
  await showAndWait(page, "student");
  await expect(cards(page).first()).toContainText(/from \d+ min on foot/);
});

test("someone opening a partner's link on another device, in the other region, and changing one thing", async ({ browser }) => {
  // the partner makes the search in South Carolina
  const a = await (await browser.newContext()).newPage();
  await remember(a, "us-sc");
  await a.goto("/us/sc");
  await a.getByRole("button", { name: /Yes, one place/ }).click();
  await choose(a, place(a), "29201", /29201\s*ZIP code/);
  await a.getByRole("checkbox", { name: "Bike" }).check();
  await a.getByRole("combobox", { name: "Bike: longest journey" }).selectOption("15");
  await a.getByRole("button", { name: "Next" }).click();
  await showAndWait(a, "partner");
  const link = a.url();
  // the other person last used Great Britain
  const b = await (await browser.newContext()).newPage();
  await remember(b, "gb");
  await b.goto(link);
  await expect(answer(b)).toContainText(/areas? match/, { timeout: 60_000 });
  await expect(b.getByRole("button", { name: /^Showing South Carolina/ })).toBeVisible();
  await expect(b.getByRole("button", { name: "15 min bike ride to 29201" })).toBeVisible();
  const before = await cards(b).count();
  await tab(b, "Search").click();
  await b.getByRole("button", { name: "15 min bike ride to 29201" }).click();
  await b.getByRole("combobox", { name: "Bike: longest journey" }).selectOption("30");
  await b.getByRole("button", { name: "Done" }).click();
  await tab(b, "Areas").click();
  await expect.poll(() => cards(b).count(), { timeout: 60_000 }).toBeGreaterThanOrEqual(before);
});

test.describe("not a native English speaker", () => {
  test("Charleston SC 29401 USA and the American 'neighborhood' spelling both work", async ({ page }) => {
    await page.goto("/us/sc");
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    await choose(page, place(page), "Charleston SC 29401 USA", /Charleston/);
    await expect(place(page)).toHaveValue(/Charleston/);
  });

  // Known gap (2026-12-02): no typo tolerance. When this starts passing, drop `fail`.
  test("a misspelt street: 'Collage St, Columbia' offers College Street", async ({ page }) => {
    test.fail();
    await page.goto("/us/sc");
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    await place(page).fill("Collage St, Columbia");
    await expect(page.getByRole("option", { name: /College Street.*Columbia/ }).first()).toBeVisible({ timeout: 15_000 });
  });
});

test.describe("on a phone in the street", () => {
  test.use({ geolocation: { latitude: 53.7997, longitude: -1.5492 }, permissions: ["geolocation"], viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true });

  test("uses where they are now, walks 15 minutes, and gets areas", async ({ page }) => {
    await remember(page, "gb");
    await page.goto("/gb");
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    await place(page).click();
    await page.getByRole("option", { name: /Use where I am now/ }).click();
    await expect(place(page)).not.toHaveValue("");
    await page.getByRole("checkbox", { name: "Walk" }).check();
    await page.getByRole("button", { name: "Next" }).click();
    await showAndWait(page, "phone");
  });
});

// Texas (2026-12-04). Needs `us-tx` on the data host: fails until it is published.
test.describe("A nurse moving to Houston for a job at Houston Methodist Hospital", () => {
  test.use({ timezoneId: "America/Chicago" });

  test("is asked where, picks Texas, pastes the hospital's address, drives 20 minutes, and checks Rice Village", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
    await page.locator(".option", { hasText: "United States" }).click();
    await page.locator(".option", { hasText: "Texas" }).click();
    await expect(page).toHaveURL(/\/us\/tx/);
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    await choose(page, place(page), "6565 Fannin St, Houston, TX 77030", /6565 Fannin Street/);
    await page.getByRole("checkbox", { name: "Drive" }).check();
    await page.getByRole("combobox", { name: "Drive: longest journey" }).selectOption("20");
    await page.getByRole("button", { name: "Next" }).click();
    await level(page, "Economic hardship", "Lower half").check();
    await showAndWait(page, "houston-nurse");
    expect(await cards(page).count()).toBeGreaterThan(0);
    await expect(cards(page).first()).toContainText(/from \d+ min by car/);
    // Rice Village's shops are about a mile and a half west of the Medical Center
    await page.getByRole("button", { name: "Check a place" }).click();
    const sheet = page.getByRole("dialog");
    await choose(page, sheet.getByRole("combobox", { name: "Look up an address or place" }), "2400 University Blvd, Houston, TX 77005", /2400 University Boulevard/);
    await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 30_000 });
    const mins = await minutesTo(page, /by car/);
    expect(mins).toBeGreaterThanOrEqual(2);
    expect(mins).toBeLessThanOrEqual(15);
  });
});

// New York (2026-12-05). Needs `us-ny` on the data host: fails until it is published.
test.describe("A nurse starting at Mount Sinai Hospital in East Harlem, who bikes", () => {
  test.use({ timezoneId: "America/New_York" });

  test("is asked where, picks New York, pastes the hospital's address, bikes 30 minutes, and checks a flat in Long Island City", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
    await page.locator(".option", { hasText: "United States" }).click();
    await page.locator(".option", { hasText: "New York" }).click();
    await expect(page).toHaveURL(/\/us\/ny/);
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    // "…, New York, NY" is the city: before 2026-12-05 the state's name was dropped as a tail
    await choose(page, place(page), "1468 Madison Ave, New York, NY 10029", /1468 Madison Avenue/);
    await page.getByRole("checkbox", { name: "Bike" }).check();
    await page.getByRole("combobox", { name: "Bike: longest journey" }).selectOption("30");
    await page.getByRole("button", { name: "Next" }).click();
    await level(page, "Economic hardship", "Lower half").check();
    await showAndWait(page, "nyc-nurse");
    expect(await cards(page).count()).toBeGreaterThan(0);
    await expect(cards(page).first()).toContainText(/from \d+ min by bike/);
    // over the Queensboro Bridge; the address is Queens's hyphenated kind
    await page.getByRole("button", { name: "Check a place" }).click();
    const sheet = page.getByRole("dialog");
    await choose(page, sheet.getByRole("combobox", { name: "Look up an address or place" }), "31-00 47th Ave, Long Island City, NY 11101", /31-00 47th Avenue/);
    await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 30_000 });
    const mins = await minutesTo(page, /by bike/);
    expect(mins).toBeGreaterThanOrEqual(10);
    expect(mins).toBeLessThanOrEqual(35);
  });
});

// California (2026-12-05). Needs `us-ca` on the data host: fails until it is published.
test.describe("A teacher moving to Los Angeles for a job downtown, who drives", () => {
  test.use({ timezoneId: "America/Los_Angeles" });

  test("is asked where, picks California, pastes the school's address, drives 30 minutes, and checks Pasadena", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
    await page.locator(".option", { hasText: "United States" }).click();
    await page.locator(".option", { hasText: "California" }).click();
    await expect(page).toHaveURL(/\/us\/ca/);
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    // Los Angeles City Hall stands in for the school: a street address as its website gives it
    await choose(page, place(page), "200 N Spring St, Los Angeles, CA 90012", /200 North Spring Street/);
    await page.getByRole("checkbox", { name: "Drive" }).check();
    await page.getByRole("combobox", { name: "Drive: longest journey" }).selectOption("30");
    await page.getByRole("button", { name: "Next" }).click();
    await level(page, "Economic hardship", "Lower half").check();
    await showAndWait(page, "la-teacher");
    expect(await cards(page).count()).toBeGreaterThan(0);
    await expect(cards(page).first()).toContainText(/from \d+ min by car/);
    // Pasadena City Hall is about 10 miles north-east, on the freeway
    await page.getByRole("button", { name: "Check a place" }).click();
    const sheet = page.getByRole("dialog");
    await choose(page, sheet.getByRole("combobox", { name: "Look up an address or place" }), "100 N Garfield Ave, Pasadena, CA 91101", /100 North Garfield Avenue/);
    await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 30_000 });
    const mins = await minutesTo(page, /by car/);
    expect(mins).toBeGreaterThanOrEqual(8);
    expect(mins).toBeLessThanOrEqual(35);
  });
});

// The Netherlands (2026-12-05). Needs `nl` on the data host: fails until it is published.
test.describe("A researcher moving to Utrecht for a job at the university hospital, who cycles", () => {
  test.use({ timezoneId: "Europe/Amsterdam" });

  test("is asked where, picks the Netherlands, pastes the hospital's Dutch address, bikes 20 minutes, and checks the old town", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
    // a country that is one region is chosen directly, like Great Britain
    await page.locator(".option", { hasText: "Netherlands" }).click();
    await expect(page).toHaveURL(/\/nl/);
    await page.getByRole("button", { name: /Yes, one place/ }).click();
    // the address as the hospital gives it: the number after the street, the postcode before the town
    await choose(page, place(page), "Heidelberglaan 100, 3584 CX Utrecht", /Heidelberglaan 100/);
    await page.getByRole("checkbox", { name: "Cycle" }).check();
    await page.getByRole("combobox", { name: "Cycle: longest journey" }).selectOption("20");
    await page.getByRole("button", { name: "Next" }).click();
    await level(page, "Liveability", "Better half").check();
    await showAndWait(page, "utrecht-researcher");
    expect(await cards(page).count()).toBeGreaterThan(0);
    await expect(cards(page).first()).toContainText(/from \d+ min by bike/);
    // the canal in the old town is about 4 km west of the hospital
    await page.getByRole("button", { name: "Check a place" }).click();
    const sheet = page.getByRole("dialog");
    await choose(page, sheet.getByRole("combobox", { name: "Look up an address or place" }), "Oudegracht 100, Utrecht", /Oudegracht 100/);
    await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 30_000 });
    const mins = await minutesTo(page, /by bike/);
    expect(mins).toBeGreaterThanOrEqual(8);
    expect(mins).toBeLessThanOrEqual(30);
  });
});

// Countries added since 2026-12-08 (pipeline/hah/regions/country.py): one journey each, the same
// shape. Someone opens the country's own address, names a real place there as people write it,
// cycles 20 minutes, and gets areas. Each needs its region on the data host: it fails until then.
const NEWCOMERS: { id: string; name: string; path: string; timezone: string; who: string; types: string; picks: RegExp }[] = [
  { id: "ca", name: "Canada", path: "/ca", timezone: "America/Toronto", who: "A researcher moving to Waterloo for a job at the university", types: "University of Waterloo", picks: /University of Waterloo/ },
  { id: "au", name: "Australia", path: "/au", timezone: "Australia/Sydney", who: "A lecturer moving to Sydney for a job at the university", types: "University of Sydney", picks: /University of Sydney/ },
  { id: "ch", name: "Switzerland", path: "/ch", timezone: "Europe/Zurich", who: "A researcher moving to Zürich for a job at ETH", types: "ETH Zürich", picks: /ETH/ },
  { id: "ee", name: "Estonia", path: "/ee", timezone: "Europe/Tallinn", who: "A student moving to Tartu for the university", types: "Tartu", picks: /Tartu/ },
  { id: "de", name: "Germany", path: "/de", timezone: "Europe/Berlin", who: "A doctor moving to Heidelberg for a job at the university hospital", types: "Universitätsklinikum Heidelberg", picks: /Universitätsklinikum Heidelberg/ },
  { id: "mx", name: "Mexico", path: "/mx", timezone: "America/Mexico_City", who: "A lecturer moving to Mexico City for a job at UNAM", types: "Ciudad Universitaria", picks: /Ciudad Universitaria/ },
  { id: "at", name: "Austria", path: "/at", timezone: "Europe/Vienna", who: "A researcher moving to Vienna for a job at the university", types: "Universität Wien", picks: /Universität Wien/ },
  { id: "hk", name: "Hong Kong", path: "/hk", timezone: "Asia/Hong_Kong", who: "A lecturer moving to Hong Kong for a job at the university", types: "The University of Hong Kong", picks: /^The University of Hong Kong/ },
  { id: "dk", name: "Denmark", path: "/dk", timezone: "Europe/Copenhagen", who: "A nurse moving to Aarhus for a job at the university hospital", types: "Aarhus Universitetshospital", picks: /^Aarhus Universitetshospital/ },
  { id: "fr", name: "France", path: "/fr", timezone: "Europe/Paris", who: "An engineer moving to Lyon for a job by Part-Dieu station", types: "Gare de Lyon Part-Dieu", picks: /Part-Dieu/ },
  { id: "es", name: "Spain", path: "/es", timezone: "Europe/Madrid", who: "A doctor moving to Madrid for a job at La Paz hospital", types: "Ciudad Sanitaria La Paz", picks: /^Ciudad Sanitaria La Paz/ },
  { id: "pt", name: "Portugal", path: "/pt", timezone: "Europe/Lisbon", who: "A doctor moving to Lisbon for a job at Santa Maria hospital", types: "Hospital Santa Maria", picks: /^Hospital Santa Maria/ },
  { id: "fi", name: "Finland", path: "/fi", timezone: "Europe/Helsinki", who: "A designer moving to Helsinki for a job near the Ateneum", types: "Ateneum", picks: /Ateneum/ },
  { id: "cz", name: "Czechia", path: "/cz", timezone: "Europe/Prague", who: "A developer moving to Brno for a job by the main station", types: "Brno hlavní nádraží", picks: /Brno hlavní nádraží/ },
  { id: "be", name: "Belgium", path: "/be", timezone: "Europe/Brussels", who: "A researcher moving to Leuven for a job at the university hospital", types: "UZ Leuven", picks: /UZ Leuven/ },
  { id: "no", name: "Norway", path: "/no", timezone: "Europe/Oslo", who: "An engineer moving to Oslo for a job at the university", types: "Universitetet i Oslo", picks: /Universitetet i Oslo/ },
  { id: "ie", name: "Ireland", path: "/ie", timezone: "Europe/Dublin", who: "A lecturer moving to Dublin for a job at Trinity College", types: "Trinity College Dublin", picks: /Trinity College Dublin/ },
  { id: "isl", name: "Iceland", path: "/is", timezone: "Atlantic/Reykjavik", who: "A guide moving to Reykjavík for a job by the church on the hill", types: "Hallgrímskirkja", picks: /Hallgrímskirkja/ },
  { id: "lu", name: "Luxembourg", path: "/lu", timezone: "Europe/Luxembourg", who: "An analyst moving to Luxembourg for a job on the Kirchberg plateau", types: "Kirchberg", picks: /Kirchberg/ },
  { id: "nir", name: "Northern Ireland", path: "/nir", timezone: "Europe/London", who: "A researcher moving to Belfast for a job at Queen's University", types: "Queen's University Belfast", picks: /Queen.s University Belfast/ },
  { id: "se", name: "Sweden", path: "/se", timezone: "Europe/Stockholm", who: "An engineer moving to Stockholm for a job at the technical university", types: "Kungliga Tekniska högskolan", picks: /Kungliga Tekniska högskolan/ },
  { id: "nz", name: "New Zealand", path: "/nz", timezone: "Pacific/Auckland", who: "A nurse moving to Auckland for a job at the city hospital", types: "Auckland City Hospital", picks: /Auckland City Hospital/ },
];
for (const c of NEWCOMERS) {
  test.describe(`${c.who}, who cycles`, () => {
    test.use({ timezoneId: c.timezone });

    test(`opens ${c.path}, types "${c.types}", cycles 20 minutes, and sees areas`, async ({ page }) => {
      await page.goto(c.path);
      await page.getByRole("button", { name: /Yes, one place/ }).click();
      await choose(page, place(page), c.types, c.picks);
      await page.getByRole("checkbox", { name: "Cycle" }).check();
      await page.getByRole("combobox", { name: "Cycle: longest journey" }).selectOption("20");
      await page.getByRole("button", { name: "Next" }).click();
      await showAndWait(page, `${c.id}-newcomer`);
      expect(await cards(page).count()).toBeGreaterThan(0);
      await expect(cards(page).first()).toContainText(/from \d+ min by bike/);
    });
  });
}

// More US states (2026-12-08). Each needs its region on the data host: fails until it is published.
// The same journey in each: found by typing in the list of states, a city hall's address as its
// website gives it, a drive, the lower half for hardship, and a second city hall checked.
const STATE_JOURNEYS = [
  { who: "A teacher moving to Miami", state: "Florida", typed: "flo", path: /\/us\/fl/, tz: "America/New_York", to: "3500 Pan American Dr, Miami, FL 33133", as: /3500 Pan American Drive/, check: "405 Biltmore Way, Coral Gables, FL 33134", checked: /405 Biltmore Way/, mins: [5, 30] },
  { who: "A nurse moving to Philadelphia", state: "Pennsylvania", typed: "penn", path: /\/us\/pa/, tz: "America/New_York", to: "1400 John F Kennedy Blvd, Philadelphia, PA 19107", as: /1400 John F\.? Kennedy Boulevard/, check: null, checked: null, mins: null },
  { who: "An engineer moving to Chicago", state: "Illinois", typed: "il", path: /\/us\/il/, tz: "America/Chicago", to: "121 N LaSalle St, Chicago, IL 60602", as: /121 North LaSalle Street/, check: "2100 Ridge Ave, Evanston, IL 60201", checked: /2100 Ridge Avenue/, mins: [15, 50] },
] as const;

for (const j of STATE_JOURNEYS) {
  test.describe(`${j.who}, who drives`, () => {
    test.use({ timezoneId: j.tz });

    test(`is asked where, finds ${j.state} in the list of states, pastes the city hall's address, drives 30 minutes`, async ({ page }) => {
      await page.goto("/");
      await expect(page.getByRole("heading", { name: "Where are you looking?" })).toBeVisible();
      await page.locator(".option", { hasText: "United States" }).click();
      // with every state listed, the box above the rows narrows them
      await page.getByRole("textbox", { name: "Find a state" }).fill(j.typed);
      await page.locator(".option", { hasText: j.state }).click();
      await expect(page).toHaveURL(j.path);
      await page.getByRole("button", { name: /Yes, one place/ }).click();
      await choose(page, place(page), j.to, j.as);
      await page.getByRole("checkbox", { name: "Drive" }).check();
      await page.getByRole("combobox", { name: "Drive: longest journey" }).selectOption("30");
      await page.getByRole("button", { name: "Next" }).click();
      await level(page, "Economic hardship", "Lower half").check();
      await showAndWait(page, `state-${j.state.toLowerCase()}`);
      expect(await cards(page).count()).toBeGreaterThan(0);
      await expect(cards(page).first()).toContainText(/from \d+ min by car/);
      if (!j.check) return;
      await page.getByRole("button", { name: "Check a place" }).click();
      const sheet = page.getByRole("dialog");
      await choose(page, sheet.getByRole("combobox", { name: "Look up an address or place" }), j.check, j.checked);
      await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 30_000 });
      const mins = await minutesTo(page, /by car/);
      expect(mins).toBeGreaterThanOrEqual(j.mins[0]);
      expect(mins).toBeLessThanOrEqual(j.mins[1]);
    });
  });
}
