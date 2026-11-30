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
  await expect(page.getByText("Step 1 of 4")).toBeVisible();
  await expect(page.getByTestId("map")).toBeHidden();
  const rows = page.locator(".option");
  await expect(rows).toHaveCount(2);
  for (const box of await rows.evaluateAll((els) => els.map((el) => el.getBoundingClientRect().height))) expect(box).toBeGreaterThanOrEqual(66);
  expect(await tooSmall(page)).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.getByRole("button", { name: /South Carolina/ }).click();
  await expect(page.getByRole("button", { name: /Yes, one place/ })).toBeVisible();
  await expect(page.getByText("Step 2 of 4")).toBeVisible();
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
