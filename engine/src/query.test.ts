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
  } as unknown as RegionManifest;
  const engine = () =>
    new QueryEngine(new FsDataSource(FIXTURE), new PMTilesZoneSource(new PMTiles(new FilePMTilesSource(`${FIXTURE}/zones.pmtiles`))), manifest);
  const target = { at: [-0.25, 52.572] as LngLat, label: "Station", filters: {}, fallbackRadiusM: 1600 };

  test("walk + overall filter gives an area; transit is reported as unavailable", async () => {
    const res = await engine().run({ targets: [{ ...target, modes: { walk: 10, bus: 20 }, filters: { overall: 5 } }], combine: "all" });
    expect(res.parts).toBeGreaterThan(0);
    expect(res.areaKm2).toBeGreaterThan(0.02);
    expect(res.targets[0].modes.walk!.coordinates.length).toBeGreaterThan(0);
    expect(res.targets[0].excluded).not.toBeNull();
    expect(res.targets[0].warnings[0]).toMatch(/Bus isn't available/);
    expect(res.emptyBecause).toBeUndefined();
  });

  test("a filter nothing meets is named in emptyBecause", async () => {
    const res = await engine().run({ targets: [{ ...target, modes: { walk: 10 }, filters: { income: 10 } }], combine: "all" });
    expect(res.parts).toBe(0);
    expect(res.emptyBecause).toMatch(/Income ≥ 10/);
  });

  test("no modes falls back to a radius; a smaller limit reuses the cached search", async () => {
    const e = engine();
    const fb = await e.run({ targets: [{ ...target, modes: {}, fallbackRadiusM: 500 }], combine: "all" });
    expect(fb.areaKm2).toBeGreaterThan(Math.PI * 0.5 ** 2 * 0.9);
    const big = await e.run({ targets: [{ ...target, modes: { walk: 10 } }], combine: "all" });
    const bytes = e.bytesLoaded;
    const small = await e.run({ targets: [{ ...target, modes: { walk: 5 } }], combine: "all" });
    expect(e.bytesLoaded).toBe(bytes);
    expect(small.areaKm2).toBeLessThan(big.areaKm2);
  });

  test("two targets: 'all' needs both, 'any' takes either", async () => {
    const t2 = { ...target, at: [-0.25, 52.5705] as LngLat, label: "Home" };
    const all = await engine().run({ targets: [{ ...target, modes: { walk: 4 } }, { ...t2, modes: { walk: 4 } }], combine: "all" });
    const any = await engine().run({ targets: [{ ...target, modes: { walk: 4 } }, { ...t2, modes: { walk: 4 } }], combine: "any" });
    expect(any.areaKm2).toBeGreaterThan(all.areaKm2);
  });
});
