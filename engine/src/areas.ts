/**
 * Per-area facts for a result: each separate polygon of the answer is an "area" the app can
 * name, describe and link to. Cells are labelled by polygon, then read against the travel-time
 * and walkability rasters.
 */

import { type PolygonM, polygonAreaM2 } from "./contour";
import type { LngLat } from "./geo";
import type { Grid } from "./grid";
import type { Mode } from "./manifest";
import { fillEvenOdd } from "./zones";

export interface AreaMinutes {
  /** index into the query's targets */
  target: number;
  mode: Mode;
  /** shortest journey from anywhere in the area, in whole minutes */
  minutes: number;
}

export interface AreaInfo {
  /** index into `result.coordinates` */
  index: number;
  areaKm2: number;
  /** a point inside the area, near its middle (for labels and naming) */
  centre: LngLat;
  /** quickest way to each target from this area (one entry per target that has travel modes) */
  minutes: AreaMinutes[];
}

/** Travel seconds to one target by one mode, on that target's grid. */
export interface TimeRaster {
  target: number;
  mode: Mode;
  grid: Grid;
  secs: Float32Array;
  limitS: number;
}

/** Cell -> polygon index (-1 outside every polygon). */
export function labelAreas(polys: PolygonM[], grid: Grid): Int32Array {
  const labels = new Int32Array(grid.size).fill(-1);
  polys.forEach((p, i) => {
    const rings = p.map((ring) => ring.map(([x, y]) => [(x - grid.x0) / grid.cellM, (y - grid.y0) / grid.cellM] as [number, number]));
    fillEvenOdd(rings, grid.w, grid.h, labels, i);
  });
  return labels;
}

/** The labelled cell closest to each area's centroid: always inside the area, holes included. */
function centres(labels: Int32Array, grid: Grid, n: number): (LngLat | null)[] {
  const sx = new Float64Array(n);
  const sy = new Float64Array(n);
  const count = new Uint32Array(n);
  for (let c = 0; c < labels.length; c++) {
    const a = labels[c];
    if (a < 0) continue;
    sx[a] += c % grid.w;
    sy[a] += Math.floor(c / grid.w);
    count[a]++;
  }
  const best = new Int32Array(n).fill(-1);
  const bestD = new Float64Array(n).fill(Infinity);
  for (let c = 0; c < labels.length; c++) {
    const a = labels[c];
    if (a < 0) continue;
    const d = (c % grid.w - sx[a] / count[a]) ** 2 + (Math.floor(c / grid.w) - sy[a] / count[a]) ** 2;
    if (d < bestD[a]) {
      bestD[a] = d;
      best[a] = c;
    }
  }
  return Array.from(best, (c) => (c >= 0 ? grid.cellCenter(c) : null));
}

/**
 * Shortest time per area for one raster. On a big grid that isn't the raster's own, cells are
 * sampled; an area small enough to fall between samples has every one of its cells read.
 */
function minSeconds(labels: Int32Array, grid: Grid, n: number, t: TimeRaster): Float32Array {
  const out = new Float32Array(n).fill(Infinity);
  const same = t.grid === grid;
  const stride = same ? 1 : Math.max(1, Math.round(Math.sqrt(grid.size / 250_000)));
  const sampled = new Uint8Array(n);
  const read = (c: number, a: number) => {
    let tc = c;
    if (!same) {
      const [x, y] = t.grid.proj.toXY(grid.cellCenter(c));
      tc = t.grid.cellAt(x, y);
      if (tc < 0) return;
    }
    const s = t.secs[tc];
    if (s < out[a]) out[a] = s;
  };
  for (let j = 0; j < grid.h; j += stride)
    for (let i = 0; i < grid.w; i += stride) {
      const c = j * grid.w + i;
      const a = labels[c];
      if (a < 0) continue;
      sampled[a] = 1;
      read(c, a);
    }
  if (stride > 1 && sampled.some((v) => !v))
    for (let c = 0; c < labels.length; c++) {
      const a = labels[c];
      if (a >= 0 && !sampled[a]) read(c, a);
    }
  return out;
}

export function describeAreas(polys: PolygonM[], grid: Grid, labels: Int32Array, times: TimeRaster[]): AreaInfo[] {
  const n = polys.length;
  const mid = centres(labels, grid, n);
  const mins = times.map((t) => minSeconds(labels, grid, n, t));
  const targets = [...new Set(times.map((t) => t.target))];
  const areas: AreaInfo[] = polys.map((p, index) => {
    const minutes: AreaMinutes[] = [];
    for (const target of targets) {
      let best: AreaMinutes | null = null;
      times.forEach((t, k) => {
        const s = mins[k][index];
        if (t.target !== target || !(s <= t.limitS)) return;
        const m = Math.max(1, Math.ceil(s / 60));
        if (!best || m < best.minutes) best = { target, mode: t.mode, minutes: m };
      });
      if (best) minutes.push(best);
    }
    const [x, y] = p[0][0];
    return { index, areaKm2: polygonAreaM2(p) / 1e6, centre: mid[index] ?? grid.proj.toLngLat(x, y), minutes };
  });
  return areas.sort((a, b) => b.areaKm2 - a.areaKm2);
}

/**
 * Mean walkability per area from band lower bounds (10..90; 0 = under 10 or no data), taking
 * each band's midpoint. Null where an area has no scored cells.
 */
export function meanWalkability(labels: Int32Array, bands: Uint8Array, n: number, step: number): (number | null)[] {
  const sum = new Float64Array(n);
  const count = new Uint32Array(n);
  for (let c = 0; c < labels.length; c++) {
    const a = labels[c];
    if (a < 0) continue;
    sum[a] += Math.min(100, bands[c] + step / 2);
    count[a]++;
  }
  return Array.from(sum, (s, a) => (count[a] ? Math.round(s / count[a]) : null));
}
