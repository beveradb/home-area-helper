import { PMTiles } from "pmtiles";
import { describe, expect, test } from "vitest";
import { FilePMTilesSource, FIXTURE } from "../test/fsdata";
import { LocalProjection, type LngLat } from "./geo";
import { Grid } from "./grid";
import { PMTilesZoneSource } from "./pmtilesSource";
import { fillEvenOdd, loadZonesForGrid, zoneMask, zonePasses, zoneZoomForCell } from "./zones";

const CENTER: LngLat = [-0.25, 52.57];

async function raster(cellM = 10) {
  const src = new PMTilesZoneSource(new PMTiles(new FilePMTilesSource(`${FIXTURE}/zones.pmtiles`)));
  const proj = new LocalProjection(CENTER);
  const grid = new Grid(proj, cellM, -1500, -1500, Math.ceil(3000 / cellM), Math.ceil(3500 / cellM));
  return { zr: await loadZonesForGrid(src, grid), grid };
}

function zoneAt(zr: Awaited<ReturnType<typeof raster>>["zr"], grid: Grid, p: LngLat) {
  const i = zr.zoneIndex[grid.cellAt(...grid.proj.toXY(p))];
  return i >= 0 ? zr.zones[i].code : null;
}

describe("fillEvenOdd", () => {
  test("fills a square and leaves its hole empty", () => {
    const out = new Int32Array(100).fill(-1);
    const outer: [number, number][] = [[1, 1], [9, 1], [9, 9], [1, 9]];
    const hole: [number, number][] = [[4, 4], [6, 4], [6, 6], [4, 6]];
    fillEvenOdd([outer, hole], 10, 10, out, 7);
    expect(out[2 * 10 + 2]).toBe(7);
    expect(out[5 * 10 + 5]).toBe(-1);
    expect(out[0]).toBe(-1);
    expect([...out].filter((v) => v === 7).length).toBe(64 - 4);
  });
});

describe("zones raster from PMTiles", () => {
  test("zones from three nations land in the right cells, holes stay empty", async () => {
    const { zr, grid } = await raster();
    expect(zr.tilesRead).toBeGreaterThan(0);
    expect(zoneAt(zr, grid, [-0.255, 52.568])).toBe("E1");
    expect(zoneAt(zr, grid, [-0.2485, 52.567])).toBe("W1");
    expect(zoneAt(zr, grid, [-0.245, 52.570])).toBeNull(); // inside W1's hole
    expect(zoneAt(zr, grid, [-0.25, 52.58])).toBe("S1");
    const s1 = zr.zones.find((z) => z.code === "S1")!;
    expect(s1).toMatchObject({ nat: "sco", deciles: { overall: 10, housing: 2 } });
  });

  test("filters: per-zone pass/fail, and a nation lacking an indicator fails it", async () => {
    const { zr, grid } = await raster();
    const byCode = (filters: Record<string, number>) => {
      const pass = zonePasses(zr.zones, filters);
      return Object.fromEntries(zr.zones.map((z, i) => [z.code, pass[i] === 1]));
    };
    expect(byCode({ overall: 5 })).toEqual({ E1: true, W1: false, S1: true });
    expect(byCode({ income: 5 })).toEqual({ E1: false, W1: true, S1: false }); // S1 has no income
    expect(byCode({ housing: 5 })).toEqual({ E1: false, W1: true, S1: false }); // England has no housing
    expect(byCode({ overall: 0 })).toEqual({ E1: true, W1: true, S1: true }); // 0 = filter off
    const mask = zoneMask(zr, { overall: 5 });
    expect(mask[grid.cellAt(...grid.proj.toXY([-0.255, 52.568]))]).toBe(1);
    expect(mask[grid.cellAt(...grid.proj.toXY([-0.2485, 52.567]))]).toBe(0);
    const open = zoneMask(zr, {});
    expect(open.every((v) => v === 1)).toBe(true);
    // A place with no zone at all (here W1's hole; in a US state, a block group too small to
    // score, or anywhere over the state line) fails any active filter, even one every zone
    // passes: no data is not a pass. With the filter off it is kept.
    const hole = grid.cellAt(...grid.proj.toXY([-0.245, 52.57]));
    expect(zr.zoneIndex[hole]).toBe(-1);
    expect(zoneMask(zr, { overall: 1 })[hole]).toBe(0);
    expect(zoneMask(zr, { overall: 1 })[grid.cellAt(...grid.proj.toXY([-0.2485, 52.567]))]).toBe(1);
    expect(open[hole]).toBe(1);
  });

  test("coarse grids read lower zooms", () => {
    expect(zoneZoomForCell(20)).toBe(12);
    expect(zoneZoomForCell(100)).toBe(10);
    expect(zoneZoomForCell(1000)).toBe(8);
  });
});
