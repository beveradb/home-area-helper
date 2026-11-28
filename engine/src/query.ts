/**
 * A whole search: per target, the cells reachable by any chosen mode within its time, inside
 * the radius limits, in zones passing every deprivation filter; then targets combined with
 * AND ("all targets") or OR ("any target"), vectorised for display and portal links.
 *
 * Road searches and zone rasters are memoised, so changing a filter or shortening a time
 * re-uses earlier work and only re-runs the cheap mask and contour steps.
 */

import type { MultiPolygon } from "geojson";
import { contourMask, maskToPolygonsM, polygonAreaM2, polygonsToLngLat } from "./contour";
import type { DataSource } from "./data";
import { type LngLat, LocalProjection } from "./geo";
import { type BBoxM, emptyBBox, Grid, gridForBBox, unionBBox } from "./grid";
import { LRU } from "./lru";
import { closeMask, fillHoles } from "./morph";
import { ROAD_MODES, type Mode, type RegionManifest } from "./manifest";
import type { RoadMode } from "./roads";
import { computeReach, DEFAULT_TUNING, type ModeTuning, rasterizeReach, type Reach } from "./surface";
import { activeFilters, type Filters, loadZonesForGrid, type ZoneRaster, type ZoneTileSource, zoneMask } from "./zones";

export interface TargetQuery {
  at: LngLat;
  label: string;
  /** minutes per mode; 0/undefined = not used */
  modes: Partial<Record<Mode, number>>;
  filters: Filters;
  /** used when no mode is set (metres) */
  fallbackRadiusM: number;
  /** optional cap on distance from the target (metres) */
  maxRadiusM?: number | null;
}

export interface Query {
  targets: TargetQuery[];
  combine: "all" | "any";
}

export interface TargetResult {
  label: string;
  at: LngLat;
  modes: Partial<Record<Mode, MultiPolygon>>;
  /** reachable areas removed by the neighbourhood filters (null when no filters) */
  excluded: MultiPolygon | null;
  area: MultiPolygon;
  areaKm2: number;
  warnings: string[];
}

export interface QueryResult {
  targets: TargetResult[];
  result: MultiPolygon;
  areaKm2: number;
  parts: number;
  /** Why the result is empty, in plain words (only set when it is) */
  emptyBecause?: string;
  stats: { ms: number; bytes: number; cells: number };
}

const MAX_CELLS = 2_500_000;
const EMPTY: MultiPolygon = { type: "MultiPolygon", coordinates: [] };

export class QueryEngine {
  // Bounded: each reach holds its graph tiles and distances (tens of MB for long drives), each
  // zone raster up to ~10 MB. Enough for a few targets x modes while sliders move.
  private reaches = new LRU<string, Promise<Reach>>(8);
  private zoneRasters = new LRU<string, Promise<ZoneRaster>>(4);
  private tuning: Record<RoadMode, ModeTuning>;

  constructor(
    private readonly ds: DataSource,
    private readonly zoneSrc: ZoneTileSource,
    readonly manifest: RegionManifest,
  ) {
    this.tuning = { ...DEFAULT_TUNING };
    for (const m of ROAD_MODES) {
      const o = manifest.tuning?.[m];
      if (!o) continue;
      const d = DEFAULT_TUNING[m];
      this.tuning[m] = {
        ...d,
        offNetworkCapS: o.offNetworkCapS ?? d.offNetworkCapS,
        closeRadiusM: o.closeRadiusM ?? d.closeRadiusM,
        fillHolesM2: o.fillHolesM2 ?? d.fillHolesM2,
        overheadS: o.overheadS ?? d.overheadS,
        costs: { classFactor: o.classFactor ?? d.costs.classFactor, urbanFactor: o.urbanFactor ?? d.costs.urbanFactor },
      };
    }
  }

  /** Bytes fetched so far for road graphs (zones are fetched through the shared PMTiles reader). */
  bytesLoaded = 0;

  private reach(mode: RoadMode, at: LngLat, limitS: number): Promise<Reach> {
    const key = `${mode}|${at[0].toFixed(6)}|${at[1].toFixed(6)}`;
    const existing = this.reaches.get(key);
    // one search at a longer limit answers every shorter limit
    const p = existing?.then((r) => (r.limitS >= limitS ? r : null)) ?? Promise.resolve(null);
    const next = p.then(
      (r) =>
        r ??
        computeReach(this.ds, this.manifest.roads, mode, at, limitS, this.tuning[mode]).then((nr) => {
          this.bytesLoaded += nr.graph.bytesLoaded;
          return nr;
        }),
    );
    this.reaches.set(key, next);
    next.catch(() => this.reaches.delete(key));
    return next;
  }

