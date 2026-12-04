/**
 * When a search finds nothing in the region on screen, the other regions are asked too, so
 * someone who opened Great Britain by habit and typed a building in Columbia is told it's in
 * South Carolina (and one in Raleigh, North Carolina). Each other region's manifest is fetched once, and only when needed.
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

/**
 * How far inside a box a point is: 0 at the middle, 1 at an edge, along the axis it is closest
 * to an edge on.
 */
const offCentre = (at: LngLat, [w, s, e, n]: [number, number, number, number]) =>
  Math.max(Math.abs(at[0] - (w + e) / 2) / ((e - w) / 2 || 1), Math.abs(at[1] - (s + n) / 2) / ((n - s) / 2 || 1));

/**
 * The region whose box holds a point, other than `current`. Neighbouring regions overlap (each
 * US state reaches about 30 miles over its line, and the boxes are rectangles): the one the
 * point is deepest inside is the likelier home for it (Charlotte is North Carolina's, Columbia
 * South Carolina's).
 */
export function regionAt(regions: RegionEntry[], at: LngLat, current: string | null): RegionEntry | undefined {
  const holding = regions.filter((r) => r.id !== current && inBBox(at, r.bbox));
  return holding.sort((a, b) => offCentre(at, a.bbox) - offCentre(at, b.bbox))[0];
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
