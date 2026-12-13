/**
 * On a phone the Homes sheet asks rent or buy, then offers Show homes at once, with the other
 * choices folded under "Filters" (Andrew, 2026-12-13: Show homes sat below the fold).
 */
import { expect, test } from "@playwright/test";

const b64 = (o: unknown) => Buffer.from(JSON.stringify(o)).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const SC_SEARCH = `#s=${b64({ v: 3, g: "us-sc", c: "all", t: [{ l: "PE1 1QL", a: [-0.2499, 52.57453], m: { walk: 15 } }], f: {}, p: { channel: "rent", propertyType: "any" } })}`;

test("on a phone: Show homes comes straight after rent or buy, with the filters folded under it", async ({ page }) => {
  await page.goto(`/us/sc${SC_SEARCH}`);
  await expect(page.getByRole("heading", { level: 2, name: /areas? match/ })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  const sheet = page.getByRole("dialog");
  // in view without scrolling the sheet
  await expect(sheet.getByRole("button", { name: "Show homes" })).toBeInViewport();
  await expect(sheet.getByRole("radio", { name: "Rent" })).toBeChecked();
  // the rest is folded, and says what is in it
  await expect(sheet.getByRole("textbox", { name: "Minimum bedrooms" })).toBeHidden();
  await sheet.getByText("Filters", { exact: true }).click();
  await sheet.getByRole("textbox", { name: "Minimum bedrooms" }).fill("2");
  await expect(sheet.getByText("Filters · 1 on")).toBeVisible();
  // what pressing it sends is said before it is pressed, as on a desktop
  await expect(sheet.getByText(/Showing homes sends this area’s outline/)).toBeVisible();
});