  private zones(grid: Grid): Promise<ZoneRaster> {
    const key = `${grid.proj.origin.join(",")}|${grid.cellM}|${grid.x0}|${grid.y0}|${grid.w}|${grid.h}`;
    let p = this.zoneRasters.get(key);
    if (!p) {
      p = loadZonesForGrid(this.zoneSrc, grid, { maxZoom: this.manifest.zones.maxzoom });
      this.zoneRasters.set(key, p);
      p.catch(() => this.zoneRasters.delete(key));
    }
    return p;
  }

  async run(q: Query): Promise<QueryResult> {
    const t0 = performance.now();
    if (!q.targets.length) throw new Error("add at least one target");
    const per = await Promise.all(q.targets.map((t) => this.runTarget(t)));
    let result: MultiPolygon;
    let areaKm2: number;
    let parts: number;
    let cells = per.reduce((a, p) => a + p.grid.size, 0);
    let emptyBecause = per.find((p) => p.emptyBecause)?.emptyBecause;

    if (per.length === 1) {
      const polys = per[0].polys;
      result = polygonsToLngLat(polys, per[0].grid);
      areaKm2 = polys.reduce((a, p) => a + polygonAreaM2(p), 0) / 1e6;
      parts = polys.length;
    } else {
      const combined = combineTargets(per.map((p) => ({ grid: p.grid, mask: p.mask })), q.combine);
      cells += combined.grid.size;
      const polys = maskToPolygonsM(combined.mask, combined.grid);
      result = polygonsToLngLat(polys, combined.grid);
      areaKm2 = polys.reduce((a, p) => a + polygonAreaM2(p), 0) / 1e6;
      parts = polys.length;
      if (!parts && !emptyBecause && q.combine === "all")
        emptyBecause = "No place meets every target at once. Try longer times, fewer filters, or “any target”.";
    }
    if (!parts && !emptyBecause) emptyBecause = "The area left after all limits is too small to show.";
    return {
      targets: per.map((p) => p.result),
      result,
      areaKm2,
      parts,
      ...(parts ? {} : { emptyBecause }),
      stats: { ms: Math.round(performance.now() - t0), bytes: this.bytesLoaded, cells },
    };
  }

  private async runTarget(t: TargetQuery) {
    const warnings: string[] = [];
    const proj = new LocalProjection(t.at);
    const modes = (Object.entries(t.modes) as [Mode, number][]).filter(([, min]) => min > 0);
    const roadModes = modes.filter(([m]) => (ROAD_MODES as string[]).includes(m)) as [RoadMode, number][];
    for (const [m] of modes)
      if (!(ROAD_MODES as string[]).includes(m) || !this.manifest.modes[m]?.enabled)
        warnings.push(`${this.manifest.modes[m]?.label ?? m} isn't available yet, so it was left out.`);
    const usable = roadModes.filter(([m]) => this.manifest.modes[m]?.enabled !== false);

    const reaches = await Promise.all(usable.map(([m, min]) => this.reach(m, t.at, min * 60).then((r) => [m, min, r] as const)));
    let bbox: BBoxM = emptyBBox();
    for (const [, , r] of reaches) bbox = unionBBox(bbox, r.bbox);
    const fallback = reaches.length === 0;
    if (fallback) {
      const r = Math.max(100, t.fallbackRadiusM);
      bbox = { minX: -r, minY: -r, maxX: r, maxY: r };
    }
    if (t.maxRadiusM) {
      const r = t.maxRadiusM;
      bbox = { minX: Math.max(bbox.minX, -r), minY: Math.max(bbox.minY, -r), maxX: Math.min(bbox.maxX, r), maxY: Math.min(bbox.maxY, r) };
    }
    const grid = gridForBBox(proj, bbox, { padM: 200, minCellM: 15, maxCells: MAX_CELLS });

    const modePolys: Partial<Record<Mode, MultiPolygon>> = {};
    const travel = new Uint8Array(grid.size);
    for (const [m, min, r] of reaches) {
      const secs = rasterizeReach(r, grid, min * 60);
      let mm: Uint8Array = new Uint8Array(grid.size);
      for (let c = 0; c < mm.length; c++) if (secs[c] <= min * 60) mm[c] = 1;
      mm = fillHoles(closeMask(mm, grid, this.tuning[m].closeRadiusM), grid, this.tuning[m].fillHolesM2);
      modePolys[m] = contourMask(mm, grid);
      for (let c = 0; c < mm.length; c++) travel[c] |= mm[c];
    }
    if (fallback) circleMask(grid, Math.max(100, t.fallbackRadiusM), travel);

    let mask: Uint8Array = travel;
    let emptyBecause: string | undefined;
    const anyTravel = travel.some((v) => v);
    if (!anyTravel) emptyBecause = `Nothing is reachable from ${t.label} within the chosen travel times.`;
    if (t.maxRadiusM) {
      const rm = new Uint8Array(grid.size);
      circleMask(grid, t.maxRadiusM, rm);
      mask = and(mask, rm);
      if (anyTravel && !mask.some((v) => v)) emptyBecause = `Nothing reachable from ${t.label} is inside the max radius.`;
    }

    let zonesPoly: MultiPolygon | null = null;
    const active = activeFilters(t.filters);
    if (active.length) {
      const zr = await this.zones(grid);
      const zm = zoneMask(zr, t.filters);
      const excluded = new Uint8Array(grid.size);
      for (let c = 0; c < excluded.length; c++) excluded[c] = mask[c] & (zm[c] ^ 1);
      zonesPoly = contourMask(excluded, grid);
      const before = mask.some((v) => v);
      mask = and(mask, zm);
      if (before && !mask.some((v) => v)) emptyBecause = explainFilters(zr, t, mask, travel, this.manifest);
    }

    const polys = maskToPolygonsM(mask, grid);
    const areaKm2 = polys.reduce((a, p) => a + polygonAreaM2(p), 0) / 1e6;
    if (!polys.length && !emptyBecause) emptyBecause = `The area around ${t.label} is smaller than 2 hectares after the filters.`;
    const result: TargetResult = { label: t.label, at: t.at, modes: modePolys, excluded: zonesPoly, area: polygonsToLngLat(polys, grid), areaKm2, warnings };
    // mask must match what was vectorised for combination; drop slivers the same way
    return { grid, mask, polys, result, emptyBecause };
  }
}

