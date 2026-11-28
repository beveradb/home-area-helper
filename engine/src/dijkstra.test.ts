import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import { FIXTURE, FsDataSource } from "../test/fsdata";
import { reverseDijkstra, edgeSeconds } from "./dijkstra";
import { lonLatToTile, tileKey } from "./geo";
import { MinHeap } from "./heap";
import { SLOT_SHIFT, TiledGraph, type RoadMode } from "./roads";

const expected = JSON.parse(readFileSync(`${FIXTURE}/expected.json`, "utf8"));

function findNode(g: TiledGraph, lon: number, lat: number): number {
  for (let s = 0; s < g.tiles.length; s++) {
    const t = g.tiles[s];
    for (let i = 0; i < t.n; i++)
      if (Math.abs(t.lonE6[i] - lon * 1e6) < 1 && Math.abs(t.latE6[i] - lat * 1e6) < 1) return s * SLOT_SHIFT + i;
  }
  throw new Error(`no node at ${lon},${lat}`);
}

describe("MinHeap", () => {
  test("pops in key order", () => {
    const h = new MinHeap();
    const keys = Array.from({ length: 5000 }, (_, i) => (i * 7919) % 5003);
    keys.forEach((k, i) => h.push(k, i));
    const out: number[] = [];
    while (h.size) {
      out.push(h.peekKey());
      h.pop();
    }
    expect(out).toEqual([...keys].sort((a, b) => a - b));
  });
});

describe.each(["walk", "drive"] as RoadMode[])("reverseDijkstra (%s) matches the Python reference", (mode) => {
  test("all node times agree, loading tiles lazily from the target tile only", async () => {
    const exp = expected.modes[mode];
    const g = new TiledGraph(new FsDataSource(FIXTURE), mode, expected.z);
    const [lon, lat] = exp.target;
    const t = lonLatToTile(lon, lat, expected.z);
    await g.ensureTiles([tileKey(t.x, t.y)]);
    const target = findNode(g, lon, lat);
    const res = await reverseDijkstra(g, [{ id: target, seconds: 0 }], 1e6);
    for (const n of exp.nodes) {
      if (n.seconds === null) continue; // can't reach the target from here
      const id = findNode(g, n.lon, n.lat);
      const got = res.seconds[Math.floor(id / SLOT_SHIFT)][id % SLOT_SHIFT];
      expect(got).toBeCloseTo(n.seconds, 1);
    }
    const unreachable = exp.nodes.filter((n: { seconds: number | null }) => n.seconds === null);
    for (const n of unreachable) {
      let id: number;
      try {
        id = findNode(g, n.lon, n.lat);
      } catch {
        continue; // tile never loaded: also unreachable
      }
      expect(res.seconds[Math.floor(id / SLOT_SHIFT)][id % SLOT_SHIFT]).toBe(Infinity);
    }
    if (mode === "drive") expect(unreachable.length).toBeGreaterThan(0); // one-way primary away from target
  });

  test("source times that aren't exact in float32 still expand (regression)", async () => {
    const exp = expected.modes[mode];
    const g = new TiledGraph(new FsDataSource(FIXTURE), mode, expected.z);
    const [lon, lat] = exp.target;
    const t = lonLatToTile(lon, lat, expected.z);
    await g.ensureTiles([tileKey(t.x, t.y)]);
    const res = await reverseDijkstra(g, [{ id: findNode(g, lon, lat), seconds: 49.8708015068 }], 1e6);
    const reached = res.seconds.reduce((a, arr) => a + arr.filter((s) => s < Infinity).length, 0);
    const expectedReached = exp.nodes.filter((n: { seconds: number | null }) => n.seconds !== null).length;
    expect(reached).toBe(expectedReached);
  });

  test("limit cuts the search off", async () => {
    const exp = expected.modes[mode];
    const g = new TiledGraph(new FsDataSource(FIXTURE), mode, expected.z);
    const [lon, lat] = exp.target;
    const t = lonLatToTile(lon, lat, expected.z);
    await g.ensureTiles([tileKey(t.x, t.y)]);
    const res = await reverseDijkstra(g, [{ id: findNode(g, lon, lat), seconds: 0 }], 50);
    for (const arr of res.seconds) for (const s of arr) expect(s === Infinity || s <= 50).toBe(true);
  });
});

test("edgeSeconds applies class and urban factors", () => {
  const cm = { classFactor: [2, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1], urbanFactor: 1.5 };
  expect(edgeSeconds(100, 0, cm)).toBe(20);
  expect(edgeSeconds(100, 0x80, cm)).toBe(30);
  expect(edgeSeconds(100, 0x81, cm)).toBe(15);
});
