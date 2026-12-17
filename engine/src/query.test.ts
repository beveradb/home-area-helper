import polyline from "@mapbox/polyline";
import type { Position } from "geojson";
import { PMTiles } from "pmtiles";
import { describe, expect, test } from "vitest";
import { FilePMTilesSource, FIXTURE, FsDataSource } from "../test/fsdata";
import { contourMask, maskToPolygonsM, ringArea } from "./contour";
import { LocalProjection, type LngLat } from "./geo";
import { Grid } from "./grid";
import type { RegionManifest } from "./manifest";
import { PMTilesZoneSource } from "./pmtilesSource";
import { fitPolygon, keyhole, portalLinks, type PropertyPrefs } from "./portals";
import { circleMask, combineTargets, QueryEngine } from "./query";
import { simplifyRing } from "./simplify";

const ORIGIN: LngLat = [-0.25, 52.57];
const grid = new Grid(new LocalProjection(ORIGIN), 10, -1000, -1000, 200, 200);

function disc(cx: number, cy: number, r: number, holeR = 0): Uint8Array {
  const m = new Uint8Array(grid.size);
  for (let c = 0; c < grid.size; c++) {
    const [x, y] = grid.cellCenterXY(c);
    const d = Math.hypot(x - cx, y - cy);
    if (d <= r && d >= holeR) m[c] = 1;
  }
  return m;
}

