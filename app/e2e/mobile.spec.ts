import { expect, test } from "@playwright/test";

test("on a phone the map sits above the form and a search works", async ({ page }) => {
  await page.goto("/");
  const map = page.getByTestId("map");
  const input = page.getByRole("combobox", { name: "Where do you need to get to?" });
  await expect(input).toBeVisible();
  const mapBox = (await map.boundingBox())!;
  const inputBox = (await input.boundingBox())!;
  expect(mapBox.y).toBeLessThan(inputBox.y);
  expect(mapBox.width).toBeGreaterThan(300);
  await input.fill("PE1 1QL");
  await page.getByRole("option", { name: /PE1 1QL/ }).first().click();
  await page.getByRole("combobox", { name: "Walk" }).selectOption("10");
  await page.getByRole("button", { name: "Show where I could live" }).click();
  await expect(page.getByRole("heading", { level: 2 })).toContainText(/sq miles/, { timeout: 30_000 });
});
