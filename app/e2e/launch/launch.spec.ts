/**
 * The launch rehearsal (docs/LAUNCH.md): each person in people.ts, start to a home, on their own
 * device, against the live site. It records what they'd see (what search offered, how long the first
 * answer took, the first areas, the ways to see homes) to test-results/launch/<id>.json with
 * screenshots, and fails on what no visitor should meet. Run by hand:
 *   npx playwright test -c playwright.launch.config.ts [-g gb-canary]
 * It never presses "Show homes" (real lookups, behind Cloudflare's check for a person).
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { expect, type Locator, type Page, test } from "@playwright/test";
import { fingers } from "./fingers";
import { PEOPLE, type Person, type Way } from "./people";

const OUT = `test-results/launch/${process.env.HAH_RUN ?? "latest"}`;
mkdirSync(OUT, { recursive: true });
const WAYS: Record<Way, RegExp> = { walk: /^Walk$/, cycle: /^(Cycle|Bike)$/, drive: /^Drive$/, transit: /^Any public trans/, train: /^Train/ };
const km = ([a, b]: number[], [c, d]: number[]) => Math.hypot((a - c) * Math.cos((b * Math.PI) / 180), b - d) * 111.2;

export function placesInLink(url: string): [number, number][] {
  const s = /#s=([^&]+)/.exec(url)?.[1];
  if (!s) return [];
  const j = JSON.parse(Buffer.from(s, "base64url").toString("utf8"));
  return [...(j.t ?? []).map((t: { a: [number, number] | null }) => t.a).filter(Boolean), ...(j.e?.a ? [j.e.a] : [])];
}

/** Type it, look at what's offered, and take the first: what most people do. */
async function pick(box: Locator, page: Page, text: string) {
  await box.click();
  await box.fill(text);
  const options = page.getByRole("listbox").getByRole("option").filter({ hasNotText: /Use where I am now|^Searching…$/ });
  await options.first().waitFor({ timeout: 30_000 });
  await page.waitForTimeout(700); // the list settles as files arrive
  const offered = (await options.allInnerTexts()).slice(0, 5).map((t) => t.replace(/\s*\n\s*/g, " | "));
  await options.first().click();
  return offered;
}

/** Press the words beside a tick box or radio, as a finger does (the input itself is hidden). */
async function press(input: Locator) {
  const label = input.locator("xpath=ancestor::label[1]");
  await label.evaluate((l) => l.scrollIntoView({ block: "center" }));
  await label.click();
  await expect(input).toBeChecked();
}

async function fits(page: Page) {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
}

