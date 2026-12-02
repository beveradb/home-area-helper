/**
 * When a search finds nothing in the region on screen, the other regions are asked too, so
 * someone who opened Great Britain by habit and typed a building in Columbia is told it's in
 * South Carolina. Each other region's manifest is fetched once, and only when needed.
 */

import type { LngLat } from "@homearea/engine";
import { geocoderFor, type Geocoder, type PlaceResult } from "../geocode";
import { inBBox } from "../coords";
import { loadManifest, type RegionEntry } from "./region";

export interface FoundElsewhere {
  region: RegionEntry;
  results: PlaceResult[];
}

const geocoders = new Map<string, Promise<Geocoder | null>>();

function geocoderOf(entry: RegionEntry): Promise<Geocoder | null> {
  const key = `${entry.id}@${entry.version}`;
  let g = geocoders.get(key);
  if (!g) {
    g = loadManifest(entry)
      .then(({ manifest, base }) => geocoderFor(manifest, base))
      .catch(() => {
        geocoders.delete(key); // try again next time
        return null;
      });
    geocoders.set(key, g);
  }
  return g;
}

/** The region whose box holds a point, other than `current`. */
export function regionAt(regions: RegionEntry[], at: LngLat, current: string | null): RegionEntry | undefined {
  return regions.find((r) => r.id !== current && inBBox(at, r.bbox));
}

/** Up to `limit` matches in each other region, for a query that found nothing here. */
export async function searchElsewhere(regions: RegionEntry[], current: string | null, query: string, limit = 3): Promise<FoundElsewhere[]> {
  const others = regions.filter((r) => r.id !== current);
  const found = await Promise.all(
    others.map(async (region) => {
      const g = await geocoderOf(region);
      const results = g ? (await g.search(query).catch(() => [])).filter((r) => !r.note && !r.outside).slice(0, limit) : [];
      return { region, results };
    }),
  );
  return found.filter((f) => f.results.length);
}