function and(a: Uint8Array, b: Uint8Array): Uint8Array {
  const out = new Uint8Array(a.length);
  for (let i = 0; i < a.length; i++) out[i] = a[i] & b[i];
  return out;
}

export function circleMask(grid: Grid, radiusM: number, out: Uint8Array): void {
  const r2 = radiusM * radiusM;
  for (let c = 0; c < grid.size; c++) {
    const [x, y] = grid.cellCenterXY(c);
    if (x * x + y * y <= r2) out[c] = 1;
  }
}

/** Name the filter(s) that emptied the result, so the user knows what to relax. */
function explainFilters(zr: ZoneRaster, t: TargetQuery, _mask: Uint8Array, travel: Uint8Array, m: RegionManifest): string {
  const labels = Object.fromEntries(m.zones.indicators.map((i) => [i.id, i.label]));
  const culprits: string[] = [];
  for (const [k, v] of activeFilters(t.filters)) {
    const zm = zoneMask(zr, { [k]: v });
    let any = false;
    for (let c = 0; c < zm.length && !any; c++) any = (zm[c] & travel[c]) === 1;
    if (!any) culprits.push(`${labels[k] ?? k} ≥ ${v}`);
  }
  if (culprits.length === 1) return `No area near ${t.label} meets ${culprits[0]}.`;
  if (culprits.length > 1) return `No area near ${t.label} meets ${culprits.join(" or ")}.`;
  return `No area near ${t.label} meets all of the deprivation filters at once.`;
}

/** Resample each target's mask onto one grid and AND/OR them. */
export function combineTargets(items: { grid: Grid; mask: Uint8Array }[], how: "all" | "any"): { grid: Grid; mask: Uint8Array } {
  const origin = items[0].grid.proj.origin;
  const proj = new LocalProjection(origin);
  // bounding boxes of each target grid in the common projection
  const boxes = items.map(({ grid }) => {
    const sw = proj.toXY(grid.proj.toLngLat(grid.x0, grid.y0));
    const ne = proj.toXY(grid.proj.toLngLat(grid.x0 + grid.w * grid.cellM, grid.y0 + grid.h * grid.cellM));
    return { minX: sw[0], minY: sw[1], maxX: ne[0], maxY: ne[1] };
  });
  const bbox =
    how === "all"
      ? boxes.reduce((a, b) => ({ minX: Math.max(a.minX, b.minX), minY: Math.max(a.minY, b.minY), maxX: Math.min(a.maxX, b.maxX), maxY: Math.min(a.maxY, b.maxY) }))
      : boxes.reduce(unionBBox);
  const minCell = Math.max(...items.map((i) => i.grid.cellM));
  if (bbox.maxX <= bbox.minX || bbox.maxY <= bbox.minY) {
    return { grid: new Grid(proj, minCell, 0, 0, 1, 1), mask: new Uint8Array(1) };
  }
  const grid = gridForBBox(proj, bbox, { minCellM: minCell, maxCells: MAX_CELLS });
  const mask = new Uint8Array(grid.size);
  for (let c = 0; c < grid.size; c++) {
    const ll = grid.cellCenter(c);
    let v = how === "all" ? 1 : 0;
    for (const { grid: g, mask: m } of items) {
      const tc = g.cellAt(...g.proj.toXY(ll));
      const inside = tc >= 0 ? m[tc] : 0;
      v = how === "all" ? v & inside : v | inside;
      if (how === "all" && !v) break;
    }
    mask[c] = v;
  }
  return { grid, mask };
}

export { EMPTY as EMPTY_MULTIPOLYGON };