async function journey(page: Page, p: Person) {
  const got: Record<string, unknown> = { id: p.id, who: p.who, problems: [] as string[] };
  const problems = got.problems as string[];
  page.on("pageerror", (e) => problems.push(`script error: ${e.message.slice(0, 160)}`));
  page.on("response", (r) => r.status() >= 400 && !/\.bin$|\/geocode\/|\.pbf$/.test(r.url()) /* no such tile, index file or glyph: a plain "nothing here" */ && /homearea\.info/.test(r.url()) && problems.push(`HTTP ${r.status()} ${new URL(r.url()).pathname}`));
  // rehearsals must not count as visitors
  await page.route(/goatcounter\.com|gc\.zgo\.at|cloudflareinsights\.com/, (r) => r.abort());
  const shot = (n: string) => page.screenshot({ path: `${OUT}/${p.id}-${n}.jpg`, type: "jpeg", quality: 60 }).catch(() => {});
  try {
    const t0 = Date.now();
    await page.goto(p.path);
    const first = page.getByRole("button", { name: p.around ? /No, just a good area/ : p.to!.length > 1 ? /Yes, two or more/ : /Yes, one place/ });
    await first.waitFor();
    got.firstScreenMs = Date.now() - t0;
    await first.click();
    got.offered = [];
    for (const [i, t] of (p.to ?? []).entries()) {
      const box = page.getByRole("combobox", { name: i ? "And where else?" : "Where do you need to get to?" });
      (got.offered as unknown[]).push(await pick(box, page, t.types));
      const place = page.getByRole("region", { name: `Place ${i + 1}` });
      const way = place.getByRole("checkbox", { name: WAYS[t.way] });
      if (!(await way.count())) problems.push(`no "${t.way}" here`);
      await press((await way.count()) ? way : place.getByRole("checkbox", { name: WAYS.drive }));
      await place.getByRole("combobox", { name: /longest (journey|trip)/ }).selectOption(String(t.min));
    }
    if (p.around) {
      (got.offered as unknown[]).push(await pick(page.getByRole("combobox", { name: "Which town or area do you want to look in?" }), page, p.around.types));
      if (p.around.miles) {
        const far = page.getByRole("combobox", { name: "How far around it?" });
        const values = await far.locator("option").evaluateAll((o) => o.map((x) => (x as HTMLOptionElement).value));
        await far.selectOption(values.includes(p.around.miles) ? p.around.miles : { index: 1 });
      }
    }
    await page.getByRole("button", { name: "Next" }).click();
    if (p.walkable) await press(page.getByRole("group", { name: "Walkability" }).getByRole("radio", { name: "Very walkable" }));
    if (p.level) {
      const group = page.getByRole("group").filter({ has: page.getByRole("radio") }).filter({ hasNotText: "Walkability" }).first();
      got.measure = (await group.innerText()).split("\n")[0];
      await press(group.getByRole("radio").nth(p.level.nth));
    }
    await shot("1-question");
    const t1 = Date.now();
    await page.getByRole("button", { name: /^(Show (my|\d+) areas?|Working it out…)$/ }).click();
    const answer = page.getByRole("heading", { level: 2, name: /areas? match|Nowhere matches yet/ });
    await answer.waitFor({ timeout: 90_000 });
    got.answerMs = Date.now() - t1;
    await page.locator('.areas[aria-busy="false"]').waitFor({ timeout: 60_000 });
    await page.waitForTimeout(2500); // names and tiles
    got.answer = await answer.innerText();
    const cards = page.locator(".area-list > li");
    got.areas = (await cards.allInnerTexts()).filter(Boolean).slice(0, 4).map((t) => t.replace(/\s*\n\s*/g, " | "));
    got.warnings = await page.locator(".areas .hint.warn").allInnerTexts();
    got.offBy = placesInLink(page.url()).map((at, i) => Number(km(at, (p.to?.[i] ?? p.around!).at).toFixed(1)));
    await shot("2-areas");
    const wide = await fits(page);
    if (wide > 1) problems.push(`page scrolls sideways by ${wide}px`);
    if (!/match/.test(String(got.answer)) || /Nowhere/.test(String(got.answer))) problems.push("nothing matched");
    for (const [i, d] of (got.offBy as number[]).entries()) if (d > 3) problems.push(`place ${i + 1} is ${d} km from the real one`);
    if ((got.areas as string[]).some((a) => /^This area/.test(a))) problems.push("an area has no name");

    if (p.check) {
      await page.getByRole("button", { name: "Check a place" }).click();
      const sheet = page.getByRole("dialog");
      got.checkOffered = await pick(sheet.getByRole("combobox", { name: "Look up an address or place" }), page, p.check.types);
      await expect(sheet).toHaveAccessibleName(/Why (not )?here\?/, { timeout: 40_000 });
      await sheet.getByRole("listitem").first().waitFor();
      const said = (await sheet.getByRole("listitem").allInnerTexts()).join(" / ");
      got.checkSaid = said.slice(0, 400);
      const m = /(\d+) min/.exec(said);
      const over = /More than (\d+) min/.exec(said);
      if (over) {
        if (Number(over[1]) >= p.check.min[1]) problems.push(`${p.check.types}: over ${over[1]} min, a local would say ${p.check.min.join("–")}`);
      } else if (!m) problems.push("no minutes for the place checked");
      else if (Number(m[1]) < p.check.min[0] || Number(m[1]) > p.check.min[1]) problems.push(`${p.check.types}: ${m[1]} min, a local would say ${p.check.min.join("–")}`);
      await shot("3-check");
      await page.keyboard.press("Escape");
    }
    if (await cards.count()) {
      await cards.first().getByRole("button", { name: /^Homes/ }).click();
      const sheet = page.getByRole("dialog");
      await sheet.waitFor();
      await page.waitForTimeout(800);
      const show = await sheet.getByRole("button", { name: /^Show homes/ }).count();
      const links = await sheet.getByRole("link").evaluateAll((a) => a.map((x) => ({ text: x.textContent?.trim().slice(0, 40), href: (x as HTMLAnchorElement).href })).filter((x) => !/homearea\.info/.test(x.href)));
      got.homes = { show: show > 0, links };
      if (!show && !links.length) problems.push("no way to see homes");
      await shot("4-homes");
    }
  } catch (e) {
    problems.push(`stopped: ${String((e as Error).message).split("\n")[0].slice(0, 200)}`);
    await shot("9-stopped");
  }
  writeFileSync(`${OUT}/${p.id}.json`, JSON.stringify(got, null, 1));
  return problems;
}

for (const p of PEOPLE) {
  const device = p.device ?? "iphone";
  test.describe(p.who, () => {
    test.use({ timezoneId: p.tz });
    test(p.id, async ({ page }, info) => {
      test.skip(info.project.name !== device, "another device");
      fingers(page, info);
      expect(await journey(page, p)).toEqual([]);
    });
  });
}
