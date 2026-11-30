import { PMTiles } from "pmtiles";
import { describe, expect, test } from "vitest";
import { FilePMTilesSource, FIXTURE, FsDataSource } from "../test/fsdata";
import { describeAreas, labelAreas, meanWalkability, type TimeRaster } from "./areas";
import { maskToPolygonsM, type PolygonM } from "./contour";
import { LocalProjection, type LngLat } from "./geo";
import { Grid } from "./grid";
import type { RegionManifest } from "./manifest";
import { PMTilesZoneSource } from "./pmtilesSource";
import { areaLinks } from "./portals";
import { QueryEngine } from "./query";

const ORIGIN: LngLat = [-0.25, 52.57];
const grid = new Grid(new LocalProjection(ORIGIN), 10, -1000, -1000, 200, 200);

/** A big disc in the west and a small one in the east. */
function twoDiscs(): Uint8Array {
  const m = new Uint8Array(grid.size);
  for (let c = 0; c < grid.size; c++) {
    const [x, y] = grid.cellCenterXY(c);
    if (Math.hypot(x + 400, y) <= 350 || Math.hypot(x - 600, y) <= 150) m[c] = 1;
  }
  return m;
}

/** Seconds rising with distance from a point at walking pace. */
function timeFrom(g: Grid, px: number, py: number): Float32Array {
  const s = new Float32Array(g.size);
  for (let c = 0; c < g.size; c++) {
    const [x, y] = g.cellCenterXY(c);
    s[c] = Math.hypot(x - px, y - py) / 1.3;
  }
  return s;
}

describe("areas", () => {
  const polys = maskToPolygonsM(twoDiscs(), grid);
  const labels = labelAreas(polys, grid);

  test("cells are labelled by polygon, with -1 outside", () => {
    expect(polys).toHaveLength(2);
    const west = labels[grid.cellAt(-400, 0)];
    const east = labels[grid.cellAt(600, 0)];
    expect(west).toBeGreaterThanOrEqual(0);
    expect(east).toBeGreaterThanOrEqual(0);
    expect(west).not.toBe(east);
    expect(labels[grid.cellAt(150, 0)]).toBe(-1);
  });

  test("areas come largest first, with a centre inside and the quickest journey per target", () => {
    const times: TimeRaster[] = [
      { target: 0, mode: "walk", grid, secs: timeFrom(grid, 600, 0), limitS: 1800 },
      { target: 0, mode: "cycle", grid, secs: timeFrom(grid, 600, 0).map((s) => s / 3), limitS: 1800 },
    ];
    const areas = describeAreas(polys, grid, labels, times);
    expect(areas.map((a) => a.areaKm2)).toEqual([...areas.map((a) => a.areaKm2)].sort((a, b) => b - a));
    const [big, small] = areas;
    expect(big.areaKm2).toBeCloseTo((Math.PI * 350 ** 2) / 1e6, 1);
    const [bx, by] = grid.proj.toXY(big.centre);
    expect(Math.hypot(bx + 400, by)).toBeLessThan(60);
    // the small disc contains the target: a minute at most whichever way (a tie keeps the first mode)
    expect(small.minutes).toEqual([{ target: 0, mode: "walk", minutes: 1 }]);
    // the big disc's nearest edge is ~650 m away: ~167 s by bike
    expect(big.minutes[0]).toMatchObject({ mode: "cycle", minutes: 3 });
  });

  test("times beyond a mode's limit are left out, and other grids are sampled", () => {
    const other = new Grid(new LocalProjection([-0.251, 52.571]), 20, -1500, -1500, 150, 150);
    const [ox, oy] = other.proj.toXY(grid.proj.toLngLat(600, 0));
    const times: TimeRaster[] = [
      { target: 0, mode: "walk", grid, secs: timeFrom(grid, 600, 0), limitS: 60 },
      { target: 1, mode: "walk", grid: other, secs: timeFrom(other, ox, oy), limitS: 1800 },
    ];
    const [big, small] = describeAreas(polys, grid, labels, times);
    expect(big.minutes.map((m) => m.target)).toEqual([1]); // 500 s on foot is past target 0's limit
    expect(small.minutes.map((m) => m.target)).toEqual([0, 1]);
    expect(big.minutes[0].minutes).toBeGreaterThanOrEqual(8);
    expect(big.minutes[0].minutes).toBeLessThanOrEqual(10);
  });

  test("on a big sampled grid, an area that falls between samples still gets its journey time", () => {
    // 1000 x 1000 cells: other grids are sampled every 2nd cell; a one-cell area on odd indices is missed by sampling
    const big = new Grid(new LocalProjection(ORIGIN), 10, -5000, -5000, 1000, 1000);
    const lab = new Int32Array(big.size).fill(-1);
    const c = 501 * big.w + 501;
    lab[c] = 0;
    const [x, y] = big.cellCenterXY(c);
    const other = new Grid(new LocalProjection(ORIGIN), 50, -5000, -5000, 200, 200);
    const one: PolygonM[] = [[[[x - 5, y - 5], [x + 5, y - 5], [x + 5, y + 5], [x - 5, y + 5]]]];
    const [a] = describeAreas(one, big, lab, [{ target: 0, mode: "walk", grid: other, secs: timeFrom(other, x, y), limitS: 1800 }]);
    expect(a.minutes).toEqual([{ target: 0, mode: "walk", minutes: 1 }]);
  });

  test("mean walkability uses band midpoints and is null without scored cells", () => {
    const bands = new Uint8Array(grid.size);
    for (let c = 0; c < grid.size; c++) if (labels[c] === 0) bands[c] = 70;
    const means = meanWalkability(labels, bands, 2, 10);
    expect(means[0]).toBe(75);
    expect(means[1]).toBe(5);
    expect(meanWalkability(new Int32Array(4).fill(-1), new Uint8Array(4), 1, 10)).toEqual([null]);
  });

  test("one polygon gets one link per portal", () => {
    const ring = [[-0.26, 52.57], [-0.24, 52.57], [-0.24, 52.58], [-0.26, 52.58], [-0.26, 52.57]];
    const links = areaLinks([ring], { channel: "buy", propertyType: "any" }, ["zoopla", "rightmove"]);
    expect(links.map((l) => l.portal)).toEqual(["zoopla", "rightmove"]);
    expect(links[0].url).toMatch(/zoopla\.co\.uk\/for-sale\/.*polyenc=/);
  });
});

