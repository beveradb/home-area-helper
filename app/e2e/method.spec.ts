import { expect, test } from "@playwright/test";

const b64 = (o: unknown) => Buffer.from(JSON.stringify(o)).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const search = (region: string) => `#s=${b64({ v: 3, g: region, c: "all", t: [{ l: "PE1 1QL", a: [-0.2499, 52.57453], m: { walk: 15 } }], f: {}, p: { channel: "buy", propertyType: "any" } })}`;
const answered = (page: import("@playwright/test").Page) => expect(page.getByRole("heading", { level: 2, name: /areas? match|Nowhere matches yet/ })).toBeVisible({ timeout: 30_000 });

test("How the scores are made opens from How this works, explains the scores, and closing it goes back", async ({ page }) => {
  await page.goto(`/gb${search("gb")}`);
  await answered(page);
  await page.getByRole("button", { name: "How this works" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "How the scores are made" }).click();
  const sheet = page.getByRole("dialog");
  await expect(sheet.getByRole("heading", { level: 2, name: "How the scores are made" })).toBeVisible();
  // the region's own words load with the sheet; the shared parts are always there
  await expect(sheet.getByRole("status")).toHaveCount(0);
  for (const h of ["What a score from 1 to 10 means", "Walkability", "Travel times"]) await expect(sheet.getByRole("heading", { level: 3, name: h })).toBeVisible();
  await expect(sheet.getByText(/compared only with others in the same nation/).first()).toBeVisible();
  // every link leaves for an https page in a new tab
  for (const a of await sheet.getByRole("link").all()) {
    expect(await a.getAttribute("href")).toMatch(/^https:\/\//);
    expect(await a.getAttribute("target")).toBe("_blank");
  }
  await sheet.getByRole("button", { name: "Close" }).click();
  await expect(page.getByRole("dialog").getByRole("heading", { level: 2, name: "How this works" })).toBeVisible();
  // the keyboard is back where it left
  await expect(page.getByRole("dialog").getByRole("button", { name: "How the scores are made" })).toBeFocused();
});

test("where the score is chosen: whom areas are compared with, and the explainer returns to the choices", async ({ page }) => {
  await page.goto(`/us/sc${search("us-sc")}`);
  await answered(page);
  await page.getByRole("navigation", { name: "Sections" }).getByRole("button", { name: /^Search/ }).click();
  await page.getByRole("button", { name: /^Neighborhood/ }).click();
  const choices = page.getByRole("dialog");
  // South Carolina's own help already says whom areas are compared with: said once, not twice
  await expect(choices.getByText(/compared with the rest of South Carolina/)).toBeVisible();
  await expect(choices.getByText("Compared with other neighborhoods in South Carolina.")).toHaveCount(0);
  await choices.getByRole("button", { name: "How is this score made?" }).click();
  await expect(page.getByRole("dialog").getByRole("heading", { level: 2, name: "How the scores are made" })).toBeVisible();
  await page.getByRole("dialog").getByRole("button", { name: "Done" }).click();
  await expect(page.getByRole("dialog").getByRole("heading", { level: 2, name: "Neighborhood" })).toBeVisible();
  await expect(page.getByRole("dialog").getByRole("button", { name: "How is this score made?" })).toBeFocused();
});
