#!/usr/bin/env node
/**
 * Writes each region's own page, <outDir>/<path>.html (dist/gb.html, dist/us/sc.html…), from the built app's index.html and src/seo/page.tsx (built for Node
 * into dist-ssr by `vite build --ssr`). Run by `npm run build` after both builds:
 *
 *   node scripts/prerender.mjs [outDir]     # default dist
 *
 * Cloudflare Pages serves dist/gb.html at /gb, the region's address (dist/gb/index.html would be
 * served at /gb/, with /gb redirected there). _redirects must not also name these paths: its
 * rules apply even where a file matches. Fails, rather than writing a page that points nowhere, when index.html has
 * lost its page markers or a region's share picture isn't in the build.
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const app = join(dirname(fileURLToPath(import.meta.url)), "..");
const out = join(app, process.argv[2] ?? "dist");
const { homeLinks, regionPages } = await import(pathToFileURL(join(app, "dist-ssr", "page.js")).href);

const index = readFileSync(join(out, "index.html"), "utf8");
const BLOCK = /(<!-- page:[^\n]*-->\n)[\s\S]*?\n(\s*<!-- \/page -->)/;
const ROOT = '<div id="root"></div>';
const LANG = /<html lang="[^"]*">/;
if (!BLOCK.test(index) || !index.includes(ROOT) || !LANG.test(index)) throw new Error(`${out}/index.html has lost its page markers, its empty #root or <html lang>`);

const pages = await regionPages();
for (const p of pages) {
  if (!existsSync(join(out, p.image))) throw new Error(`${p.id}: its share picture ${p.image} isn't in ${out}`);
  // a function, so "$" in the text is never read as a replacement pattern
  const html = index.replace(BLOCK, (_, open, close) => `${open}${p.head}\n${close}`).replace(ROOT, () => `<div id="root">${p.body}</div>`)
    .replace(LANG, () => `<html lang="${p.lang}">`);
  const file = join(out, `${p.path}.html`);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, html);
}
// last: the pages above start from an index.html with an empty #root
writeFileSync(join(out, "index.html"), index.replace(ROOT, () => `${ROOT}\n    <noscript>${homeLinks()}</noscript>`));
console.log(`${pages.length} region pages → ${out}/<path>.html`);
