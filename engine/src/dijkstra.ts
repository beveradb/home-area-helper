/**
 * Arrive-by shortest paths: for every node, the time to travel from that node TO the target.
 * Runs on incoming-edge tiles, loading tiles as the frontier reaches them.
 */

import { MinHeap } from "./heap";
import { FOREIGN_BIT, SLOT_SHIFT, type TiledGraph } from "./roads";

export interface SourceNode {
  id: number; // graph node id (slot * 2^22 + local)
  seconds: number; // time from this node to the target (e.g. the short walk to the exact pin)
  /** with a ride cap: the part of `seconds` that comes after the ride (the train, the platform) */
  baseS?: number;
}

/** Per-class multipliers on free-flow edge time (index = class & 0x7f, urban flag separately). */
export interface CostModel {
  classFactor: number[];
  urbanFactor: number; // extra multiplier when class bit 0x80 (low speed limit) is set
}

export const NEUTRAL_COSTS: CostModel = { classFactor: new Array(16).fill(1), urbanFactor: 1 };

export function edgeSeconds(costDs: number, cls: number, cm: CostModel): number {
  const f = cm.classFactor[cls & 0x7f] ?? 1;
  return (costDs / 10) * f * (cls & 0x80 ? cm.urbanFactor : 1);
}

export interface ReachResult {
  /** seconds[slot][local], Infinity when unreached within the limit. */
  seconds: Float32Array[];
  settled: number;
}

/**
 * `capS`: the longest ride, where the sources are stations with journeys of their own after it.
 * Each node keeps the `baseS` of the source its best time came from. (A node whose best time is
 * over the cap but whose second best isn't is missed: it is on the edge of one station's ride.)
 */
export async function reverseDijkstra(
  g: TiledGraph,
  sources: SourceNode[],
  limitS: number,
  costs: CostModel = NEUTRAL_COSTS,
  capS?: number,
): Promise<ReachResult> {
  const dist: Float32Array[] = [];
  const base: Float32Array[] | null = capS === undefined ? null : [];
  const ensureDist = () => {
    while (dist.length < g.tiles.length) {
      const n = g.tiles[dist.length].n;
      dist.push(new Float32Array(n).fill(Infinity));
      base?.push(new Float32Array(n));
    }
  };
  ensureDist();
  const heap = new MinHeap();
  // Distances live in Float32Arrays; every value is rounded to float32 *before* it is
  // compared, stored or pushed, otherwise heap keys (float64) look "stale" against their own
  // stored (rounded-down) distance and the search silently stops.
  const f32 = Math.fround;
  for (const s of sources) {
    const slot = Math.floor(s.id / SLOT_SHIFT);
    const local = s.id % SLOT_SHIFT;
    const sec = f32(s.seconds);
    if (base && s.seconds - (s.baseS ?? 0) > capS!) continue;
    if (sec < dist[slot][local] && sec <= limitS) {
      dist[slot][local] = sec;
      if (base) base[slot][local] = s.baseS ?? 0;
      heap.push(sec, s.id);
    }
  }

  // Relaxations into tiles not loaded yet: tileKey -> [(local index, seconds, base)].
  let pending = new Map<number, number[]>();
  let settled = 0;

  for (;;) {
    while (heap.size > 0) {
      const d = heap.peekKey();
      const id = heap.pop();
      const slot = Math.floor(id / SLOT_SHIFT);
      const v = id % SLOT_SHIFT;
      if (d > dist[slot][v]) continue; // stale entry
      settled++;
      const t = g.tiles[slot];
      const ds = dist[slot];
      const b = base ? base[slot][v] : 0;
      const most = base ? Math.min(limitS, b + capS!) : limitS;
      for (let e = t.inOffset[v], end = t.inOffset[v + 1]; e < end; e++) {
        const nd = f32(d + edgeSeconds(t.costDs[e], t.cls[e], costs));
        if (nd > most) continue;
        const ref = t.srcRef[e];
        if (ref & FOREIGN_BIT) {
          const k = ref & ~FOREIGN_BIT;
          const key = t.foreignTile[k];
          const u = t.foreignIndex[k];
          const uSlot = g.slotOf(key);
          if (uSlot === undefined) {
            if (!g.isKnown(key)) {
              let list = pending.get(key);
              if (!list) pending.set(key, (list = []));
              list.push(u, nd, b);
            }
            continue;
          }
          if (nd < dist[uSlot][u]) {
            dist[uSlot][u] = nd;
            if (base) base[uSlot][u] = b;
            heap.push(nd, uSlot * SLOT_SHIFT + u);
          }
        } else if (nd < ds[ref]) {
          ds[ref] = nd;
          if (base) base[slot][ref] = b;
          heap.push(nd, slot * SLOT_SHIFT + ref);
        }
      }
    }
    if (pending.size === 0) break;
    // Load every tile the frontier touched, then continue as a label-correcting search
    // (nodes may improve after they were first settled; that's handled by re-pushing).
    const batch = pending;
    pending = new Map();
    await g.ensureTiles(batch.keys());
    ensureDist();
    for (const [key, list] of batch) {
      const uSlot = g.slotOf(key);
      if (uSlot === undefined) continue; // tile doesn't exist
      for (let i = 0; i < list.length; i += 3) {
        const u = list[i];
        const nd = list[i + 1];
        if (nd < dist[uSlot][u]) {
          dist[uSlot][u] = nd;
          if (base) base[uSlot][u] = list[i + 2];
          heap.push(nd, uSlot * SLOT_SHIFT + u);
        }
      }
    }
  }
  ensureDist();
  return { seconds: dist, settled };
}
