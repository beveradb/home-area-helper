/**
 * The road search for a ride to a station, which may be at most so long (`station.ts`).
 *
 * The ride comes on top of the time limit, which is the train's. So each junction gets the quickest
 * train it can ride to within the cap. An ordinary search keeps one time for each junction, and that
 * isn't enough: the quickest train may leave from a station with little ride left to come from further
 * out, while a slower one is round the corner. So each junction keeps every way that has either a
 * quicker train or a shorter ride than the others there.
 */

import { type CostModel, edgeSeconds, type SourceNode } from "./dijkstra";
import { MinHeap } from "./heap";
import { FOREIGN_BIT, SLOT_SHIFT, type TiledGraph } from "./roads";

export interface RideResult {
  /** seconds[slot][local]: the quickest train that can be ridden to from there, Infinity when none can */
  seconds: Float32Array[];
  /** left[slot][local]: how much longer the ride to that train's station could have been (seconds) */
  left: Float32Array[];
  /** the same for the station with the most ride left, so roads are drawn as far as any ride reaches, never at a quicker train than reaches that far */
  alt: { seconds: Float32Array[]; left: Float32Array[] };
  settled: number;
}

/** `sources` are the stations' own junctions: `baseS` is the train journey, `seconds` that and the walk from the junction to the station. */
export async function cappedRides(g: TiledGraph, sources: SourceNode[], costs: CostModel, capS: number): Promise<RideResult> {
  // a label is one way on from a junction; each junction's are a list, newest first
  const node: number[] = [];
  const train: number[] = [];
  const ride: number[] = [];
  const next: number[] = [];
  const alive: boolean[] = [];
  const first: Int32Array[] = [];
  const ensure = () => {
    while (first.length < g.tiles.length) first.push(new Int32Array(g.tiles[first.length].n).fill(-1));
  };
  ensure();
  const heap = new MinHeap();
  const add = (slot: number, v: number, b: number, r: number) => {
    if (r > capS) return;
    for (let l = first[slot][v]; l >= 0; l = next[l]) {
      if (!alive[l]) continue;
      if (train[l] <= b && ride[l] <= r) return; // one there is no worse either way
      if (b <= train[l] && r <= ride[l]) alive[l] = false;
    }
    const id = node.length;
    node.push(slot * SLOT_SHIFT + v);
    train.push(b);
    ride.push(r);
    next.push(first[slot][v]);
    alive.push(true);
    first[slot][v] = id;
    heap.push(r, id); // the shortest ride first
  };
  for (const s of sources) add(Math.floor(s.id / SLOT_SHIFT), s.id % SLOT_SHIFT, s.baseS ?? 0, s.seconds - (s.baseS ?? 0));

  // ways into tiles not loaded yet: tileKey -> [junction, train, ride, ...]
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
        const nt = train[l];
        const nr = ride[l] + edgeSeconds(t.costDs[e], t.cls[e], costs);
        if (nr > capS) continue;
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

  // the labels left at a junction are a Pareto front: the quickest train has the longest ride, and the
  // shortest ride the slowest train, so each of the two is one label
  const seconds = first.map((f) => new Float32Array(f.length).fill(Infinity));
  const left = first.map((f) => new Float32Array(f.length));
  const alt = { seconds: first.map((f) => new Float32Array(f.length).fill(Infinity)), left: first.map((f) => new Float32Array(f.length).fill(-1)) };
  for (let l = 0; l < node.length; l++) {
    if (!alive[l]) continue;
    const slot = Math.floor(node[l] / SLOT_SHIFT);
    const v = node[l] % SLOT_SHIFT;
    const spare = capS - ride[l];
    if (train[l] < seconds[slot][v]) {
      seconds[slot][v] = train[l];
      left[slot][v] = spare;
    }
    if (spare > alt.left[slot][v]) {
      alt.seconds[slot][v] = train[l];
      alt.left[slot][v] = spare;
    }
  }
  for (const a of alt.left) for (let i = 0; i < a.length; i++) if (a[i] < 0) a[i] = 0;
  return { seconds, left, alt, settled };
}
