/**
 * Is the famous one first? Scores e2e/launch/landmarks.ts against a region's live index, the way the app
 * searches:  npx tsx scripts/landmarks.ts [region…]  (HAH_DATA_URL for other data). Prints the misses.
 */
import type { RegionManifest, RegionsIndex } from "@homearea/engine";
import { LANDMARKS } from "../e2e/launch/landmarks";
import { geocoderFor } from "../src/geocode";

const data = process.env.HAH_DATA_URL ?? "https://data.homearea.info";
const only = process.argv.slice(2);
const index: RegionsIndex = await (await fetch(`${data}/regions.json`, { cache: "no-store" })).json();
const km = ([a, b]: number[], [c, d]: number[]) => Math.hypot((a - c) * Math.cos((b * Math.PI) / 180), b - d) * 111.2;
const geos = new Map<string, Promise<ReturnType<typeof geocoderFor>>>();
const geo = (id: string) => {
  if (!geos.has(id))
    geos.set(id, (async () => {
      const base = `${data}/${index.regions.find((r) => r.id === id)!.path}`;
      return geocoderFor((await (await fetch(`${base}/manifest.json`)).json()) as RegionManifest, base);
    })());
  return geos.get(id)!;
};
const list = LANDMARKS.filter((l) => !only.length || only.includes(l.region));
let first = 0, listed = 0;
for (const l of list) {
  const found = (await (await geo(l.region)).search(l.typed)).slice(0, 8);
  const at = found.findIndex((r) => km(r.at, l.at) <= l.within);
  if (at === 0) first++;
  if (at >= 0) listed++;
  if (at !== 0) console.log(`${l.region}  "${l.typed}"  right at ${at < 0 ? "none" : at + 1}; first: ${found[0] ? `${found[0].label} | ${found[0].detail} (${km(found[0].at, l.at).toFixed(1)} km off)` : "nothing"}`);
}
console.log(`first ${first}/${list.length} (${Math.round((100 * first) / list.length)}%), listed ${listed}/${list.length}`);
