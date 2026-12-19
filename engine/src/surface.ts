/**
 * Travel-time surfaces for road modes: seconds to reach the target from every grid cell.
 *
 * 1. Snap the target to nearby graph nodes and run the arrive-by search (dijkstra.ts).
 * 2. Rasterise on-network times: graph nodes plus samples along edges (so homes along a long
 *    rural road count, not just junctions). Motorways and slip roads are skipped for driving:
 *    you can't stop there and walk to a house.
 * 3. Spread on foot from the network (chamfer distance transform), capped per mode.
 */

import type { DataSource } from "./data";
import { type CostModel, edgeSeconds, reverseDijkstra, type SourceNode, type ReachResult } from "./dijkstra";
import { LocalProjection, type LngLat, haversineM, lonLatToTile, tileKey } from "./geo";
import { type BBoxM, emptyBBox, extendBBox, type Grid } from "./grid";
import { FOREIGN_BIT, type RoadMode, SLOT_SHIFT, TiledGraph } from "./roads";

export const WALK_MS = 1.34;

export interface RoadModeMeta {
  z: number;
  maxSpeedMs: number;
}
export type RoadsMeta = Record<RoadMode, RoadModeMeta>;

export interface ModeTuning {
  costs: CostModel;
  /** Max time spent walking off the network at either end (seconds). */
  offNetworkCapS: number;
  /** Graph nodes within this distance of the target all become sources. */
  snapRadiusM: number;
  /** Morphological closing radius for the mode's area (fills gaps between nearby roads). */
  closeRadiusM: number;
  /** Enclosed unreachable pockets smaller than this are filled (square metres). */
  fillHolesM2: number;
  /** Fixed overhead per journey, e.g. getting to the car and parking at the target (seconds). */
  overheadS: number;
}

const ones = () => new Array(16).fill(1);
export const DEFAULT_TUNING: Record<RoadMode, ModeTuning> = {
  walk: { costs: { classFactor: ones(), urbanFactor: 1 }, offNetworkCapS: 240, snapRadiusM: 120, closeRadiusM: 60, fillHolesM2: 20_000, overheadS: 0 },
  cycle: { costs: { classFactor: ones(), urbanFactor: 1 }, offNetworkCapS: 180, snapRadiusM: 120, closeRadiusM: 150, fillHolesM2: 100_000, overheadS: 0 },
  drive: { costs: { classFactor: ones(), urbanFactor: 1 }, offNetworkCapS: 120, snapRadiusM: 150, closeRadiusM: 400, fillHolesM2: 1_000_000, overheadS: 0 },
};

const NO_PARK = new Set([0, 9]); // motorway, link roads
export const MAX_SNAP_M = 2000;

export class NoNetworkNearby extends Error {
  constructor(readonly mode: RoadMode, readonly at: LngLat) {
    super(`No ${mode === "walk" ? "walkable" : mode === "cycle" ? "cyclable" : "drivable"} roads within ${MAX_SNAP_M / 1000} km of this point`);
    this.name = "NoNetworkNearby";
  }
}

export interface Reach {
  mode: RoadMode;
  target: LngLat;
  limitS: number;
  graph: TiledGraph;
  seconds: Float32Array[];
  /** a ride to a station: how much longer each junction's ride could have been, so roads stop where it must */
  left?: Float32Array[];
  /** a ride to a station: a street's time is its train's, so it doesn't grow along the roads or on foot from them */
  flat?: boolean;
  /** a ride to a station: the station with the most ride left, at its own train (`ride.ts`) */
  alt?: { seconds: Float32Array[]; left: Float32Array[] };
  tuning: ModeTuning;
  /** Bounding box of everything reachable, in metres around the target (includes walking cap). */
  bbox: BBoxM;
  settled: number;
}

function parkable(mode: RoadMode, cls: number): boolean {
  return mode !== "drive" || !NO_PARK.has(cls & 0x7f);
}

