/**
 * The region pages' facts (src/seo/regions.json) against the data as published: a region whose
 * homes sources, ways of travelling or name have changed since the snapshot fails here, nightly
 * (.github/workflows/live-checks.yml). Fix: `cd app && npm run region-snapshot`, then a PR.
 * Skipped unless HAH_DATA_URL is set:
 *
 *   HAH_DATA_URL=https://data.homearea.info npx vitest run src/seo/regions.live.test.ts
 */
import type { RegionManifest } from "@homearea/engine";
import { describe, expect, test } from "vitest";
import { factsOf, type RegionFacts } from "./about";
import snapshot from "./regions.json";

const DATA = process.env.HAH_DATA_URL;

describe.skipIf(!DATA)("region pages' facts match the published data", () => {
  test("every published region, as its page describes it", async () => {
    const { regions } = (await (await fetch(`${DATA}/regions.json`)).json()) as { regions: { id: string; path: string }[] };
    const live: Record<string, RegionFacts> = {};
    for (const r of regions) live[r.id] = factsOf((await (await fetch(`${DATA}/${r.path}/manifest.json`)).json()) as RegionManifest);
    expect(live).toEqual(snapshot);
  }, 120_000);
});
