/**
 * Names for result areas, from the places-by-cell gazetteer: "Headingley & Hyde Park" reads
 * better than "Area 3 of 11". Without that data (older builds), areas are described by where
 * they are relative to the search's first place.
 */

import { type AreaInfo, haversineM, type LngLat } from "@homearea/engine";
import type { Position } from "geojson";

export type NearPlace = [name: string, kind: string, lon: number, lat: number, rank: number];

export interface Origin {
  label: string;
  at: LngLat;
}

const BIG = new Set(["city", "town"]);
const NEAR_M = 3000;

function inRing(p: LngLat, ring: Position[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > p[1] !== yj > p[1] && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

export function inPolygon(p: LngLat, rings: Position[][]): boolean {
  return rings.length > 0 && inRing(p, rings[0]) && !rings.slice(1).some((h) => inRing(p, h));
}

const COMPASS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"];

/** "2 miles north of Leeds station", or "around Leeds station" when it's on top of it. */
export function relativeName(centre: LngLat, origin: Origin, imperial: boolean): string {
  const d = haversineM(origin.at, centre);
  if (d < 500) return `Around ${origin.label}`;
  const bearing = (Math.atan2((centre[0] - origin.at[0]) * Math.cos((centre[1] * Math.PI) / 180), centre[1] - origin.at[1]) * 180) / Math.PI;
  const dir = COMPASS[Math.round(((bearing + 360) % 360) / 45) % 8];
  const dist = imperial ? d / 1609.344 : d / 1000;
  const n = dist < 10 ? Math.max(0.5, Math.round(dist * 2) / 2) : Math.round(dist);
  const unit = imperial ? (n === 1 ? "mile" : "miles") : "km";
  return `${n} ${unit} ${dir} of ${origin.label}`;
}

/**
 * An area this big that takes in several towns is not one place: naming it after one of them
 * ("Holywood", 577 sq miles round Belfast) misleads. It is named after what it surrounds instead,
 * and its card lists the biggest towns in it (Andrew, 2026-12-13).
 */
export const HUGE_KM2 = 250;
/** a place this close to the search's place stands for it in "Around …" ("Belfast", not "Belfast City Hall") */
const STANDS_FOR_M = 5000;
/** a far bigger city this close is the name people know: "Around London", not "Around Greenwich" from Canary Wharf */
const CITY_M = 20_000;
const FAR_BIGGER = 5;
const CITY_PEOPLE = 100_000;
/** an area at least this big round a city whose middle is ruled out (or is the river) is "Around" that city */
const ROUND_CITY_KM2 = 60;

/** The towns and cities in an area, biggest first. */
function townsInside(rings: Position[][], places: NearPlace[]): NearPlace[] {
  return places.filter((p) => BIG.has(p[1]) && inPolygon([p[2], p[3]], rings)).sort((a, b) => b[4] - a[4]);
}

/** A huge area's name: around the search's place when the area surrounds it, else around its biggest town. */
function hugeName(area: AreaInfo, rings: Position[][], places: NearPlace[], origin: Origin | null): string | null {
  if (area.areaKm2 < HUGE_KM2) return null;
  const towns = townsInside(rings, places);
  if (towns.length < 2) return null;
  // the outer edge alone: the middle of town is often ruled out, and the area still surrounds it;
  // or, where a bay or a ruled-out centre opens to the outside, the area's middle is near the place
  const reach = (Math.sqrt(area.areaKm2) * 1000) / 2;
  if (origin && ((rings[0] && inPolygon(origin.at, [rings[0]])) || haversineM(origin.at, area.centre) < reach)) {
    let town: NearPlace | null = null;
    let best = STANDS_FOR_M;
    for (const p of places) {
      const d = haversineM([p[2], p[3]], origin.at);
      if (BIG.has(p[1]) && d < best) [town, best] = [p, d];
    }
    const city = townsInside(rings.slice(0, 1), places).find((p) => p[4] >= CITY_PEOPLE && haversineM([p[2], p[3]], origin.at) < CITY_M);
    if (city && (!town || city[4] >= FAR_BIGGER * town[4])) town = city;
    return `Around ${town ? town[0] : origin.label}`;
  }
  return `Around ${towns[0][0]}`;
}

/** For a huge area only: up to three of its biggest towns, leaving out the one it is named after. */
export function townsIn(areas: AreaInfo[], polygons: Position[][][], places: NearPlace[], names: Record<number, string>): Record<number, string[]> {
  const out: Record<number, string[]> = {};
  for (const a of areas) {
    const name = names[a.index];
    if (a.areaKm2 < HUGE_KM2 || !name?.startsWith("Around ")) continue;
    const towns = townsInside(polygons[a.index] ?? [], places)
      .map((p) => p[0])
      .filter((t) => `Around ${t}` !== name)
      .slice(0, 3);
    if (towns.length) out[a.index] = towns;
  }
  return out;
}

function nameOne(area: AreaInfo, rings: Position[][], places: NearPlace[], origin: Origin | null = null): string | null {
  const huge = hugeName(area, rings, places, origin);
  if (huge) return huge;
  const byRankThenNear = (a: NearPlace, b: NearPlace) =>
    b[4] - a[4] || haversineM([a[2], a[3]], area.centre) - haversineM([b[2], b[3]], area.centre);
  const inside = places.filter((p) => inPolygon([p[2], p[3]], rings)).sort(byRankThenNear);
  // the city it goes round, when its middle isn't in it: "Around Paris", not "15e Arrondissement"
  if (area.areaKm2 >= ROUND_CITY_KM2) {
    const city = townsInside(rings.slice(0, 1), places)[0];
    if (city && city[4] >= CITY_PEOPLE && !inside.includes(city) && city[4] >= FAR_BIGGER * (inside[0]?.[4] ?? 0)) return `Around ${city[0]}`;
  }
  if (inside.length) {
    const [first, second] = inside;
    // a town or city inside the area names it alone; otherwise the two leading places do
    // (a second place only joins the name when it's as prominent as the first)
    if (BIG.has(first[1]) || !second || second[4] < first[4]) return first[0];
    return `${first[0]} & ${second[0]}`;
  }
  let best: NearPlace | null = null;
  let bestD = NEAR_M;
  for (const p of places) {
    const d = haversineM([p[2], p[3]], area.centre);
    if (d < bestD) {
      best = p;
      bestD = d;
    }
  }
  return best ? `Near ${best[0]}` : null;
}

/**
 * A name per area, keyed by the area's index into the result. Repeats are told apart by
 * number ("Near Yaxley (2)").
 */
export function nameAreas(
  areas: AreaInfo[],
  polygons: Position[][][],
  places: NearPlace[] | null,
  origin: Origin | null,
  imperial = true,
): Record<number, string> {
  const out: Record<number, string> = {};
  const used = new Map<string, number>();
  areas.forEach((a, k) => {
    const name =
      (places && nameOne(a, polygons[a.index] ?? [], places, origin)) ?? (origin ? relativeName(a.centre, origin, imperial) : `Area ${k + 1}`);
    const n = (used.get(name) ?? 0) + 1;
    used.set(name, n);
    out[a.index] = n > 1 ? `${name} (${n})` : name;
  });
  return out;
}
