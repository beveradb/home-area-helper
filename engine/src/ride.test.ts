import { describe, expect, test } from "vitest";
import { NEUTRAL_COSTS } from "./dijkstra";
import { cappedRides } from "./ride";
import type { TiledGraph } from "./roads";

/** A road network in one tile: `edges` are [from, to, seconds], driven both ways. */
function network(n: number, edges: [number, number, number][]): TiledGraph {
  const into: [number, number][][] = Array.from({ length: n }, () => []);
  for (const [a, b, s] of edges) {
    into[b].push([a, s]);
    into[a].push([b, s]);
  }
  const inOffset = new Uint32Array(n + 1);
  into.forEach((l, i) => (inOffset[i + 1] = inOffset[i] + l.length));
  const flat = into.flat();
  const tile = { n, inOffset, srcRef: Uint32Array.from(flat.map(([a]) => a)), costDs: Uint32Array.from(flat.map(([, s]) => s * 10)), cls: new Uint8Array(flat.length) };
  return { tiles: [tile], slotOf: () => undefined, isKnown: () => true, ensureTiles: async () => undefined } as unknown as TiledGraph;
}
const road = (n: number, s: number): [number, number, number][] => Array.from({ length: n - 1 }, (_, i) => [i, i + 1, s]);

describe("a ride to the station, at most so long", () => {
  test("drivers to a slower local station aren't blocked by a faster one further off", async () => {
    // a road of junctions 100 s apart: a fast train from 0, a slower one from 4. Junction 5 is
    // quickest by the first, 500 s away; 6 is past that one's reach, and 200 s from the second
    const g = network(9, road(9, 100));
    const r = await cappedRides(g, [{ id: 0, seconds: 600, baseS: 600 }, { id: 4, seconds: 1100, baseS: 1100 }], 9999, NEUTRAL_COSTS, 500);
    expect([...r.seconds[0]]).toEqual([600, 700, 800, 900, 1000, 1100, 1300, 1400, 1500]);
    // how much longer each could have gone on riding, for the roads between junctions
    expect([...r.left[0]].slice(4, 7)).toEqual([100, 0, 300]);
  });

  test("matches every station searched alone, on random networks", async () => {
    let x = 7;
    const rnd = (n: number) => (x = (x * 48271) % 2147483647) % n;
    let rescued = 0;
    for (let round = 0; round < 60; round++) {
      const n = 25;
      const edges: [number, number, number][] = [...road(n, 60)].map(([a, b]) => [a, b, 20 + rnd(200)]);
      for (let i = 0; i < 18; i++) edges.push([rnd(n), rnd(n), 20 + rnd(300)]);
      const stations = Array.from({ length: 4 }, () => ({ id: rnd(n), baseS: 300 + rnd(900) }));
      const capS = 150 + rnd(500);
      const limit = 1500;
      const got = (await cappedRides(network(n, edges), stations.map((s) => ({ ...s, seconds: s.baseS })), limit, NEUTRAL_COSTS, capS)).seconds[0];
      const rides = await Promise.all(stations.map(async (s) => (await cappedRides(network(n, edges), [{ id: s.id, seconds: 0, baseS: 0 }], 1e6, NEUTRAL_COSTS, 1e6)).seconds[0]));
      for (let v = 0; v < n; v++) {
        const all = stations.map((s, i) => ({ ride: rides[i][v], total: s.baseS + rides[i][v] }));
        const ok = all.filter((a) => a.ride <= capS && a.total <= limit);
        const best = ok.length ? Math.min(...ok.map((a) => a.total)) : Infinity;
        expect(got[v], `round ${round}, junction ${v}`).toBe(best);
        if (best < Infinity && Math.min(...all.map((a) => a.total)) < best) rescued++;
      }
    }
    expect(rescued).toBeGreaterThan(50); // the awkward case came up, often
  });
});
