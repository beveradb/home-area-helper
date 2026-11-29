import { expect, type Page, test } from "@playwright/test";

const LEGACY_DEMO =
  "/#%7B%22saved_date%22%3A%222022-08-03T08%3A58%3A23.453Z%22%2C%22targets%22%3A%5B%7B%22target%22%3A%22Peterborough%20railway%20station%2C%20PE1%201QL%22%2C%22walking%22%3A%2220%22%2C%22cycling%22%3A%2220%22%2C%22bus%22%3A%2220%22%2C%22coach%22%3A0%2C%22train%22%3A0%2C%22driving%22%3A%2220%22%2C%22deprivation%22%3A%227%22%2C%22income%22%3A0%2C%22crime%22%3A0%2C%22health%22%3A0%2C%22education%22%3A0%2C%22services%22%3A0%2C%22environment%22%3A0%2C%22fallbackradius%22%3A%221.%22%2C%22maxradius%22%3A%220.%22%2C%22minarea%22%3A%220.00001%22%2C%22simplify%22%3A%220.0001%22%2C%22buffer%22%3A%220.0001%22%7D%5D%7D";

const place = (page: Page) => page.getByRole("combobox", { name: "Where do you need to get to?" });

async function pickPlace(page: Page, text: string, option: RegExp) {
  await place(page).fill(text);
  await page.getByRole("option", { name: option }).first().click();
}

async function runSearch(page: Page) {
  await page.getByRole("button", { name: "Show where I could live" }).click();
  await expect(page.getByRole("heading", { level: 2 })).toBeVisible({ timeout: 30_000 });
}

test.beforeEach(async ({ page }) => {
  page.on("pageerror", (e) => console.log("pageerror:", e.message));
});

