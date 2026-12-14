#!/usr/bin/env node
/**
 * Writes src/seo/regions.json (what each published region's page says about it) and
 * src/seo/names.json (their names, for the app's first screen), read from the live data (regions.json and each region's manifest). The pre-rendered region pages
 * (scripts/prerender.mjs) are built from it, so a build needs no network.
 *
 *   cd app && npm run region-snapshot            # from data.homearea.info
 *   DATA_URL=http://localhost:8000 npm run region-snapshot
 *
 * Run it after a region is added, or when a region's homes sources or transport change
 * (src/seo/about.test.ts fails when it no longer lists the same regions as REGIONS, and the nightly
 * src/seo/regions.live.test.ts when the published data has changed).
 */
import { writeFileSync } from "node:fs";

const DATA_URL = process.env.DATA_URL ?? "https://data.homearea.info";
const get = async (path) => {
  const res = await fetch(`${DATA_URL}/${path}`, { headers: { "User-Agent": "homearea-region-snapshot" } });
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return res.json();
};

const { regions } = await get("regions.json");
const out = {};
for (const r of [...regions].sort((a, b) => a.id.localeCompare(b.id))) {
  const m = await get(`${r.path}/manifest.json`);
  out[r.id] = {
    name: m.name,
    locale: m.locale ?? "en-GB",
    units: m.units,
    arriveBy: m.arriveBy,
    walkability: !!m.walkability,
    // the ways of travelling a search can use here
    modes: Object.entries(m.modes)
      .filter(([, v]) => v.enabled)
      .map(([k]) => k),
    portals: m.portals ?? [],
    listings: m.listings?.channels ?? [],
    homeLinks: (m.homeLinks ?? []).map((l) => l.name),
  };
}
writeFileSync(new URL("../src/seo/regions.json", import.meta.url), JSON.stringify(out, null, 1) + "\n");
// the names alone, small enough for the app's own bundle: its first screen names the region the
// address asks for before the list of regions has loaded (store.ts, addressRegion)
const names = Object.fromEntries(Object.entries(out).map(([id, r]) => [id, r.name]));
writeFileSync(new URL("../src/seo/names.json", import.meta.url), JSON.stringify(names, null, 1) + "\n");
console.log(`${Object.keys(out).length} regions → src/seo/regions.json, src/seo/names.json`);
