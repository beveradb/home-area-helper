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

function nameOne(area: AreaInfo, rings: Position[][], places: NearPlace[]): string | null {
  const byRankThenNear = (a: NearPlace, b: NearPlace) =>
    b[4] - a[4] || haversineM([a[2], a[3]], area.centre) - haversineM([b[2], b[3]], area.centre);
  const inside = places.filter((p) => inPolygon([p[2], p[3]], rings)).sort(byRankThenNear);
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
      (places && nameOne(a, polygons[a.index] ?? [], places)) ?? (origin ? relativeName(a.centre, origin, imperial) : `Area ${k + 1}`);
    const n = (used.get(name) ?? 0) + 1;
    used.set(name, n);
    out[a.index] = n > 1 ? `${name} (${n})` : name;
  });
  return out;
}