test("postcode search, walk time and a filter produce an area with portal links", async ({ page }) => {
  await page.goto("/");
  await pickPlace(page, "PE1 1QL", /PE1 1QL/);
  await page.getByRole("combobox", { name: "Walk" }).selectOption("15");
  await page.getByRole("slider", { name: "Overall deprivation" }).fill("3");
  await runSearch(page);
  await expect(page.getByRole("heading", { level: 2 })).toContainText(/sq miles/);
  const zoopla = page.getByRole("link", { name: "Zoopla" }).first();
  await expect(zoopla).toHaveAttribute("href", /zoopla\.co\.uk\/to-rent\/map\/property\/uk\/\?.*polyenc=/);
  await expect(page.getByRole("link", { name: "Rightmove" }).first()).toHaveAttribute("href", /USERDEFINEDAREA/);
  await expect(page.getByRole("link", { name: "OnTheMarket" }).first()).toHaveAttribute("href", /polygons0=/);
  // property preferences flow into the links
  await page.getByRole("radio", { name: "Buy" }).click();
  await page.getByRole("textbox", { name: "Maximum price" }).fill("300000");
  await expect(zoopla).toHaveAttribute("href", /for-sale.*price_max=300000/);
  // the URL now carries the search
  expect(new URL(page.url()).hash).toMatch(/^#s=/);
});

test("layer toggles and the live re-run after changing a time", async ({ page }) => {
  await page.goto("/");
  await pickPlace(page, "peterborough station", /Peterborough.*Station/);
  await page.getByRole("combobox", { name: "Walk" }).selectOption("10");
  await runSearch(page);
  const title = page.getByRole("heading", { level: 2 });
  const before = await title.textContent();
  await page.getByRole("combobox", { name: "Walk" }).selectOption("20");
  await expect(title).not.toHaveText(before!, { timeout: 15_000 }); // re-ran automatically
  const walkLayer = page.getByRole("checkbox", { name: /Walk reach/ });
  await walkLayer.uncheck();
  await expect(walkLayer).not.toBeChecked();
});

test("a filter nothing passes explains itself and offers no links", async ({ page }) => {
  await page.goto("/");
  await pickPlace(page, "PE1 1QL", /PE1 1QL/);
  await page.getByRole("combobox", { name: "Walk" }).selectOption("5");
  await page.getByRole("slider", { name: "Overall deprivation" }).fill("10");
  await page.getByRole("slider", { name: "Income" }).fill("10");
  await runSearch(page);
  await expect(page.getByRole("heading", { level: 2 })).toHaveText("No matching area");
  await expect(page.getByText(/No area near .* meets/)).toBeVisible();
  await expect(page.getByRole("link", { name: "Zoopla" })).toHaveCount(0);
});

test("share link reproduces the search in a new tab", async ({ page, context }) => {
  await page.goto("/");
  await pickPlace(page, "PE1 1QL", /PE1 1QL/);
  await page.getByRole("combobox", { name: "Cycle" }).selectOption("10");
  await runSearch(page);
  const title = await page.getByRole("heading", { level: 2 }).textContent();
  const url = page.url();
  const p2 = await context.newPage();
  await p2.goto(url);
  await expect(p2.getByRole("heading", { level: 2 })).toHaveText(title!, { timeout: 30_000 });
  await expect(p2.getByRole("combobox", { name: "Cycle" })).toHaveValue("10");
});

test("2019 share links still open, converted, with unavailable modes explained", async ({ page }) => {
  await page.goto(LEGACY_DEMO);
  await expect(page.getByText(/made with the 2019 version/)).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("heading", { level: 2 })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("combobox", { name: "Walk" })).toHaveValue("20");
  await expect(page.getByRole("combobox", { name: "Drive" })).toHaveValue("20");
  await expect(page.getByText(/Bus isn't available yet/)).toBeVisible();
  await expect(place(page)).toHaveValue("Peterborough railway station, PE1 1QL");
});

test("dropping a pin on the map sets the target", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Show where I could live" })).toBeDisabled();
  const map = page.getByTestId("map");
  await expect(map).toBeVisible();
  await page.waitForTimeout(1000); // map load
  const box = (await map.boundingBox())!;
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(place(page)).toHaveValue("Dropped pin");
  await page.getByRole("combobox", { name: "Walk" }).selectOption("10");
  await runSearch(page);
});

test("saved searches persist across reloads", async ({ page }) => {
  await page.goto("/");
  await pickPlace(page, "PE1 1QL", /PE1 1QL/);
  await page.getByRole("combobox", { name: "Walk" }).selectOption("10");
  await runSearch(page);
  page.once("dialog", (d) => d.accept("Office walk"));
  await page.getByRole("button", { name: "Save search" }).click();
  await page.goto("/");
  await page.getByText("Saved searches (1)").click();
  await page.getByRole("button", { name: "Office walk", exact: true }).click();
  await expect(page.getByRole("heading", { level: 2 })).toBeVisible({ timeout: 30_000 });
});

test("two places, near all of them vs any of them", async ({ page }) => {
  await page.goto("/");
  await pickPlace(page, "PE1 1QL", /PE1 1QL/);
  await page.getByRole("combobox", { name: "Walk" }).first().selectOption("10");
  await page.getByRole("button", { name: "Add another place" }).click();
  const second = page.getByRole("combobox", { name: "And where else?" });
  await second.fill("peterborough station");
  await page.getByRole("option", { name: /Peterborough.*Station/ }).first().click();
  await page.getByRole("combobox", { name: "Walk" }).nth(1).selectOption("10");
  await runSearch(page);
  const area = async () => Number((await page.getByRole("heading", { level: 2 }).textContent())!.match(/[\d.]+/)?.[0] ?? 0);
  const all = await area();
  await page.getByRole("radio", { name: "Near any of them" }).click();
  await expect.poll(area, { timeout: 15_000 }).toBeGreaterThan(all);
});

test("walkability alone, around a place: no commute needed", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("radio", { name: "Around a place" }).click();
  await page.getByRole("combobox", { name: "Town, city or place" }).fill("PE1 1QL");
  await page.getByRole("option", { name: /PE1 1QL/ }).first().click();
  await page.getByRole("spinbutton", { name: /Within/ }).fill("1");
  const walk = page.getByRole("slider", { name: "Walkability" });
  await walk.fill("4"); // 0, 30, 50, 60, [70]
  await expect(page.getByText(/70\+ · very walkable/)).toBeVisible();
  await runSearch(page);
  await expect(page.getByRole("heading", { level: 2 })).toContainText(/sq miles/);
  await expect(page.getByRole("checkbox", { name: "Where you chose to look" })).toBeChecked();
  await expect(page.getByRole("checkbox", { name: "Ruled out by your filters" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Zoopla" }).first()).toHaveAttribute("href", /polyenc=/);
  // the link carries the area and the filter, and reproduces the search
  const url = page.url();
  const title = await page.getByRole("heading", { level: 2 }).textContent();
  await page.goto("about:blank");
  await page.goto(url);
  await expect(page.getByRole("heading", { level: 2 })).toHaveText(title!, { timeout: 30_000 });
  await expect(page.getByRole("radio", { name: "Around a place" })).toBeChecked();
});

test("deprivation alone across the map view", async ({ page }) => {
  await page.goto("/");
  await page.waitForTimeout(1000); // map load reports its view
  await page.getByRole("radio", { name: "The map view" }).click();
  await page.getByRole("slider", { name: "Overall deprivation" }).fill("6");
  await runSearch(page);
  await expect(page.getByRole("heading", { level: 2 })).toContainText(/sq miles/);
});

test("walkability narrows a commute search", async ({ page }) => {
  await page.goto("/");
  await pickPlace(page, "peterborough station", /Peterborough.*Station/);
  await page.getByRole("combobox", { name: "Cycle" }).selectOption("15");
  await runSearch(page);
  const area = async () => Number((await page.getByRole("heading", { level: 2 }).textContent())!.match(/[\d.]+/)?.[0] ?? 0);
  const before = await area();
  await page.getByRole("slider", { name: "Walkability" }).fill("5"); // 80+
  await expect.poll(area, { timeout: 15_000 }).toBeLessThan(before);
});

test("with 'Around a place' chosen, a map click places the area, not a commute pin", async ({ page }) => {
  await page.goto("/");
  const map = page.getByTestId("map");
  await page.waitForTimeout(1000); // map load
  await page.getByRole("radio", { name: "Around a place" }).click();
  const box = (await map.boundingBox())!;
  await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
  await expect(page.getByRole("combobox", { name: "Town, city or place" })).toHaveValue("Dropped pin");
  await expect(place(page)).toHaveValue("");
  await expect(page.getByRole("button", { name: "Show where I could live" })).toBeEnabled();
});
