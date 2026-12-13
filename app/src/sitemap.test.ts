import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test } from "vitest";
import { REGIONS } from "./config";
import { SITE, sitemapXml } from "./sitemap";

const file = (name: string) => resolve(process.cwd(), "public", name); // vitest runs from app/

// Search engines find the regions' addresses from public/sitemap.xml. It is written from REGIONS,
// so a region added or retired there must be added or retired here too:
// UPDATE_SITEMAP=1 npx vitest run src/sitemap.test.ts
test("public/sitemap.xml lists the home page and every region's address", () => {
  if (process.env.UPDATE_SITEMAP) writeFileSync(file("sitemap.xml"), sitemapXml());
  expect(readFileSync(file("sitemap.xml"), "utf8")).toBe(sitemapXml());
  const locs = [...sitemapXml().matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
  expect(locs).toHaveLength(Object.keys(REGIONS).length + 1);
  expect(new Set(locs).size).toBe(locs.length);
});

test("every sitemap address is served by _redirects (or is the home page)", () => {
  const redirects = readFileSync(file("_redirects"), "utf8");
  const served = new Set(redirects.split("\n").map((l) => l.trim().split(/\s+/)).filter((p) => p[2] === "200").map((p) => p[0]));
  for (const r of Object.values(REGIONS)) expect(served, r.path).toContain(r.path);
});

test("robots.txt allows crawling and names the sitemap", () => {
  const robots = readFileSync(file("robots.txt"), "utf8");
  expect(robots).toMatch(/^User-agent: \*$/m);
  expect(robots).not.toMatch(/^Disallow: \/$/m);
  expect(robots).toContain(`Sitemap: ${SITE}/sitemap.xml`);
});