export const SNAP_NEAREST = 6;

/**
 * Graph nodes to start from: every usable node within snapRadiusM, plus the few nearest usable
 * nodes within 2 km (so a pin on a one-way exit road or inside a station still connects).
 */
export async function snapToGraph(g: TiledGraph, at: LngLat, tuning: ModeTuning): Promise<SourceNode[]> {
  const c = lonLatToTile(at[0], at[1], g.z);
  const keys: number[] = [];
  for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) keys.push(tileKey(c.x + dx, c.y + dy));
  await g.ensureTiles(keys);
  const candidates: { src: SourceNode; d: number }[] = [];
  for (let s = 0; s < g.tiles.length; s++) {
    const t = g.tiles[s];
    for (let i = 0; i < t.n; i++) {
      if (!(t.flags[i] & 1)) continue;
      const d = haversineM(at, [t.lonE6[i] / 1e6, t.latE6[i] / 1e6]);
      if (d > MAX_SNAP_M) continue;
      candidates.push({ src: { id: s * SLOT_SHIFT + i, seconds: d / WALK_MS + tuning.overheadS }, d });
    }
  }
  if (!candidates.length) throw new NoNetworkNearby(g.mode as RoadMode, at);
  candidates.sort((a, b) => a.d - b.d);
  return candidates.filter((c, k) => k < SNAP_NEAREST || c.d <= tuning.snapRadiusM).map((c) => c.src);
}

export async function computeReach(
  ds: DataSource,
  meta: RoadsMeta,
  mode: RoadMode,
  target: LngLat,
  limitS: number,
  tuning: ModeTuning = DEFAULT_TUNING[mode],
): Promise<Reach> {
  const g = new TiledGraph(ds, mode, meta[mode].z);
  const sources = await snapToGraph(g, target, tuning);
  const res = await reverseDijkstra(g, sources, limitS, tuning.costs);
  return reachFrom(g, res, mode, target, limitS, tuning);
}

/** A finished search as a reach around `target`, with the box everything reached lies in. */
export function reachFrom(g: TiledGraph, res: ReachResult, mode: RoadMode, target: LngLat, limitS: number, tuning: ModeTuning): Reach {
  const proj = new LocalProjection(target);
  const bbox = emptyBBox();
  extendBBox(bbox, 0, 0);
  for (let s = 0; s < g.tiles.length; s++) {
    const t = g.tiles[s];
    const sec = res.seconds[s];
    for (let i = 0; i < t.n; i++) {
      if (sec[i] > limitS) continue;
      const [x, y] = proj.toXY([t.lonE6[i] / 1e6, t.latE6[i] / 1e6]);
      extendBBox(bbox, x, y);
    }
  }
  const pad = Math.min(tuning.offNetworkCapS, limitS) * WALK_MS;
  bbox.minX -= pad;
  bbox.minY -= pad;
  bbox.maxX += pad;
  bbox.maxY += pad;
  return { mode, target, limitS, graph: g, seconds: res.seconds, tuning, bbox, settled: res.settled };
}

/**
 * Write a reach onto `grid` as seconds-to-target (Float32, Infinity = unreachable). `limitS`
 * may be lower than the limit the reach was computed with, so one search serves smaller limits.
 */
