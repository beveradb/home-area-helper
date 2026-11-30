import { expect, test } from "@playwright/test";

// Peterborough station, 20 min walk + cycle + drive, in the least deprived 30%.
test("production: data loads, a search runs and produces portal links", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const offsite: string[] = [];
  page.on("request", (r) => {
    const host = new URL(r.url()).host;
    if (!/(^|\.)homearea\.info$|\.pages\.dev$/.test(host) && !r.url().startsWith("data:") && !r.url().startsWith("blob:")) offsite.push(r.url());
  });
  await page.goto("/");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  const input = page.getByRole("combobox", { name: "Where do you need to get to?" });
  await input.fill("PE1 1QL");
  await page.getByRole("option", { name: /PE1 1QL/ }).first().click();
  for (const m of ["Walk", "Cycle", "Drive"]) {
    await page.getByRole("checkbox", { name: m }).check();
    await page.getByRole("combobox", { name: `${m}: longest journey` }).selectOption("20");
  }
  await page.getByRole("button", { name: "Next" }).click();
  await page.getByRole("group", { name: "Overall deprivation" }).getByRole("radio", { name: "Best 30%" }).check();
  await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
  await expect(page.getByRole("heading", { level: 2, name: /areas? match/ })).toBeVisible({ timeout: 60_000 });
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await expect(page.getByRole("link", { name: "Zoopla" })).toHaveAttribute("href", /polyenc=/);
  expect(errors).toEqual([]);
  expect(offsite).toEqual([]); // no third-party requests at all
});
