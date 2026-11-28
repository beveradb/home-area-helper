/** Vectorise boolean grid masks into GeoJSON MultiPolygons (holes kept, slivers dropped). */

import { contours } from "d3-contour";
import type { MultiPolygon, Position } from "geojson";
import type { Grid } from "./grid";
import { simplifyRing } from "./simplify";

export const DEFAULT_MIN_AREA_M2 = 20_000; // 2 hectares

/** Signed area of a ring (shoelace; positive = counter-clockwise with y up). */
export function ringArea(ring: Position[]): number {
  let a = 0;
  for (let i = 0, n = ring.length; i < n; i++) {
    const [x1, y1] = ring[i];
    const [x2, y2] = ring[(i + 1) % n];
    a += x1 * y2 - x2 * y1;
  }
  return a / 2;
}

/** A polygon in local metres: rings[0] outer (CCW), the rest holes (CW). */
export type PolygonM = Position[][];

export interface ContourOptions {
  minAreaM2?: number;
  /** Douglas-Peucker tolerance in metres (default: half a cell) */
  simplifyM?: number;
}

/** Mask (1 = inside) to polygons in local metres, outer rings CCW, holes CW. */
export function maskToPolygonsM(mask: Uint8Array, grid: Grid, opts: ContourOptions = {}): PolygonM[] {
  const minArea = opts.minAreaM2 ?? DEFAULT_MIN_AREA_M2;
  const tol = opts.simplifyM ?? grid.cellM * 0.5;
  // d3-contour reads values row-major with row 0 first; our row 0 is the south edge, so
  // its "y" is our row index and coordinates map straight to metres.
  const values = new Float64Array(mask.length);
  for (let i = 0; i < mask.length; i++) values[i] = mask[i];
  const [mp] = contours().size([grid.w, grid.h]).thresholds([0.5])(Array.from(values));
  const out: PolygonM[] = [];
  for (const poly of mp.coordinates) {
    const rings = poly.map((ring) => ring.map(([i, j]) => [grid.x0 + i * grid.cellM, grid.y0 + j * grid.cellM] as Position));
    const outer = orient(rings[0], true);
    if (Math.abs(ringArea(outer)) < minArea) continue;
    const holes = rings
      .slice(1)
      .map((h) => orient(h, false))
      .filter((h) => Math.abs(ringArea(h)) >= minArea);
    const outerS = simplifyRing(outer, tol);
    if (outerS.length < 4) continue;
    const holesS = holes.map((h) => simplifyRing(h, tol)).filter((h) => h.length >= 4);
    out.push([outerS, ...holesS]);
  }
  return out;
}

function orient(ring: Position[], ccw: boolean): Position[] {
  const isCcw = ringArea(ring) > 0;
  return isCcw === ccw ? ring : [...ring].reverse();
}

export function polygonsToLngLat(polys: PolygonM[], grid: Grid): MultiPolygon {
  const r6 = (v: number) => Math.round(v * 1e6) / 1e6;
  return {
    type: "MultiPolygon",
    coordinates: polys.map((p) =>
      p.map((ring) =>
        ring.map(([x, y]) => {
          const [lon, lat] = grid.proj.toLngLat(x, y);
          return [r6(lon), r6(lat)];
        }),
      ),
    ),
  };
}

export function contourMask(mask: Uint8Array, grid: Grid, opts: ContourOptions = {}): MultiPolygon {
  return polygonsToLngLat(maskToPolygonsM(mask, grid, opts), grid);
}

export function polygonAreaM2(p: PolygonM): number {
  return p.reduce((acc, ring, i) => acc + (i === 0 ? 1 : -1) * Math.abs(ringArea(ring)), 0);
}
