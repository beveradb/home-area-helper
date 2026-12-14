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

// Each region's address is its own pre-rendered page (scripts/prerender.mjs writes dist/gb.html…).
// A rule in _redirects applies even where a file matches, so none may name one; the e2e test
// region-pages.spec.ts checks each address answers with its own page.
test("_redirects leaves every region's address to its own page", () => {
  const rules = readFileSync(file("_redirects"), "utf8")
    .split("\n")
    .map((l) => l.trim())
    .filter((l) => l && !l.startsWith("#"))
    .map((l) => l.split(/\s+/));
  const regionPaths = new Set(Object.values(REGIONS).map((r) => r.path));
  for (const [from] of rules) expect(regionPaths.has(from.replace(/\/$/, "")), from).toBe(false);
  // the first Canadian region's old address still goes to Canada
  expect(rules).toContainEqual(["/ca/on", "/ca", "301"]);
  // home alerts open in the app
  expect(rules).toContainEqual(["/alerts", "/", "200"]);
});

test("an alert's address is never indexed, nor in the sitemap", () => {
  const headers = readFileSync(file("_headers"), "utf8");
  expect(headers).toMatch(/^\/alerts\n\s+X-Robots-Tag: noindex$/m);
  expect(sitemapXml()).not.toContain("/alerts");
});

test("robots.txt allows crawling and names the sitemap", () => {
  const robots = readFileSync(file("robots.txt"), "utf8");
  expect(robots).toMatch(/^User-agent: \*$/m);
  expect(robots).not.toMatch(/^Disallow: \/$/m);
  expect(robots).toContain(`Sitemap: ${SITE}/sitemap.xml`);
});