export function rasterizeReach(reach: Reach, grid: Grid, limitS: number = reach.limitS): Float32Array {
  if (limitS > reach.limitS) throw new Error("rasterizeReach: limit exceeds the computed reach");
  const out = new Float32Array(grid.size).fill(Infinity);
  const { graph: g, mode } = reach;
  const proj = grid.proj;
  const step = grid.cellM * 0.7;
  const put = (x: number, y: number, t: number) => {
    const c = grid.cellAt(x, y);
    if (c >= 0 && t < out[c]) out[c] = t;
  };
  const draw = (seconds: Float32Array[], left: Float32Array[] | undefined) => {
    for (let s = 0; s < g.tiles.length; s++) {
      const t = g.tiles[s];
      const sec = seconds[s];
      for (let v = 0; v < t.n; v++) {
        const tv = sec[v];
        if (tv > limitS) continue;
        const spare = left ? left[s][v] : Infinity;
        const vLL: LngLat = [t.lonE6[v] / 1e6, t.latE6[v] / 1e6];
        const [vx, vy] = proj.toXY(vLL);
        if (t.flags[v] & 1) put(vx, vy, tv);
        for (let e = t.inOffset[v], end = t.inOffset[v + 1]; e < end; e++) {
          if (!parkable(mode, t.cls[e])) continue;
          const ref = t.srcRef[e];
          let ut, ui;
          if (ref & FOREIGN_BIT) {
            const k = ref & ~FOREIGN_BIT;
            const slot = g.slotOf(t.foreignTile[k]);
            if (slot === undefined) continue;
            ut = g.tiles[slot];
            ui = t.foreignIndex[k];
          } else {
            ut = t;
            ui = ref;
          }
          const [ux, uy] = proj.toXY([ut.lonE6[ui] / 1e6, ut.latE6[ui] / 1e6]);
          const c = edgeSeconds(t.costDs[e], t.cls[e], reach.tuning.costs);
          const len = Math.hypot(ux - vx, uy - vy);
          const n = Math.ceil(len / step);
          // point at fraction f from u towards v: time = tv + c * (1 - f)
          for (let k = 1; k < n; k++) {
            const f = k / n;
            const tp = reach.flat ? tv : tv + c * (1 - f);
            if (tp > limitS || c * (1 - f) > spare) continue;
            put(ux + (vx - ux) * f, uy + (vy - uy) * f, tp);
          }
        }
      }
    }
  };
  draw(reach.seconds, reach.left);
  // a ride to a station: as far as any of them reaches, at that one's train
  if (reach.alt) draw(reach.alt.seconds, reach.alt.left);
  spreadOnFoot(out, grid, Math.min(reach.tuning.offNetworkCapS, limitS), limitS, WALK_MS, !reach.flat);
  return out;
}

/**
 * Let travellers walk up to `capS` seconds from the network, never exceeding `limitS` in
 * total, at `speedMs` as the crow flies. Two-pass 8-neighbour chamfer transform carrying the off-network time used.
 * `counted`: the walk adds to the time (not after a ride to a station, which comes on top).
 */
export function spreadOnFoot(t: Float32Array, grid: Grid, capS: number, limitS: number, speedMs: number = WALK_MS, counted = true): void {
  const { w, h } = grid;
  const off = new Float32Array(t.length);
  const orth = grid.cellM / speedMs;
  const diag = orth * Math.SQRT2;
  const relax = (c: number, nb: number, stepS: number) => {
    const cand = counted ? t[nb] + stepS : t[nb];
    if (cand < t[c] && cand <= limitS) {
      const o = off[nb] + stepS;
      if (o <= capS) {
        t[c] = cand;
        off[c] = o;
      }
    }
  };
  for (let j = 0; j < h; j++) {
    for (let i = 0; i < w; i++) {
      const c = j * w + i;
      if (i > 0) relax(c, c - 1, orth);
      if (j > 0) {
        relax(c, c - w, orth);
        if (i > 0) relax(c, c - w - 1, diag);
        if (i < w - 1) relax(c, c - w + 1, diag);
      }
    }
  }
  for (let j = h - 1; j >= 0; j--) {
    for (let i = w - 1; i >= 0; i--) {
      const c = j * w + i;
      if (i < w - 1) relax(c, c + 1, orth);
      if (j < h - 1) {
        relax(c, c + w, orth);
        if (i < w - 1) relax(c, c + w + 1, diag);
        if (i > 0) relax(c, c + w - 1, diag);
      }
    }
  }
}
