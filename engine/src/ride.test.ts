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
    // and how much more ride the quickest has
    expect([...r.left[0]]).toEqual([250, 150, 50, 150, 250, 150, 50, 0, 0]);
  });

  test("a junction also keeps the station with the most ride left, with that station's own train", async () => {
    // a slow train from 1, a fast one from 5: junction 2 is 100 s from the first and 300 s from the second
    const g = network(9, road(9, 100));
    const r = await cappedRides(g, [{ id: 1, seconds: 1100, baseS: 1100 }, { id: 5, seconds: 600, baseS: 600 }], NEUTRAL_COSTS, 350);
    expect([r.seconds[0][2], r.left[0][2]]).toEqual([600, 50]);
    expect([r.alt.seconds[0][2], r.alt.left[0][2]]).toEqual([1100, 250]);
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
        // the most ride left, at that station's own train; and the quickest train's own ride left
        const most = ok.length ? Math.min(...ok.map((a) => a.ride)) : Infinity;
        expect(got.alt.left[0][v]).toBeCloseTo(ok.length ? capS - most : 0, 3);
        if (ok.length) expect(got.alt.seconds[0][v]).toBe(Math.min(...ok.filter((a) => a.ride === most).map((a) => a.base)));
        if (ok.length) expect(got.left[0][v]).toBeCloseTo(capS - Math.min(...ok.filter((a) => a.base === got.seconds[0][v]).map((a) => a.ride)), 3);
        // the quickest train isn't the nearest station's
        if (ok.length > 1 && ok.reduce((a, b) => (b.ride < a.ride ? b : a)).base > Math.min(...ok.map((a) => a.base))) rescued++;
      }
    }
    expect(rescued).toBeGreaterThan(50); // the awkward case came up, often
  });
});

describe("a ride drawn on the map", () => {
  test("a road between junctions has each station's train only as far as that station's own ride reaches", async () => {
    const { rasterizeReach } = await import("./surface");
    const { DEFAULT_TUNING } = await import("./surface");
    const { Grid } = await import("./grid");
    const { LocalProjection } = await import("./geo");
    // u, then v 1000 m east of it; the road u to v takes 600 s. At v a fast train (1200 s) with
    // 60 s of ride left, and a slow one (3000 s) with 600 s left
    const dLon = 1000 / (111_320 * Math.cos((52 * Math.PI) / 180));
    const tile = {
      n: 2, inOffset: Uint32Array.from([0, 0, 1]), srcRef: Uint32Array.from([0]), costDs: Uint32Array.from([6000]), cls: new Uint8Array(1),
      flags: Uint8Array.from([1, 1]), lonE6: Int32Array.from([0, Math.round(dLon * 1e6)]), latE6: Int32Array.from([52e6, 52e6]),
    };
    const graph = { tiles: [tile], slotOf: () => undefined } as unknown as TiledGraph;
    const reach = {
      mode: "cycle", target: [0, 52], limitS: 3600, graph, tuning: { ...DEFAULT_TUNING.cycle, costs: NEUTRAL_COSTS }, bbox: { minX: 0, minY: 0, maxX: 0, maxY: 0 }, settled: 2, flat: true,
      seconds: [Float32Array.from([Infinity, 1200])], left: [Float32Array.from([0, 60])],
      alt: { seconds: [Float32Array.from([Infinity, 3000])], left: [Float32Array.from([0, 600])] },
    } as never;
    const grid = new Grid(new LocalProjection([0, 52]), 20, -100, -100, 70, 10);
    const at = (lim: number, m: number) => rasterizeReach(reach, grid, lim)[grid.cellAt(1000 - m, 0)];
    expect(at(3600, 40)).toBe(1200); // within the fast train's ride
    expect(at(3600, 600)).toBe(3000); // past it: only the slow one's, at the slow one's time
    expect(at(2000, 600)).toBe(Infinity); // and not at all when the slow one doesn't fit the limit
  });
});
