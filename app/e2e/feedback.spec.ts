import { expect, type Request, test } from "@playwright/test";

// "Report a problem" (src/feedback/): the form, the person check and the request, against a stubbed
// /v1/feedback and the fake Turnstile homes.spec.ts uses. Nothing here reaches GitHub or Cloudflare.

const b64 = (o: unknown) => Buffer.from(JSON.stringify(o)).toString("base64").replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const SEARCH = `#s=${b64({ v: 3, g: "us-sc", c: "all", t: [{ l: "PE1 1QL", a: [-0.2499, 52.57453], m: { walk: 15 } }], f: {}, p: { channel: "buy", propertyType: "any" } })}`;
const FAKE_TURNSTILE = `window.turnstile = { render(el, o) { this.o = o; this.reset(); return "w"; }, reset() { setTimeout(() => this.o.callback("e2e-token-" + Math.random()), 30); }, remove() {} };`;

test("How this works → Report a problem: says what goes with it, sends only that, and says where it went", async ({ page }) => {
  const sent: Request[] = [];
  await page.route("https://challenges.cloudflare.com/**", (r) => r.fulfill({ contentType: "application/javascript", body: FAKE_TURNSTILE }));
  const cors = { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "POST", "Access-Control-Allow-Headers": "Content-Type" };
  // the real service is never asked: anywhere but the stub's address fails the test
  await page.route("https://listings.homearea.info/**", (r) => r.abort());
  await page.route("http://localhost:8797/v1/feedback", (r) => {
    if (r.request().method() === "OPTIONS") return r.fulfill({ status: 204, headers: cors });
    sent.push(r.request());
    return r.fulfill({ status: 200, contentType: "application/json", headers: cors, body: JSON.stringify({ issue: 151, url: "https://github.com/beveradb/home-area-helper/issues/151" }) });
  });
  await page.goto(`/us/sc${SEARCH}`);
  await expect(page.getByRole("heading", { level: 2, name: /areas? match|Nowhere matches yet/ })).toBeVisible({ timeout: 30_000 });
  await page.getByRole("button", { name: "How this works" }).click();
  await page.getByRole("button", { name: "Report a problem or suggest something" }).click();
  const form = page.getByRole("dialog", { name: "Report a problem or an idea" });
  await expect(form).toBeVisible();
  await expect(form).toContainText("becomes a public issue on GitHub, without your email");
  await expect(form.getByRole("radio", { name: "Something else" })).toBeChecked();
  // a search has run, so its link is offered, unticked
  await expect(form.getByRole("checkbox", { name: /Include a link to your search/ })).not.toBeChecked();
  await form.getByRole("textbox", { name: "Your message" }).fill("Could it show school catchments?");
  await form.getByRole("button", { name: "Send" }).click();
  await expect(page.getByRole("dialog", { name: "Thank you" })).toBeVisible();
  await expect(page.getByRole("link", { name: "See issue #151 on GitHub" })).toBeVisible();
  expect(sent).toHaveLength(1);
  const body = sent[0].postDataJSON();
  expect(Object.keys(body).sort()).toEqual(["context", "kind", "message", "turnstileToken"]);
  expect(body).toMatchObject({ kind: "other", message: "Could it show school catchments?", context: { region: "us-sc", page: "info" } });
  expect(body.turnstileToken).toMatch(/^e2e-token-/);
  expect(JSON.stringify(body)).not.toContain("#s="); // the search stays put unless ticked
});

test("nothing matches a place: the way to say so is under the message, not hidden behind it", async ({ page }) => {
  await page.goto("/gb");
  await page.getByRole("button", { name: /Yes, one place/ }).click();
  await page.getByRole("combobox", { name: "Where do you need to get to?" }).fill("Qwxzzy Flobbington");
  await expect(page.getByRole("option", { name: /Nothing in .* matches that/ })).toBeVisible();
  const tell = page.getByRole("button", { name: "Tell us what you searched for" });
  // trial: Playwright refuses when something else would take the press (it sat under the list)
  await tell.click({ trial: true, timeout: 3000 });
  const list = (await page.getByRole("listbox").boundingBox())!;
  expect((await tell.boundingBox())!.y).toBeGreaterThanOrEqual(list.y + list.height);
});
