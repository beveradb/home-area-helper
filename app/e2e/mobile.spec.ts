import { expect, test } from "@playwright/test";

test("on a phone: one question at a time, then the map above the area cards, all targets finger-sized", async ({ page }) => {
  await page.goto("/");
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
  const small = await page.evaluate(() =>
    [...document.querySelectorAll<HTMLElement>("button, a, select, input")]
      .filter((el) => !el.closest(".map") && el.offsetParent !== null)
      .map((el) => ({ name: el.getAttribute("aria-label") ?? el.textContent?.trim().slice(0, 30), r: el.getBoundingClientRect() }))
      .filter((x) => x.r.width < 44 || x.r.height < 44)
      .map((x) => `${x.name} ${Math.round(x.r.width)}x${Math.round(x.r.height)}`),
  );
  expect(small).toEqual([]);
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await expect(page.getByRole("link", { name: "Zoopla" })).toBeVisible();
});
