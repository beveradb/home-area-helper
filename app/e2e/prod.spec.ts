import { expect, test } from "@playwright/test";

// Peterborough station, 20 min walk + cycle + drive, overall deprivation >= 7 (the 2019 demo).
test("production: data loads, a search runs and produces portal links", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const offsite: string[] = [];
  page.on("request", (r) => {
    const host = new URL(r.url()).host;
    if (!/(^|\.)homearea\.info$|\.pages\.dev$/.test(host) && !r.url().startsWith("data:") && !r.url().startsWith("blob:")) offsite.push(r.url());
  });
  await page.goto("/");
  const input = page.getByRole("combobox", { name: "Where do you need to get to?" });
  await input.fill("PE1 1QL");
  await page.getByRole("option", { name: /PE1 1QL/ }).first().click();
  for (const m of ["Walk", "Cycle", "Drive"]) await page.getByRole("combobox", { name: m }).selectOption("20");
  await page.getByRole("slider", { name: "Overall deprivation" }).fill("7");
  await page.getByRole("button", { name: "Show where I could live" }).click();
  await expect(page.getByRole("heading", { level: 2 })).toContainText(/sq miles/, { timeout: 60_000 });
  await expect(page.getByRole("link", { name: "Zoopla" }).first()).toHaveAttribute("href", /polyenc=/);
  expect(errors).toEqual([]);
  expect(offsite).toEqual([]); // no third-party requests at all
});
