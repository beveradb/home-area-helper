/**
 * Arrive-by shortest paths: for every node, the time to travel from that node TO the target.
 * Runs on incoming-edge tiles, loading tiles as the frontier reaches them.
 */

import { MinHeap } from "./heap";
import { FOREIGN_BIT, SLOT_SHIFT, type TiledGraph } from "./roads";

export interface SourceNode {
  id: number; // graph node id (slot * 2^22 + local)
  seconds: number; // time from this node to the target (e.g. the short walk to the exact pin)
  /** for a ride to a station (ride.ts): the part of `seconds` that comes after the ride (the station, the train) */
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

export async function reverseDijkstra(
  g: TiledGraph,
  sources: SourceNode[],
  limitS: number,
  costs: CostModel = NEUTRAL_COSTS,
): Promise<ReachResult> {
  const dist: Float32Array[] = [];
  const ensureDist = () => {
    while (dist.length < g.tiles.length) dist.push(new Float32Array(g.tiles[dist.length].n).fill(Infinity));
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
    if (sec < dist[slot][local] && sec <= limitS) {
      dist[slot][local] = sec;
      heap.push(sec, s.id);
    }
  }

  // Relaxations into tiles not loaded yet: tileKey -> [(local index, seconds)].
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
      for (let e = t.inOffset[v], end = t.inOffset[v + 1]; e < end; e++) {
        const nd = f32(d + edgeSeconds(t.costDs[e], t.cls[e], costs));
        if (nd > limitS) continue;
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
              list.push(u, nd);
            }
            continue;
          }
          if (nd < dist[uSlot][u]) {
            dist[uSlot][u] = nd;
            heap.push(nd, uSlot * SLOT_SHIFT + u);
          }
        } else if (nd < ds[ref]) {
          ds[ref] = nd;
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
      for (let i = 0; i < list.length; i += 2) {
        const u = list[i];
        const nd = list[i + 1];
        if (nd < dist[uSlot][u]) {
          dist[uSlot][u] = nd;
          heap.push(nd, uSlot * SLOT_SHIFT + u);
        }
      }
    }
  }
  ensureDist();
  return { seconds: dist, settled };
}
