/**
 * When a search finds nothing in the region on screen, the other regions are asked too, so
 * someone who opened Great Britain by habit and typed a building in Columbia is told it's in
 * South Carolina (and one in Raleigh, North Carolina). Each other region's manifest is fetched once, and only when needed.
 */

import type { LngLat } from "@homearea/engine";
import { bigCities, geocoderFor, type Geocoder, normalise, type PlaceResult } from "../geocode";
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

/** How many other regions are asked at once, and how many rounds at most. */
const ROUND = 8;
const ROUNDS = 3;

const centre = ([w, s, e, n]: [number, number, number, number]): LngLat => [(w + e) / 2, (s + n) / 2];

/**
 * The other regions the query names, if it names any: "…, South Carolina" or "… SC 29401" (a
 * state's letters count in capitals, or after a comma, so "in" and "or" in a sentence don't).
 */
export function namedRegions(others: RegionEntry[], query: string): RegionEntry[] {
  const q = query.toLowerCase();
  return others.filter((r) => {
    const abbr = r.id.includes("-") ? r.id.split("-")[1] : "";
    const esc = r.name.toLowerCase().replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    if (new RegExp(`(^|[^a-z])${esc}($|[^a-z])`).test(q)) return true;
    if (abbr.length !== 2) return false;
    return new RegExp(`(^|[\\s,])${abbr.toUpperCase()}($|[\\s,.])`).test(query) || new RegExp(`,\\s*${abbr}($|[\\s,.])`).test(q);
  });
}

/**
 * The order the other regions are asked in, in rounds of `ROUND`: first the ones the query
 * names, when it names any; then every other country (there are few), then this country's other
 * regions from the nearest out (a place that isn't here is most often just over the line).
 */
export function askRounds(regions: RegionEntry[], current: string | null, query: string, cityRegions: string[] = []): RegionEntry[][] {
  const away = regions.filter((r) => r.id !== current);
  const byName = namedRegions(away, query);
  // "Eiffel Tower, Paris" is in France: not Eiffelton Place, New Zealand, which answered first (2026-12-25)
  const named = [...byName, ...away.filter((r) => cityRegions.includes(r.id) && !byName.includes(r))].slice(0, ROUND);
  const others = regions.filter((r) => r.id !== current && !named.includes(r));
  const here = regions.find((r) => r.id === current);
  const country = (id: string) => id.split("-")[0];
  const from = here ? centre(here.bbox) : null;
  const far = (r: RegionEntry) => (from ? Math.hypot(centre(r.bbox)[0] - from[0], centre(r.bbox)[1] - from[1]) : 0);
  const abroad = others.filter((r) => !here || country(r.id) !== country(here.id) || !r.id.includes("-"));
  // a country split into many regions: one region each at first, so a round isn't all one country
  const firstOf = new Set<string>();
  const lead = abroad.filter((r) => !r.id.includes("-") || (!firstOf.has(country(r.id)) && !!firstOf.add(country(r.id))));
  const rest = others.filter((r) => !lead.includes(r)).sort((a, b) => far(a) - far(b));
  const ordered = [...lead, ...rest];
  const rounds: RegionEntry[][] = named.length ? [named] : [];
  const most = rounds.length + ROUNDS;
  for (let i = 0; i < ordered.length && rounds.length < most; i += ROUND) rounds.push(ordered.slice(i, i + ROUND));
  return rounds;
}

/**
 * Up to `limit` matches in each other region, for a query that found nothing here. With many
 * regions (every US state) not all are asked: see `askRounds`. It stops at the first round that
 * finds anything, or when `wanted` says the answer is no longer waited for.
 */
let cityNames: { words: string; people: number; region: string }[] | undefined;
/** The regions of the big cities a query names, the biggest city first ("Eiffel Tower, Paris": France). */
export async function regionsOfCities(query: string): Promise<string[]> {
  const q = ` ${normalise(query)} `;
  cityNames ??= (await bigCities()).map(([, , people, name, region]) => ({ words: ` ${normalise(name)} `, people, region })).sort((a, b) => b.people - a.people);
  return [...new Set(cityNames.filter((c) => q.includes(c.words)).map((c) => c.region))];
}

export async function searchElsewhere(regions: RegionEntry[], current: string | null, query: string, limit = 3, wanted: () => boolean = () => true): Promise<FoundElsewhere[]> {
  for (const round of askRounds(regions, current, query, await regionsOfCities(query))) {
    if (!wanted()) return [];
    const found = await Promise.all(
      round.map(async (region) => {
        const g = await geocoderOf(region);
        const results = g ? (await g.search(query).catch(() => [])).filter((r) => !r.note && !r.outside).slice(0, limit) : [];
        return { region, results };
      }),
    );
    const hits = found.filter((f) => f.results.length);
    if (hits.length) return hits;
  }
  return [];
}