describe("areas from a real query", () => {
  const manifest = {
    modes: { walk: { label: "Walk", enabled: true }, cycle: { label: "Cycle", enabled: true }, drive: { label: "Drive", enabled: true } },
    roads: { walk: { z: 16, maxSpeedMs: 1.34 }, cycle: { z: 16, maxSpeedMs: 4.4 }, drive: { z: 16, maxSpeedMs: 31 } },
    zones: { maxzoom: 12, indicators: [{ id: "overall", label: "Overall deprivation", nations: {} }] },
    walkability: { file: "walkability.pmtiles", layer: "walk", minzoom: 8, maxzoom: 12, step: 10, note: "" },
  } as unknown as RegionManifest;
  const pm = (f: string) => new PMTilesZoneSource(new PMTiles(new FilePMTilesSource(`${FIXTURE}/${f}`)));
  const make = (walk = true) => new QueryEngine(new FsDataSource(FIXTURE), pm("zones.pmtiles"), manifest, walk ? pm("walkability.pmtiles") : null);

  test("every result polygon is described, with minutes to the target and a walkability mean", async () => {
    const engine = make();
    expect(await engine.areaWalkability()).toBeNull(); // nothing run yet
    const res = await engine.run({
      targets: [{ at: [-0.25, 52.572], label: "Station", fallbackRadiusM: 1600, modes: { walk: 10 } }],
      combine: "all",
      filters: { deprivation: {} },
    });
    expect(res.areas).toHaveLength(res.parts);
    expect(res.areas.map((a) => a.index).sort()).toEqual(res.result.coordinates.map((_, i) => i));
    const top = res.areas[0];
    expect(top.minutes[0]).toMatchObject({ target: 0, mode: "walk" });
    expect(top.minutes[0].minutes).toBeLessThanOrEqual(10);
    const walk = await engine.areaWalkability();
    expect(walk).toHaveLength(res.parts);
    expect(walk![top.index]).toBeGreaterThan(0);
  });

  test("without walkability data there are no means", async () => {
    const engine = make(false);
    await engine.run({ targets: [{ at: [-0.25, 52.572], label: "Station", fallbackRadiusM: 800, modes: {} }], combine: "all", filters: { deprivation: {} } });
    expect(await engine.areaWalkability()).toBeNull();
  });
});
