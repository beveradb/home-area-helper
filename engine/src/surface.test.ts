import { describe, expect, test } from "vitest";
import { FIXTURE, FsDataSource } from "../test/fsdata";
import { LocalProjection, type LngLat } from "./geo";
import { Grid, gridForBBox } from "./grid";
import { computeReach, NoNetworkNearby, rasterizeReach, spreadOnFoot, WALK_MS, type RoadsMeta } from "./surface";

const META: RoadsMeta = {
  walk: { z: 16, maxSpeedMs: 1.34 },
  cycle: { z: 16, maxSpeedMs: 4.4 },
  drive: { z: 16, maxSpeedMs: 31 },
};
const TARGET: LngLat = [-0.25, 52.572];

describe("spreadOnFoot", () => {
  const grid = new Grid(new LocalProjection([0, 52]), 10, -500, -500, 100, 100);
  const centre = grid.cellAt(5, 5);

  test("approximates straight-line walking time within 10%", () => {
    const t = new Float32Array(grid.size).fill(Infinity);
    t[centre] = 0;
    spreadOnFoot(t, grid, 1e9, 1e9);
    for (const [dx, dy] of [[300, 0], [0, -300], [212, 212], [-250, 130]]) {
      const c = grid.cellAt(5 + dx, 5 + dy);
      expect(t[c]).toBeGreaterThan((Math.hypot(dx, dy) / WALK_MS) * 0.97);
      expect(t[c]).toBeLessThan((Math.hypot(dx, dy) / WALK_MS) * 1.1);
    }
  });

  test("respects the off-network cap and the overall limit", () => {
    const t = new Float32Array(grid.size).fill(Infinity);
    t[centre] = 0;
    spreadOnFoot(t, grid, 100, 1e9); // 134 m of walking
    expect(t[grid.cellAt(105, 5)]).toBeLessThan(Infinity);
    expect(t[grid.cellAt(205, 5)]).toBe(Infinity);
    const u = new Float32Array(grid.size).fill(Infinity);
    u[centre] = 50;
    spreadOnFoot(u, grid, 1e9, 60); // only 10 s left
    expect(u[grid.cellAt(55, 5)]).toBe(Infinity);
    expect(u[grid.cellAt(15, 5)]).toBeLessThanOrEqual(60);
  });
});

describe("road surfaces on the fixture network", () => {
  test("walk: times along the street interpolate between junctions", async () => {
    const reach = await computeReach(new FsDataSource(FIXTURE), META, "walk", TARGET, 600);
    const grid = gridForBBox(new LocalProjection(TARGET), reach.bbox, { minCellM: 5 });
    const t = rasterizeReach(reach, grid);
    const proj = grid.proj;
    const at = (p: LngLat) => {
      const c = grid.cellAt(...proj.toXY(p));
      return c < 0 ? Infinity : t[c]; // outside the grid = unreachable
    };
    expect(at(TARGET)).toBeLessThan(10);
    // halfway between n1 (166 s) and n2 (83 s) on the residential street
    expect(at([-0.25, 52.5705])).toBeGreaterThan(115);
    expect(at([-0.25, 52.5705])).toBeLessThan(135);
    // far from any road: unreachable
    expect(at([-0.2560, 52.5720])).toBe(Infinity);
  });

  test("drive: motorway corridor isn't a place you can arrive from", async () => {
    const reach = await computeReach(new FsDataSource(FIXTURE), META, "drive", TARGET, 1200);
    const grid = gridForBBox(new LocalProjection(TARGET), reach.bbox, { minCellM: 10 });
    const t = rasterizeReach(reach, grid);
    const proj = grid.proj;
    const mid = t[grid.cellAt(...proj.toXY([-0.26, 52.565]))]; // middle of the motorway
    expect(mid).toBe(Infinity);
    // but the residential street is
    expect(t[grid.cellAt(...proj.toXY([-0.25, 52.5705]))]).toBeLessThan(Infinity);
  });

  test("a point far from any road throws NoNetworkNearby", async () => {
    await expect(computeReach(new FsDataSource(FIXTURE), META, "walk", [-0.15, 52.60], 600)).rejects.toBeInstanceOf(
      NoNetworkNearby,
    );
  });
});
