import { expect, test, type Page } from "@playwright/test";

// The test region's towns are parts of Peterborough (pipeline/scripts/make_e2e_region.py, CITIES):
// Peterborough 180,000, Westwood 30,000, Woodston 16,000, Fletton 9,000 (no price).
const rows = (p: Page) => p.locator(".town b").allTextContents();

test("compare towns: filter, add a journey, and go on to the areas of one", async ({ page }) => {
  await page.goto("/gb");
  // a door of its own beside the first question, for people who don't know which town yet
  await page.getByRole("button", { name: /^Not sure which town yet\? Compare towns/ }).click();
  await expect(page).toHaveURL(/\/gb\/cities$/);
  await expect(page.getByRole("heading", { name: "4 towns fit" })).toBeVisible();
  expect(await rows(page)).toEqual(["Peterborough", "Westwood", "Woodston", "Fletton"]);

  // what people most often start from is in view without opening anything
  for (const name of ["Size", "Independent cafés", "Typical house price", "Gigabit broadband", "Very walkable streets"]) await expect(page.getByLabel(name, { exact: true })).toBeVisible();

  await page.getByLabel("Independent cafés", { exact: true }).selectOption("3");
  await expect(page.getByRole("heading", { name: "2 towns fit" })).toBeVisible();
  await expect(page.locator(".town").first()).toContainText(/180,000 people\s*12 independent cafés/);

  await page.getByLabel("Typical house price", { exact: true }).selectOption("250000");
  expect(await rows(page)).toEqual(["Peterborough"]);

  // a journey on the test region's streets
  await page.getByLabel("Near enough to somewhere you need to get to?").fill("PE1 1QL");
  await page.getByRole("option").first().click();
  await page.getByLabel("Travelling", { exact: true }).selectOption("drive");
  await expect(page.locator(".town").first()).toContainText(/min by car to/);

  await page.getByRole("button", { name: "Find areas in Peterborough" }).click();
  await expect(page).toHaveURL(/\/gb(#|$)/);
  await expect(page.getByRole("heading", { name: /What should the neighbourhood be like/ })).toBeVisible();
  await page.getByRole("button", { name: /^Show \d+ areas?$/ }).click();
  await expect(page.locator(".chips")).toContainText("drive to PE1 1QL");
  await expect(page.locator(".chips")).toContainText("In Peterborough");

  // the browser's Back returns to the towns as they were left
  await page.goBack();
  await expect(page).toHaveURL(/\/gb\/cities$/);
  expect(await rows(page)).toEqual(["Peterborough"]);

  // Forward is the answer again, and its area is called by the town's name until the map replaces it
  await page.goForward();
  await expect(page.locator(".chips")).toContainText("In Peterborough");
  await page.locator(".chips").getByRole("button", { name: /In Peterborough/ }).click();
  await expect(page.getByText("Looking in Peterborough")).toBeVisible();
  await page.getByRole("button", { name: "Use the map as it is now" }).click();
  await expect(page.getByText("Looking in the area the map showed")).toBeVisible();
});

test("the towns have an address, and Back from it is the region's first question", async ({ page }) => {
  await page.goto("/gb/cities");
  await expect(page.getByRole("heading", { name: /Compare towns in/ })).toBeVisible();
  await page.getByRole("button", { name: "Back" }).click();
  await expect(page).toHaveURL(/\/gb(#|$)/);
  await expect(page.getByRole("heading", { name: "Is there somewhere you need to get to regularly?" })).toBeVisible();
});

test("a version without the manifest's word for it is found; one with no towns offers nothing", async ({ page }) => {
  await page.goto("/us/sc"); // its manifest doesn't name towns.json, which is there
  await expect(page.getByRole("button", { name: "Compare towns" })).toBeVisible();
  await page.route("**/us-sc/towns.json", (r) => r.fulfill({ status: 404 }));
  await page.goto("/us/sc");
  await expect(page.getByRole("button", { name: "Yes, one place" })).toBeVisible();
  await expect(page.getByRole("button", { name: /Compare towns/ })).toHaveCount(0);
  await page.goto("/us/sc/cities");
  await expect(page.getByText(/Comparing towns isn’t ready for South Carolina/)).toBeVisible();
});

test("nothing fits: the one choice in the way is named, and dropping it brings towns back", async ({ page }) => {
  await page.goto("/gb/cities");
  await page.getByLabel("Independent cafés", { exact: true }).selectOption("10");
  await page.getByLabel("Typical house price", { exact: true }).selectOption("200000");
  await expect(page.getByRole("heading", { name: "No town fits all of that" })).toBeVisible();
  await page.getByRole("button", { name: /^Drop “Typical house price: up to £200,000” to see 1 town$/ }).click();
  expect(await rows(page)).toEqual(["Peterborough"]);
});

test("a town is found by looking it up, in or out of the list", async ({ page }) => {
  await page.goto("/gb/cities");
  await page.getByLabel("Independent cafés", { exact: true }).selectOption("3");
  await page.getByLabel("Looking for one town?").fill("Woodston");
  await page.getByRole("listbox").getByRole("option", { name: /Woodston/ }).first().click();
  const found = page.getByRole("region", { name: "The town you looked up" });
  await expect(found).toContainText("Woodston");
  await expect(found).toContainText("Doesn’t fit “Independent cafés: 3 or more”");
  await found.getByRole("button", { name: "Find areas in Woodston" }).click();
  await expect(page).toHaveURL(/\/gb(#|$)/);
});

test("another region's towns never stay on screen: Undo after changing region reads its own again", async ({ page }) => {
  await page.goto("/gb/cities");
  await page.getByRole("button", { name: "Find areas in Westwood" }).click();
  await page.goBack();
  await expect(page.getByRole("heading", { name: "4 towns fit" })).toBeVisible();
  await page.getByRole("button", { name: /Change where you’re looking/ }).click();
  await page.getByRole("button", { name: /United States|South Carolina/ }).first().click();
  const sc = page.getByRole("button", { name: /^South Carolina/ });
  if (await sc.isVisible().catch(() => false)) await sc.click();
  await expect(page).toHaveURL(/\/us\/sc$/);
  await page.getByRole("button", { name: /Compare towns/ }).click();
  await expect(page.getByRole("heading", { name: /Compare towns in South Carolina/ })).toBeVisible();
  const read = page.waitForRequest(/\/e2e\/towns\.json/);
  await page.getByRole("button", { name: "Undo" }).click();
  await read;
  await expect(page.getByRole("heading", { name: /Compare towns in Peterborough|Compare towns in Great Britain/ })).toBeVisible();
});

test("a place picked keeps the keyboard where it was", async ({ page }) => {
  await page.goto("/gb/cities");
  const box = page.getByRole("combobox", { name: "Near enough to somewhere you need to get to?" });
  await box.fill("PE1 1QL");
  await expect(page.getByRole("option", { name: /PE1 1QL/ }).first()).toBeVisible(); // past "Searching…"
  await box.press("Enter");
  await expect(page.getByRole("button", { name: "Remove this journey" })).toBeVisible();
  await expect(box).toBeFocused();
});

test("a type of home: its own typical price, filtered and said", async ({ page }) => {
  await page.goto("/gb/cities");
  await page.getByLabel("Type of home", { exact: true }).selectOption("terraced");
  await page.getByLabel("Typical terraced house price", { exact: true }).selectOption("200000");
  expect(await rows(page)).toEqual(["Peterborough", "Woodston"]);
  await expect(page.locator(".town").first()).toContainText("£190,000 typical terraced house price");
  await expect(page.getByText("1 town has no figure for typical terraced house price, so it isn’t in the list.")).toBeVisible();
  await page.getByRole("button", { name: "Set all back to Any" }).click();
  await expect(page.getByLabel("Type of home", { exact: true })).toHaveValue("");
  await expect(page.getByRole("heading", { name: "4 towns fit" })).toBeVisible();
});

test("someone looking for a good area who hasn't chosen a town is pointed to the towns", async ({ page }) => {
  await page.goto("/gb");
  await page.getByRole("button", { name: /No, just a good area/ }).click();
  await page.getByRole("button", { name: "Compare towns" }).click();
  await expect(page).toHaveURL(/\/gb\/cities$/);
});

test("a commute search over the whole region offers its towns, with the journey filled in", async ({ page }) => {
  await page.goto("/gb");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  await page.getByRole("combobox", { name: "Where do you need to get to?" }).fill("PE1 1QL");
  await page.getByRole("option", { name: /PE1 1QL/ }).first().click();
  await page.getByRole("checkbox", { name: "Drive" }).check();
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
  await expect(page.getByRole("heading", { name: /\d+ areas? match/ })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: "Compare the towns within this journey" }).click();
  await expect(page).toHaveURL(/\/gb\/cities$/);
  await expect(page.getByRole("combobox", { name: "Near enough to somewhere you need to get to?" })).toHaveValue("PE1 1QL");
  await expect(page.getByLabel("Travelling", { exact: true })).toHaveValue("drive");
  await expect(page.locator(".town").first()).toContainText(/min by car to PE1 1QL/);
});
