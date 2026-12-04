/**
 * When a search finds nothing in the region on screen, the other regions are asked too, so
 * someone who opened Great Britain by habit and typed a building in Columbia is told it's in
 * South Carolina (and one in Raleigh, North Carolina). Each other region's manifest is fetched once, and only when needed.
 */

import type { LngLat } from "@homearea/engine";
import { geocoderFor, type Geocoder, type PlaceResult } from "../geocode";
import { REGIONS } from "../config";
import { inRegion, inRing } from "../coords";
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
 * The region a point belongs to, other than `current`. Neighbouring regions overlap (each US
 * state's data reaches about 30 miles over its line, and the boxes are rectangles), so:
 *
 * 1. a region whose home outline (`REGIONS[id].home`, the state itself) holds the point wins:
 *    Greenville is South Carolina's, Charlotte North Carolina's, whatever the boxes say;
 * 2. otherwise, the regions with data there (`inRegion`: the box, and the area when the
 *    regions list gives one): Augusta is in South Carolina's margin, Knoxville in North Carolina's.
 *
 * Where several qualify (the outlines overlap in a sliver along a state line; margins overlap in
 * a third state), the one whose box the point is deepest inside. A region with no outline (Great
 * Britain) is only ever found by the second rule.
 */
export function regionAt(regions: RegionEntry[], at: LngLat, current: string | null): RegionEntry | undefined {
  const others = regions.filter((r) => r.id !== current);
  const deepest = (among: RegionEntry[]) => [...among].sort((a, b) => offCentre(at, a.bbox) - offCentre(at, b.bbox))[0];
  const home = others.filter((r) => {
    const outline = REGIONS[r.id]?.home;
    return !!outline && inRing(at, outline);
  });
  return deepest(home.length ? home : others.filter((r) => inRegion(at, r)));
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
