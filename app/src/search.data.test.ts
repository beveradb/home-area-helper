/**
 * Real searches against real data: what people actually type or paste, checked against a built
 * region (local `hah serve`) or the live data host. Skipped unless HAH_DATA_URL is set:
 *
 *   HAH_DATA_URL=http://localhost:8788 npx vitest run src/search.data.test.ts   # before publishing
 *   HAH_DATA_URL=https://data.homearea.info npx vitest run src/search.data.test.ts   # after
 *
 * Add a case whenever a real search fails: each one is a person's real query.
 */
import type { RegionManifest, RegionsIndex } from "@homearea/engine";
import { beforeAll, describe, expect, test } from "vitest";
import { geocoderFor, type PlaceResult } from "./geocode";

const DATA = process.env.HAH_DATA_URL;

interface Case {
  q: string;
  /** what the first result (or, with `any`, one of the first five) must match */
  expect: Partial<PlaceResult> | ((r: PlaceResult) => boolean);
  any?: boolean;
  /** roughly where it should land: [lng, lat], within `km` */
  near?: [number, number];
  km?: number;
}

const CASES: Record<string, Case[]> = {
  "us-sc": [
    // a home address OSM has no house numbers for (Census ranges place it)
    { q: "612 joan st, columbia, sc 29203", expect: { label: "612 Joan Street", kind: "address" }, near: [-81.0441, 34.0446], km: 0.3 },
    { q: "612 Joan St", expect: { label: "612 Joan Street" }, any: true },
    // a building's name, and Google's whole pasted address for it
    { q: "welsh humanities", expect: { label: "John R. Welsh Humanities Building" } },
    { q: "John R. Welsh Humanities Building, 1620 College St, Columbia, SC 29208", expect: { label: "John R. Welsh Humanities Building" } },
    { q: "1620 College St", expect: { label: "1620 College Street", kind: "address" } },
    { q: "usc", expect: { label: "University of South Carolina" } },
    { q: "university of south carolina", expect: { label: "University of South Carolina" } },
    { q: "riverbanks zoo", expect: { label: "Riverbanks Zoo" } },
    { q: "columbia", expect: { label: "Columbia", kind: "city" } },
    { q: "charleston", expect: { label: "Charleston", kind: "city" } },
    { q: "29401", expect: { label: "29401", kind: "postcode" } },
    { q: "main st columbia", expect: (r) => /Main Street/.test(r.label) && /Columbia/.test(r.detail), any: true },
    { q: "mcdonalds columbia", expect: (r) => r.label === "McDonald's", any: true },
    { q: "33.9988, -81.0245", expect: { kind: "point" }, near: [-81.0245, 33.9988], km: 0.05 },
    {
      q: "https://www.google.com/maps/place/Riverbanks+Zoo/@34.0093,-81.0736,17z/data=!3m1!4b1!4m6!3m5!1s0x0:0x0!8m2!3d34.00934!4d-81.07364",
      expect: { kind: "point" },
      near: [-81.07364, 34.00934],
      km: 0.05,
    },
    // 2026-12-03 (search-quality handoff): the home state first, counties, kinds, typos, links
    { q: "Georgetown, SC", expect: { label: "Georgetown" }, near: [-79.29, 33.37], km: 5 },
    { q: "Richland County", expect: { label: "Richland County", kind: "county" } },
    { q: "Ft Mill", expect: { label: "Fort Mill" }, near: [-80.945, 35.007], km: 5 },
    { q: "Shaw AFB", expect: { label: "Shaw Air Force Base" } },
    { q: "CAE airport", expect: (r) => /Columbia Metropolitan Airport/.test(r.label) },
    { q: "Collage St Columbia", expect: { label: "College Street" }, near: [-81.022, 33.9997], km: 1 },
    { q: "SC 29201", expect: { label: "29201", kind: "postcode" } },
    { q: "https://www.zillow.com/homedetails/1100-Gervais-St-Columbia-SC-29201/12345678_zpid/", expect: { label: "1100 Gervais Street" }, near: [-81.0332, 34.0003], km: 0.3 },
    { q: "34.00037, 81.03272", expect: { kind: "point" }, near: [-81.03272, 34.00037], km: 0.05 },
  ],
  gb: [
    { q: "PE1 1QL", expect: { kind: "postcode" } },
    { q: "edinburgh waverley", expect: { label: "Edinburgh Waverley" } },
    { q: "10 downing street", expect: (r) => /Downing Street/.test(r.label), any: true, near: [-0.1276, 51.5034], km: 1 },
    { q: "british museum", expect: { label: "British Museum" }, any: true },
    { q: "leeds", expect: { label: "Leeds", kind: "city" } },
    { q: "51.5007, -0.1246", expect: { kind: "point" }, near: [-0.1246, 51.5007], km: 0.05 },
    // 2026-12-03 (search-quality handoff)
    { q: "Wick, South Gloucestershire", expect: { label: "Wick" }, near: [-2.43, 51.45], km: 3 },
    { q: "TQ 30270 79641", expect: { kind: "point" }, near: [-0.1246, 51.5007], km: 0.05 },
    { q: "W1", expect: { label: "W1", kind: "postcode" }, near: [-0.14, 51.515], km: 2 },
    { q: "Caerdydd", expect: { label: "Cardiff" } },
    { q: "Picadilly Circus", expect: (r) => /Piccadilly Circus/.test(r.label), near: [-0.134, 51.51], km: 1 },
    { q: "Grantchester nr Cambridge", expect: { label: "Grantchester" } },
  ],
};

const km = (a: [number, number], b: [number, number]) =>
  Math.hypot((a[0] - b[0]) * 111.32 * Math.cos((a[1] * Math.PI) / 180), (a[1] - b[1]) * 110.57);

// read at load time (top-level await), so each region's cases are known when tests are collected
const index: RegionsIndex = DATA ? await (await fetch(`${DATA}/regions.json`, { cache: "no-store" })).json() : { regions: [] };

describe.skipIf(!DATA)(`real searches against ${DATA}`, () => {
  for (const entry of index.regions) {
    const cases = CASES[entry.id];
    if (!cases) continue;
    describe(entry.name, () => {
      const base = `${DATA}/${entry.path}`;
      let geo: ReturnType<typeof geocoderFor>;
      beforeAll(async () => {
        const manifest = (await (await fetch(`${base}/manifest.json`)).json()) as RegionManifest;
        geo = geocoderFor(manifest, base);
      });
      test.each(cases)("$q", async (c) => {
        const results = await geo.search(c.q);
        const pool = c.any ? results.slice(0, 5) : results.slice(0, 1);
        const ok = (r: PlaceResult) => (typeof c.expect === "function" ? c.expect(r) : Object.entries(c.expect).every(([k, v]) => r[k as keyof PlaceResult] === v));
        // with `any`, the right one must be among the first five (there are many Downing Streets)
        const hit = pool.find((r) => ok(r) && (!c.near || km(r.at, c.near) < (c.km ?? 1)));
        const got = results.slice(0, 5).map((r) => `${r.label} (${r.detail}) @ ${r.at.join(",")}`).join(" | ") || "nothing";
        expect(hit, `got: ${got}`).toBeDefined();
      });
    });
  }
  test.skipIf(index.regions.length > 0)("the data host lists regions", () => expect(index.regions.length).toBeGreaterThan(0));
});
