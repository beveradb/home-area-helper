import { readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { REGIONS } from "../config";
import { homeHead, homeLinks, regionPages } from "./page";

const INDEX = resolve(__dirname, "../../index.html");
const BLOCK = /(<!-- page:[^\n]*-->\n)([\s\S]*?)\n\s*<!-- \/page -->/;

describe("index.html", () => {
  it("carries the home page's head between the page markers: UPDATE_HEAD=1 npx vitest run src/seo/page.test.ts rewrites it", () => {
    const html = readFileSync(INDEX, "utf8");
    expect(html).toMatch(BLOCK);
    if (process.env.UPDATE_HEAD) writeFileSync(INDEX, html.replace(BLOCK, (_, open) => `${open}${homeHead()}\n    <!-- /page -->`));
    expect(readFileSync(INDEX, "utf8").match(BLOCK)![2]).toBe(homeHead());
  });
});

describe("regionPages", () => {
  it("makes one page per region, each with its own head and the first screen's words", async () => {
    const pages = await regionPages();
    expect(pages.map((p) => p.path).sort()).toEqual(Object.values(REGIONS).map((r) => r.path).sort());
    for (const p of pages) {
      expect(p.head).toContain(`<link rel="canonical" href="https://homearea.info${p.path}" />`);
      expect(p.head).toContain(`<meta property="og:url" content="https://homearea.info${p.path}" />`);
      expect(p.head).toMatch(/<title>Find the right area to rent or buy in [^<]+ \| Home Area Helper<\/title>/);
      expect(p.head).toMatch(/"@type":"BreadcrumbList"/);
      expect(p.image).toMatch(/\/example-[a-z-]+(-[^/]*)?\.jpg$/); // every region has its own picture
      expect(p.body).toContain("Looking for a place to rent or buy?");
      expect(p.body).toContain("About the data in ");
      expect(p.body).toContain("How it works");
      expect(p.head + p.body).not.toMatch(/undefined|NaN|\[object/);
    }
  });

  it("escapes what it writes into the head", async () => {
    const gb = (await regionPages()).find((p) => p.id === "gb")!;
    expect(gb.head).toContain("<title>Find the right area to rent or buy in Great Britain | Home Area Helper</title>");
    expect(gb.head).not.toMatch(/content="[^"]*<[^"]*"/);
  });
});

it("every region's page, and the home page without scripts, link to every other region", async () => {
  const links = (html: string) => [...html.matchAll(/<a href="([^"]+)"/g)].map((m) => m[1]);
  const paths = Object.values(REGIONS).map((r) => r.path).sort();
  expect(links(homeLinks()).sort()).toEqual(paths);
  const gb = (await regionPages()).find((p) => p.id === "gb")!;
  expect(links(gb.body).sort()).toEqual(paths);
});
