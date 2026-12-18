/**
 * The road search for a ride to a station, which may be at most so long (`station.ts`).
 *
 * An ordinary search keeps one time for each junction, the quickest. Here that isn't enough: the
 * quickest way from a junction may be a long drive to a fast station, with no ride left to come
 * from further out, while a slower station is round the corner. So each junction keeps every way
 * that is either quicker or a shorter ride than the others there.
 */

import { type CostModel, edgeSeconds, type SourceNode } from "./dijkstra";
import { MinHeap } from "./heap";
import { FOREIGN_BIT, SLOT_SHIFT, type TiledGraph } from "./roads";

export interface RideResult {
  /** seconds[slot][local]: the quickest whole journey, Infinity when there is none within the limits */
  seconds: Float32Array[];
  /** left[slot][local]: how much longer that journey's ride could have been (seconds) */
  left: Float32Array[];
  settled: number;
}

/** `sources` are the stations' own junctions: `baseS` is the journey after the ride, `seconds` with the walk from there to the station. */
export async function cappedRides(g: TiledGraph, sources: SourceNode[], limitS: number, costs: CostModel, capS: number): Promise<RideResult> {
  // a label is one way on from a junction; each junction's are a list, newest first
  const node: number[] = [];
  const total: number[] = [];
  const ride: number[] = [];
  const next: number[] = [];
  const alive: boolean[] = [];
  const first: Int32Array[] = [];
  const ensure = () => {
    while (first.length < g.tiles.length) first.push(new Int32Array(g.tiles[first.length].n).fill(-1));
  };
  ensure();
  const heap = new MinHeap();
  const add = (slot: number, v: number, t: number, r: number) => {
    if (t > limitS || r > capS) return;
    for (let l = first[slot][v]; l >= 0; l = next[l]) {
      if (!alive[l]) continue;
      if (total[l] <= t && ride[l] <= r) return; // one there is no worse either way
      if (t <= total[l] && r <= ride[l]) alive[l] = false;
    }
    const id = node.length;
    node.push(slot * SLOT_SHIFT + v);
    total.push(t);
    ride.push(r);
    next.push(first[slot][v]);
    alive.push(true);
    first[slot][v] = id;
    heap.push(t, id);
  };
  for (const s of sources) add(Math.floor(s.id / SLOT_SHIFT), s.id % SLOT_SHIFT, s.seconds, s.seconds - (s.baseS ?? 0));

  // ways into tiles not loaded yet: tileKey -> [junction, total, ride, ...]
  let pending = new Map<number, number[]>();
  let settled = 0;
  for (;;) {
    while (heap.size > 0) {
      const l = heap.pop();
      if (!alive[l]) continue;
      settled++;
      const slot = Math.floor(node[l] / SLOT_SHIFT);
      const v = node[l] % SLOT_SHIFT;
      const t = g.tiles[slot];
      for (let e = t.inOffset[v], end = t.inOffset[v + 1]; e < end; e++) {
        const s = edgeSeconds(t.costDs[e], t.cls[e], costs);
        const nt = total[l] + s;
        const nr = ride[l] + s;
        if (nt > limitS || nr > capS) continue;
        const ref = t.srcRef[e];
        if (!(ref & FOREIGN_BIT)) {
          add(slot, ref, nt, nr);
          continue;
        }
        const k = ref & ~FOREIGN_BIT;
        const key = t.foreignTile[k];
        const uSlot = g.slotOf(key);
        if (uSlot !== undefined) add(uSlot, t.foreignIndex[k], nt, nr);
        else if (!g.isKnown(key)) {
          let list = pending.get(key);
          if (!list) pending.set(key, (list = []));
          list.push(t.foreignIndex[k], nt, nr);
        }
      }
    }
    if (pending.size === 0) break;
    const batch = pending;
    pending = new Map();
    await g.ensureTiles(batch.keys());
    ensure();
    for (const [key, list] of batch) {
      const slot = g.slotOf(key);
      if (slot === undefined) continue; // the tile doesn't exist
      for (let i = 0; i < list.length; i += 3) add(slot, list[i], list[i + 1], list[i + 2]);
    }
  }
  ensure();

  const seconds = first.map((f) => new Float32Array(f.length).fill(Infinity));
  const left = first.map((f) => new Float32Array(f.length));
  for (let l = 0; l < node.length; l++) {
    if (!alive[l]) continue;
    const slot = Math.floor(node[l] / SLOT_SHIFT);
    const v = node[l] % SLOT_SHIFT;
    if (total[l] < seconds[slot][v]) {
      seconds[slot][v] = total[l];
      left[slot][v] = capS - ride[l];
    }
  }
  return { seconds, left, settled };
}
