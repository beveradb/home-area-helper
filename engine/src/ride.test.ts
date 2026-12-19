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

describe("a ride to the station, at most so long, before a train that fits the limit", () => {
  test("each junction has the quickest train it can ride to, and how much more ride it has", async () => {
    // a road of junctions 100 s apart: a slow train from 0, a fast one from 4, rides of 250 s at most
    const g = network(9, road(9, 100));
    const r = await cappedRides(g, [{ id: 0, seconds: 1100, baseS: 1100 }, { id: 4, seconds: 600, baseS: 600 }], NEUTRAL_COSTS, 250);
    expect([...r.seconds[0]]).toEqual([1100, 1100, 600, 600, 600, 600, 600, Infinity, Infinity]);
    // the most ride left from any station, for the roads between junctions
    expect([...r.left[0]]).toEqual([250, 150, 50, 150, 250, 150, 50, 0, 0]);
  });

  test("matches every station searched alone, on random networks", async () => {
    let x = 7;
    const rnd = (n: number) => (x = (x * 48271) % 2147483647) % n;
    let rescued = 0;
    for (let round = 0; round < 60; round++) {
      const n = 25;
      const edges: [number, number, number][] = [...road(n, 60)].map(([a, b]) => [a, b, 20 + rnd(200)]);
      for (let i = 0; i < 18; i++) edges.push([rnd(n), rnd(n), 20 + rnd(300)]);
      const stations = Array.from({ length: 4 }, () => ({ id: rnd(n), baseS: 300 + rnd(900), walk: rnd(60) }));
      const capS = 150 + rnd(500);
      const got = await cappedRides(network(n, edges), stations.map((s) => ({ id: s.id, baseS: s.baseS, seconds: s.baseS + s.walk })), NEUTRAL_COSTS, capS);
      const rides = await Promise.all(stations.map(async (s) => (await cappedRides(network(n, edges), [{ id: s.id, seconds: s.walk, baseS: 0 }], NEUTRAL_COSTS, 1e6)).left[0].map((l) => 1e6 - l)));
      for (let v = 0; v < n; v++) {
        const ok = stations.map((s, i) => ({ base: s.baseS, ride: rides[i][v] })).filter((a) => a.ride <= capS);
        expect(got.seconds[0][v], `round ${round}, junction ${v}`).toBe(ok.length ? Math.min(...ok.map((a) => a.base)) : Infinity);
        expect(got.left[0][v]).toBeCloseTo(ok.length ? capS - Math.min(...ok.map((a) => a.ride)) : 0, 3);
        // the quickest train isn't the nearest station's
        if (ok.length > 1 && ok.reduce((a, b) => (b.ride < a.ride ? b : a)).base > Math.min(...ok.map((a) => a.base))) rescued++;
      }
    }
    expect(rescued).toBeGreaterThan(50); // the awkward case came up, often
  });
});
