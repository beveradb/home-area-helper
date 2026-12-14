import { expect, type Page, test } from "@playwright/test";

// Email alerts for new homes, against the stub listings service (e2e/stub-listings.mjs keeps alerts in
// memory and sends no email) and a fake Turnstile. Nothing here reaches a real service.

const b64 = (o: unknown) => Buffer.from(JSON.stringify(o)).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const search = `#s=${b64({ v: 3, g: "us-sc", c: "all", t: [{ l: "PE1 1QL", a: [-0.2499, 52.57453], m: { walk: 15 } }], f: {}, p: { channel: "buy", propertyType: "any" } })}`;
const STUB = "http://localhost:8797";
const TURNSTILE = "challenges.cloudflare.com";
const FAKE_TURNSTILE = `window.turnstile = { render(el, o) { this.o = o; this.reset(); return "w"; }, reset() { setTimeout(() => this.o.callback("e2e-token-" + Math.random()), 30); }, remove() {} };`;

async function homes(page: Page) {
  await page.route(`https://${TURNSTILE}/**`, (route) => route.fulfill({ contentType: "application/javascript", body: FAKE_TURNSTILE }));
  await page.goto(`/us/sc${search}`);
  await expect(page.getByRole("heading", { level: 2, name: /areas? match/ })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: /^Homes/ }).first().click();
  await page.getByRole("button", { name: "Show homes" }).click();
  await expect(page.locator(".home-pin").first()).toBeVisible({ timeout: 15_000 });
}

/** The alert page has no region to name a service: it asks production's, which these tests hand to the stub. */
async function toStub(page: Page) {
  await page.route("https://listings.homearea.info/**", async (route) => {
    const u = new URL(route.request().url());
    route.fulfill({ response: await route.fetch({ url: `${STUB}${u.pathname}` }) });
  });
}

async function stubAlerts(page: Page): Promise<{ token: string; email: string; status: string; request: { region: string; channel: string; polygon: { coordinates: number[][][] } } }[]> {
  return (await page.request.get(`${STUB}/stub/alerts`)).json();
}

test("an alert is set from the homes sheet, confirmed from its page, then stopped", async ({ page }) => {
  await homes(page);
  const sheet = page.getByRole("dialog");
  await sheet.getByRole("button", { name: "Email me new homes here" }).click();
  await expect(sheet).toContainText("Once a day, only when there’s something new.");
  await expect(sheet.locator(".alert-search")).toHaveText(/^For sale/);
  await expect(sheet).toContainText("We keep your email and this search on our server only while the alert runs, then delete both.");
  const email = `e2e-${Date.now()}@example.com`;
  await sheet.getByLabel("Your email").fill(email);
  await sheet.getByRole("button", { name: "Send confirm link" }).click();
  await expect(sheet.getByText("Check your email to confirm. Nothing is sent until you do.")).toBeVisible();

  const mine = (await stubAlerts(page)).find((a) => a.email === email)!;
  expect(mine.request.region).toBe("us-sc");
  expect(mine.request.channel).toBe("buy");
  expect(mine.request.polygon.coordinates[0].length).toBeGreaterThan(3);

  // the email's "Confirm" link: opening it changes nothing until the button is pressed
  await toStub(page);
  await page.goto(`/alerts#${mine.token}:confirm`);
  await expect(page.getByRole("heading", { name: "Your home alert" })).toBeVisible();
  await expect(page.getByText("Not confirmed yet: nothing is sent until you confirm.")).toBeVisible();
  expect((await stubAlerts(page)).find((a) => a.token === mine.token)!.status).toBe("pending");
  await expect(page.getByRole("button", { name: "Confirm the alert" })).toBeFocused();
  await expect(page.locator(".alert-shape path")).toHaveAttribute("d", /^M/);
  await page.getByRole("button", { name: "Confirm the alert" }).click();
  await expect(page.getByText("Confirmed. The first email comes when a new home that fits is listed.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Keep it for 30 more days" })).toBeVisible();
  await page.getByRole("button", { name: "Stop and delete" }).click();
  await expect(page.getByRole("heading", { name: "Alert stopped" })).toBeVisible();
  expect((await stubAlerts(page)).some((a) => a.token === mine.token)).toBe(false);
});

test("a full region says when a slot frees, and a bad link says the alert has ended", async ({ page }) => {
  await homes(page);
  const sheet = page.getByRole("dialog");
  await sheet.getByRole("button", { name: "Email me new homes here" }).click();
  await sheet.getByLabel("Your email").fill("full@example.com");
  await sheet.getByRole("button", { name: "Send confirm link" }).click();
  await expect(sheet.getByText(/All email alerts here are taken; one frees on 9 January/)).toBeVisible();

  await toStub(page);
  await page.goto("/alerts#nonsense");
  await expect(page.getByText("This alert has ended, or the link is out of date.")).toBeVisible();
  await page.goto(`/alerts#stub999999.${"9".repeat(32)}`);
  await expect(page.getByText("This alert has ended, or the link is out of date.")).toBeVisible();
});
