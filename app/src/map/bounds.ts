/** What of an answer the map should keep in view. */

import type { LngLat, QueryResult } from "@homearea/engine";
import { inRing } from "../cities/filter";

export type Box = [west: number, south: number, east: number, north: number];

/**
 * The answer (or what stands in for it) and the pins. A search limited to one place leaves out the
 * pins outside it: the one it travels to may be an hour away, and would make the answer a speck.
 * With no answer there, the limit itself is shown.
 */
export function resultBox(result: QueryResult | null): Box | null {
  if (!result) return null;
  const pts: LngLat[] = [];
  const add = (g: GeoJSON.MultiPolygon) => g.coordinates.forEach((p) => p[0].forEach((c) => pts.push(c as LngLat)));
  const limit = result.extent;
  if (result.result.coordinates.length) add(result.result);
  else if (limit) add(limit);
  else result.targets.forEach((t) => Object.values(t.modes).forEach((g) => g && add(g)));
  const within = (at: LngLat) => !limit || limit.coordinates.some((p) => inRing(at, p[0] as [number, number][]));
  result.targets.forEach((t) => within(t.at) && pts.push(t.at));
  if (!pts.length) return null;
  const box: Box = [Infinity, Infinity, -Infinity, -Infinity];
  for (const [x, y] of pts) {
    box[0] = Math.min(box[0], x);
    box[1] = Math.min(box[1], y);
    box[2] = Math.max(box[2], x);
    box[3] = Math.max(box[3], y);
  }
  return box;
}

/** The furthest out a map this size can go (MapLibre's zoom) while it shows nothing outside `box`. */
export function leastZoom([w, s, e, n]: Box, width: number, height: number): number {
  const TILE = 512;
  const y = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) / (2 * Math.PI);
  return Math.max(Math.log2(width / (((e - w) / 360) * TILE)), Math.log2(height / ((y(n) - y(s)) * TILE)));
}