function pointInRing(p: Position, ring: Position[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > p[1] !== yj > p[1] && p[0] < ((xj - xi) * (p[1] - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

describe("contours", () => {
  test("a ring with a hole keeps the hole, with GeoJSON winding", () => {
    const polys = maskToPolygonsM(disc(0, 0, 600, 250), grid);
    expect(polys).toHaveLength(1);
    expect(polys[0]).toHaveLength(2);
    expect(ringArea(polys[0][0])).toBeGreaterThan(0); // outer CCW
    expect(ringArea(polys[0][1])).toBeLessThan(0); // hole CW
    const area = Math.abs(ringArea(polys[0][0])) - Math.abs(ringArea(polys[0][1]));
    expect(area).toBeGreaterThan(Math.PI * (600 ** 2 - 250 ** 2) * 0.95);
    expect(area).toBeLessThan(Math.PI * (600 ** 2 - 250 ** 2) * 1.05);
  });

  test("fragments under 2 ha are dropped", () => {
    const m = disc(0, 0, 400);
    const tiny = disc(800, 800, 40); // ~0.5 ha
    for (let i = 0; i < m.length; i++) m[i] |= tiny[i];
    expect(maskToPolygonsM(m, grid)).toHaveLength(1);
  });

  test("lon/lat output is near the origin", () => {
    const mp = contourMask(disc(0, 0, 300), grid);
    const [lon, lat] = mp.coordinates[0][0][0];
    expect(Math.abs(lon - ORIGIN[0])).toBeLessThan(0.01);
    expect(Math.abs(lat - ORIGIN[1])).toBeLessThan(0.01);
  });
});

test("simplifyRing keeps rings closed and at least a triangle", () => {
  const circle = Array.from({ length: 200 }, (_, i) => [Math.cos((i / 200) * 2 * Math.PI) * 100, Math.sin((i / 200) * 2 * Math.PI) * 100]);
  circle.push(circle[0]);
  const s = simplifyRing(circle, 5);
  expect(s.length).toBeLessThan(40);
  expect(s[0]).toEqual(s[s.length - 1]);
  expect(simplifyRing(circle, 1e6).length).toBe(4);
});

describe("portal polygons", () => {
  const square = (x: number, y: number, d: number, cw = false): Position[] => {
    const r = [[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]];
    return cw ? r.reverse() : r;
  };

  test("keyhole ring encloses the outer area but excludes the hole", () => {
    const outer = square(0, 0, 10);
    const hole = square(4, 4, 2, true);
    const ring = keyhole([outer, hole]);
    expect(ring[0]).toEqual(ring[ring.length - 1]);
    expect(pointInRing([1, 1], ring)).toBe(true);
    expect(pointInRing([5, 5], ring)).toBe(false); // hole centre stays excluded
    expect(Math.abs(ringArea(ring))).toBeCloseTo(100 - 4, 6);
  });

  test("a big detailed polygon is simplified under the budget and round-trips", () => {
    const n = 5000;
    const ring: Position[] = Array.from({ length: n }, (_, i) => {
      const a = (i / n) * 2 * Math.PI;
      const r = 0.5 + 0.05 * Math.sin(a * 40);
      return [-1 + r * Math.cos(a) * 1.6, 52.5 + r * Math.sin(a)];
    });
    ring.push(ring[0]);
    const { ring: fitted, encoded } = fitPolygon([ring], 3500);
    expect(encodeURIComponent(encoded).length).toBeLessThanOrEqual(3500);
    const decoded = polyline.decode(encoded);
    expect(decoded.length).toBe(fitted.length);
    expect(decoded[0][0]).toBeCloseTo(fitted[0][1], 4); // [lat, lon]
  });

  test("links: one per portal per part, largest part first, prefs encoded", () => {
    const small = square(-0.3, 52.5, 0.01);
    const big = square(-0.2, 52.5, 0.03);
    const prefs: PropertyPrefs = { channel: "rent", propertyType: "flats", minBeds: 2, maxPrice: 1500 };
    const links = portalLinks({ type: "MultiPolygon", coordinates: [[small], [big]] }, prefs);
    expect(links).toHaveLength(6);
    expect(links[0].part).toBe(1);
    expect(links[0].areaKm2).toBeGreaterThan(links[3].areaKm2);
    const z = links.find((l) => l.portal === "zoopla")!;
    expect(z.url).toMatch(/^https:\/\/www\.zoopla\.co\.uk\/to-rent\/map\/flats\/uk\/\?/);
    expect(z.url).toContain("beds_min=2");
    expect(z.url).toContain("price_max=1500");
    expect(z.url).toContain("radius=0");
    const r = links.find((l) => l.portal === "rightmove")!;
    expect(decodeURIComponent(r.url)).toContain('USERDEFINEDAREA^{"polylines":"');
    expect(r.url).toContain("propertyTypes=flat");
    const o = links.find((l) => l.portal === "onthemarket")!;
    expect(o.url).toContain("polygons0=");
    expect(portalLinks({ type: "MultiPolygon", coordinates: [] }, prefs)).toEqual([]);
  });
});

describe("combineTargets", () => {
  test("all = intersection, any = union", () => {
    const g2 = new Grid(new LocalProjection([-0.245, 52.57]), 10, -1000, -1000, 200, 200);
    const a = { grid, mask: disc(0, 0, 400) };
    const m2 = new Uint8Array(g2.size);
    circleMask(g2, 400, m2);
    const b = { grid: g2, mask: m2 }; // ~340 m east of a
    const all = combineTargets([a, b], "all");
    const any = combineTargets([a, b], "any");
    const count = (m: Uint8Array, cell: number) => m.reduce((s, v) => s + v, 0) * cell * cell;
    const aArea = Math.PI * 400 ** 2;
    expect(count(all.mask, all.grid.cellM)).toBeLessThan(aArea);
    expect(count(all.mask, all.grid.cellM)).toBeGreaterThan(0);
    expect(count(any.mask, any.grid.cellM)).toBeGreaterThan(aArea);
  });
});

describe("QueryEngine on the fixture region", () => {
  const manifest = {
    id: "fixture",
    modes: {
      walk: { label: "Walk", enabled: true },
      cycle: { label: "Cycle", enabled: true },
      drive: { label: "Drive", enabled: true },
      bus: { label: "Bus", enabled: false },
      coach: { label: "Coach", enabled: false },
      train: { label: "Train", enabled: false },
      transit: { label: "Any public transport", enabled: false },
    },
    roads: { walk: { z: 16, maxSpeedMs: 1.34 }, cycle: { z: 16, maxSpeedMs: 4.4 }, drive: { z: 16, maxSpeedMs: 31 } },
    zones: {
      maxzoom: 12,
      indicators: [
        { id: "overall", label: "Overall deprivation", nations: {} },
        { id: "income", label: "Income", nations: {} },
      ],
    },
    walkability: { file: "walkability.pmtiles", layer: "walk", minzoom: 8, maxzoom: 12, step: 10, note: "" },
  } as unknown as RegionManifest;
  const pm = (f: string) => new PMTilesZoneSource(new PMTiles(new FilePMTilesSource(`${FIXTURE}/${f}`)));
  const engine = (withWalk = true) =>
    new QueryEngine(new FsDataSource(FIXTURE), pm("zones.pmtiles"), manifest, withWalk ? pm("walkability.pmtiles") : null);
  const target = { at: [-0.25, 52.572] as LngLat, label: "Station", fallbackRadiusM: 1600 };
  const none = { deprivation: {} };

  test("walk + overall filter gives an area; transit is reported as unavailable", async () => {
    const res = await engine().run({ targets: [{ ...target, modes: { walk: 10, bus: 20 } }], combine: "all", filters: { deprivation: { overall: 5 } } });
    expect(res.parts).toBeGreaterThan(0);
    expect(res.areaKm2).toBeGreaterThan(0.02);
    expect(res.targets[0].modes.walk!.coordinates.length).toBeGreaterThan(0);
    expect(res.excluded).not.toBeNull();
    expect(res.extent).toBeNull();
    expect(res.targets[0].warnings[0]).toMatch(/Bus isn't available/);
    expect(res.emptyBecause).toBeUndefined();
  });

  test("a filter nothing meets is named in emptyBecause", async () => {
    const res = await engine().run({ targets: [{ ...target, modes: { walk: 10 } }], combine: "all", filters: { deprivation: { income: 10 } } });
    expect(res.parts).toBe(0);
    expect(res.emptyBecause).toMatch(/near Station meets Income ≥ 10/);
    // and which filter it was, for the app to word
    expect(res.emptyFilters).toEqual({ where: "near Station", filters: [{ id: "income", level: 10 }] });
  });

  test("no modes falls back to a radius; a smaller limit reuses the cached search", async () => {
    const e = engine();
    const fb = await e.run({ targets: [{ ...target, modes: {}, fallbackRadiusM: 500 }], combine: "all", filters: none });
    expect(fb.areaKm2).toBeGreaterThan(Math.PI * 0.5 ** 2 * 0.9);
    const big = await e.run({ targets: [{ ...target, modes: { walk: 10 } }], combine: "all", filters: none });
    const bytes = e.bytesLoaded;
    const small = await e.run({ targets: [{ ...target, modes: { walk: 5 } }], combine: "all", filters: none });
    expect(e.bytesLoaded).toBe(bytes);
    expect(small.areaKm2).toBeLessThan(big.areaKm2);
  });

  test("two targets: 'all' needs both, 'any' takes either", async () => {
    const t2 = { ...target, at: [-0.25, 52.5705] as LngLat, label: "Home" };
    const all = await engine().run({ targets: [{ ...target, modes: { walk: 4 } }, { ...t2, modes: { walk: 4 } }], combine: "all", filters: none });
    const any = await engine().run({ targets: [{ ...target, modes: { walk: 4 } }, { ...t2, modes: { walk: 4 } }], combine: "any", filters: none });
    expect(any.areaKm2).toBeGreaterThan(all.areaKm2);
  });

  test("filters apply to the combined area of several targets", async () => {
    const t2 = { ...target, at: [-0.25, 52.5705] as LngLat, label: "Home" };
    const q = { targets: [{ ...target, modes: { walk: 6 } }, { ...t2, modes: { walk: 6 } }], combine: "any" as const };
    const open = await engine().run({ ...q, filters: none });
    const walkable = await engine().run({ ...q, filters: { deprivation: {}, walkability: 70 } });
    expect(walkable.areaKm2).toBeGreaterThan(0);
    expect(walkable.areaKm2).toBeLessThan(open.areaKm2);
    expect(walkable.excluded!.coordinates.length).toBeGreaterThan(0);
  });

  test("walkability alone, inside a circle around a place (no commute)", async () => {
    const extent = { kind: "circle" as const, at: [-0.25, 52.572] as LngLat, radiusM: 1500, label: "Peterborough" };
    const all = await engine().run({ targets: [], combine: "all", extent, filters: none });
    expect(all.areaKm2).toBeGreaterThan(Math.PI * 1.5 ** 2 * 0.9);
    expect(all.extent!.coordinates[0][0].length).toBeGreaterThan(50);
    const w70 = await engine().run({ targets: [], combine: "all", extent, filters: { deprivation: {}, walkability: 70 } });
    // the 80 band is a 0.008° square: ~0.54 x 0.89 km
    expect(w70.areaKm2).toBeGreaterThan(0.35);
    expect(w70.areaKm2).toBeLessThan(0.6);
    const w40 = await engine().run({ targets: [], combine: "all", extent, filters: { deprivation: {}, walkability: 40 } });
    expect(w40.areaKm2).toBeGreaterThan(w70.areaKm2 * 3);
    const w90 = await engine().run({ targets: [], combine: "all", extent, filters: { deprivation: {}, walkability: 90 } });
    expect(w90.parts).toBe(0);
    expect(w90.emptyBecause).toMatch(/in Peterborough meets walkability ≥ 90/);
    expect(w90.emptyFilters).toEqual({ where: "in Peterborough", filters: [{ id: "walkability", level: 90 }] });
  });

  test("deprivation alone inside a map-view box; walkability ANDs with it", async () => {
    const extent = { kind: "bbox" as const, bbox: [-0.262, 52.563, -0.238, 52.597] as [number, number, number, number], label: "the map view" };
    const dep = await engine().run({ targets: [], combine: "all", extent, filters: { deprivation: { overall: 8 } } });
    // E1 (overall 8, 0.01° square) and S1 (overall 10, 0.02° square) pass; W1 (4) doesn't
    expect(dep.parts).toBeGreaterThan(0);
    const both = await engine().run({ targets: [], combine: "all", extent, filters: { deprivation: { overall: 8 }, walkability: 40 } });
    expect(both.areaKm2).toBeGreaterThan(0);
    expect(both.areaKm2).toBeLessThan(dep.areaKm2);
  });

  test("explain: a point in the answer meets everything; one far away says which part it misses", async () => {
    const e = engine();
    expect(await e.explain(target.at)).toBeNull(); // nothing searched yet
    const extent = { kind: "circle" as const, at: target.at, radiusM: 2000, label: "Peterborough" };
    const res = await e.run({ targets: [{ ...target, modes: { walk: 10 } }], combine: "all", extent, filters: { deprivation: { overall: 5 } } });
    expect(res.parts).toBeGreaterThan(0);
    const inside = (await e.explain(res.areas[0].centre))!;
    expect(inside.inResult).toBe(true);
    expect(inside.targets[0]).toMatchObject({ label: "Station", ok: true });
    expect(inside.targets[0].modes[0]).toMatchObject({ mode: "walk", limitMin: 10 });
    expect(inside.targets[0].modes[0].minutes).toBeLessThanOrEqual(10);
    expect(inside.extent).toEqual({ label: "Peterborough", inside: true });
    expect(inside.zone!.deciles.overall).toBeGreaterThanOrEqual(5);
    expect(inside.filters).toEqual({ deprivation: { overall: 5 } });
    // 1.7 km north: inside the 2 km circle, but well past a 10 minute walk
    const far = (await e.explain([-0.25, 52.5873]))!;
    expect(far.inResult).toBe(false);
    expect(far.targets[0].ok).toBe(false);
    expect(far.targets[0].modes[0].minutes).toBeNull();
    expect(far.extent!.inside).toBe(true);
    // outside the circle altogether
    expect((await e.explain([-0.2, 52.6]))!.extent!.inside).toBe(false);
  });

  test("minutesAt agrees with explain, and leaves the last search's answer alone", async () => {
    const e = engine();
    const points: LngLat[] = [[-0.25, 52.572], [-0.25, 52.5705], [-0.1, 52.4]];
    const t = { ...target, modes: { walk: 10 } };
    await e.run({ targets: [t], combine: "all", filters: none });
    const before = await e.explain(points[1]);
    const got = await e.minutesAt({ ...t, label: "Elsewhere", modes: { walk: 10 } }, points);
    expect(got[2]).toBeNull(); // far beyond ten minutes' walk
    // the quickest street near the point: no slower than the point's own cell
    expect(got[1]).toBeGreaterThan(0);
    expect(got[1]!).toBeLessThanOrEqual(before!.targets[0].modes[0].minutes!);
    await e.minutesAt({ ...target, at: [-0.252, 52.5705], modes: { walk: 3 } }, points);
    expect(await e.explain(points[1])).toEqual(before);
  });

  test("a town whose own spot has no road is timed from the nearest street", async () => {
    const off: LngLat = [-0.2525, 52.5705]; // about 170 m west of the street
    const e = engine();
    await e.run({ targets: [{ ...target, modes: { drive: 5 } }], combine: "all", filters: none });
    const [m] = await e.minutesAt({ ...target, modes: { drive: 5 } }, [off]);
    expect(m).not.toBeNull();
  });

  test("a town is timed from the best spot near its middle: a station ten minutes' walk off counts", async () => {
    // 600 m south of the target: a nine minute walk from there, but half a mile takes in the target
    const e = engine();
    const [middle] = await e.minutesAt({ ...target, modes: { walk: 30 } }, [[-0.25, 52.5666]]);
    expect(middle).toBe(1);
    const [far] = await e.minutesAt({ ...target, modes: { walk: 30 } }, [[-0.25, 52.555]]);
    expect(far).toBeNull(); // over a mile away, off the test town's streets
  });

  test("explain reads walkability under the point", async () => {
    const e = engine();
    const extent = { kind: "circle" as const, at: [-0.25, 52.572] as LngLat, radiusM: 1500, label: "Peterborough" };
    const res = await e.run({ targets: [], combine: "all", extent, filters: { deprivation: {}, walkability: 70 } });
    const f = (await e.explain(res.areas[0].centre))!;
    expect(f.walkability).toBeGreaterThanOrEqual(70);
    expect(f.targets).toEqual([]);
  });

  test("the extent limits a commute search", async () => {
    const q = { targets: [{ ...target, modes: { walk: 10 } }], combine: "all" as const, filters: none };
    const free = await engine().run(q);
    const boxed = await engine().run({ ...q, extent: { kind: "circle", at: target.at, radiusM: 300, label: "the town centre" } });
    expect(boxed.areaKm2).toBeLessThan(free.areaKm2);
    expect(boxed.areaKm2).toBeLessThan(Math.PI * 0.3 ** 2 * 1.1);
  });

  test("needs a target or an extent, and caps the extent's size", async () => {
    await expect(engine().run({ targets: [], combine: "all", filters: none })).rejects.toThrow(/choose an area/);
    await expect(
      engine().run({ targets: [], combine: "all", extent: { kind: "circle", at: target.at, radiusM: 200_000, label: "x" }, filters: none }),
    ).rejects.toThrow(/too big/);
    await expect(
      engine().run({ targets: [], combine: "all", extent: { kind: "bbox", bbox: [-3, 51, 0, 53], label: "x" }, filters: none }),
    ).rejects.toThrow(/too big/);
  });

  test("a big extent is fine when targets bound the search", async () => {
    const res = await engine().run({
      targets: [{ ...target, modes: { walk: 5 } }],
      combine: "all",
      extent: { kind: "bbox", bbox: [-3, 51, 0, 53], label: "the map view" },
      filters: none,
    });
    expect(res.parts).toBeGreaterThan(0);
  });

  test("walkability without data for the region is skipped with a warning", async () => {
    const res = await engine(false).run({ targets: [{ ...target, modes: { walk: 5 } }], combine: "all", filters: { deprivation: {}, walkability: 70 } });
    expect(res.parts).toBeGreaterThan(0);
    expect(res.warnings[0]).toMatch(/Walkability isn't available/);
    expect(res.excluded).toBeNull();
  });
});
