/**
 * A whole search. Three independent, optional criteria, ANDed:
 * - commute: per target, the cells reachable by any chosen mode within its time (inside its
 *   radius limits); targets combined with AND ("all targets") or OR ("any target");
 * - neighbourhood: deprivation deciles (per zone) and walkability (per 100 m cell);
 * - an extent: around a place, or a box such as the map view. A search needs targets or an
 *   extent (or both) so it knows where to look.
 * The result is vectorised for display and portal links.
 *
 * Road searches and area rasters are memoised, so changing a filter or shortening a time
 * re-uses earlier work and only re-runs the cheap mask and contour steps.
 */

import type { MultiPolygon } from "geojson";
import { type AreaInfo, describeAreas, labelAreas, meanWalkability, type TimeRaster } from "./areas";
import { contourMask, maskToPolygonsM, polygonAreaM2, polygonsToLngLat } from "./contour";
import type { DataSource } from "./data";
import { haversineM, type LngLat, LocalProjection } from "./geo";
import { type BBoxM, emptyBBox, Grid, gridForBBox, unionBBox } from "./grid";
import { LRU } from "./lru";
import { closeMask, fillHoles } from "./morph";
import { ROAD_MODES, type Mode, type RegionManifest, type TransitMode } from "./manifest";
import type { RoadMode } from "./roads";
import { computeStationReach, type StationAccess, type StationRide } from "./station";
import { computeReach, DEFAULT_TUNING, type ModeTuning, rasterizeReach, type Reach, WALK_MS } from "./surface";
import {
  computeTransitReach,
  DEFAULT_TRANSIT_TUNING,
  rasterizeTransit,
  TransitData,
  type TransitReach,
  type TransitTuning,
} from "./transit";
import {
  activeFilters,
  type Filters,
  loadWalkabilityForGrid,
  loadZonesForGrid,
  type ZoneRaster,
  type ZoneTileSource,
  walkMask,
  zoneMask,
} from "./zones";

export interface TargetQuery {
  at: LngLat;
  label: string;
  /** minutes per mode; 0/undefined = not used */
  modes: Partial<Record<Mode, number>>;
  /** used when no mode is set (metres) */
  fallbackRadiusM: number;
  /** optional cap on distance from the target (metres) */
  maxRadiusM?: number | null;
  /** public transport: how to get from home to the station (absent: on foot). Walking to any stop always counts too. */
  toStation?: StationAccess;
}

/** Where to look when there's no commute (and a limit when there is). */
export type Extent =
  | { kind: "circle"; at: LngLat; radiusM: number; label: string }
  | { kind: "bbox"; bbox: [number, number, number, number]; label: string };

export interface AreaFilters {
  /** minimum decile per indicator (0/absent = off) */
  deprivation: Filters;
  /** minimum walkability score, a multiple of the band step (0/absent = off) */
  walkability?: number;
}

export interface Query {
  targets: TargetQuery[];
  combine: "all" | "any";
  extent?: Extent | null;
  filters: AreaFilters;
}

export interface TargetResult {
  label: string;
  at: LngLat;
  modes: Partial<Record<Mode, MultiPolygon>>;
  area: MultiPolygon;
  areaKm2: number;
  warnings: string[];
}

/** What one point is like against each part of the last search: the answer to "why not here?". */
export interface PointFacts {
  at: LngLat;
  /** inside one of the result's areas */
  inResult: boolean;
  combine: "all" | "any";
  /** one per place to get to, in the search's order */
  targets: {
    label: string;
    /** this target counts the point as within reach (its area, holes filled, max radius) */
    ok: boolean;
    /** per way of travelling: minutes from the point (null: more than the limit, or no road near) */
    modes: { mode: Mode; limitMin: number; minutes: number | null }[];
    /** set when the target has a max radius and the point is beyond it */
    beyondRadius?: boolean;
  }[];
  /** where the search was limited to, if it was */
  extent: { label: string; inside: boolean } | null;
  /** the deprivation zone here: its name and deciles (null: no zone data at this point) */
  zone: { name: string; nat: string; deciles: Record<string, number> } | null;
  /** walkability score band here (null: none, or the region has no walkability) */
  walkability: number | null;
  /** the neighbourhood filters the search used */
  filters: AreaFilters;
}

export interface QueryResult {
  targets: TargetResult[];
  /** the extent's outline, when the search had one */
  extent: MultiPolygon | null;
  /** areas inside the commute/extent that the neighbourhood filters removed (null when no filters) */
  excluded: MultiPolygon | null;
  result: MultiPolygon;
  areaKm2: number;
  parts: number;
  /** one entry per polygon of `result`, largest first */
  areas: AreaInfo[];
  warnings: string[];
  /** Why the result is empty, in plain words (only set when it is) */
  emptyBecause?: string;
  /**
   * When the neighbourhood filters emptied it: where ("near Leeds station") and each filter that no
   * reachable area meets ("walkability" or an indicator id, with its level), so the app can say it
   * in the region's own words ("Deprivation: best 10%") rather than as thresholds
   */
  emptyFilters?: { where: string; filters: { id: string; level: number }[] };
  stats: { ms: number; bytes: number; cells: number };
}

/** Largest extent searched without a target (radius, or longest side of a box). */
export const MAX_EXTENT_RADIUS_M = 50 * 1609.344;
export const MAX_EXTENT_SIDE_M = 160_000;

const MAX_CELLS = 2_500_000;
/**
 * A town is timed from the best spot this near its middle (`minutesAt`; half a mile). The question is
 * whether it could be a commuter town: Peterborough's middle is a nine minute walk from its station,
 * which put it at 62 minutes from King's Cross when much of its centre is under an hour.
 */
const MINUTES_AT_M = 800;
const EMPTY: MultiPolygon = { type: "MultiPolygon", coordinates: [] };

export class QueryEngine {
  // Bounded: each reach holds its graph tiles and distances (tens of MB for long drives), each
  // zone raster up to ~10 MB. Enough for a few targets x modes while sliders move.
  private reaches = new LRU<string, Promise<Reach>>(8);
  private zoneRasters = new LRU<string, Promise<ZoneRaster>>(4);
  private walkRasters = new LRU<string, Promise<Uint8Array>>(4);
  private tuning: Record<RoadMode, ModeTuning>;
  private transitData: TransitData | null;
  private transitTuning: TransitTuning;
  private transitReaches = new LRU<string, Promise<TransitReach>>(4);
  private stationReaches = new LRU<string, Promise<Reach>>(2);

  constructor(
    private readonly ds: DataSource,
    private readonly zoneSrc: ZoneTileSource,
    readonly manifest: RegionManifest,
    private readonly walkSrc: ZoneTileSource | null = null,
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
    this.transitData = manifest.transit ? new TransitData(ds, manifest.transit) : null;
    this.transitTuning = { ...DEFAULT_TRANSIT_TUNING, ...(manifest.transit?.tuning ?? {}) };
  }

  /** Can this region answer a search by this mode? */
  usable(m: Mode): boolean {
    if ((ROAD_MODES as string[]).includes(m)) return this.manifest.modes[m]?.enabled !== false;
    return !!this.manifest.modes[m]?.enabled && !!this.manifest.transit?.modes[m as TransitMode]?.length && !!this.transitData;
  }

  private transitReach(mode: TransitMode, at: LngLat, limitS: number): Promise<{ transit: TransitReach; walk: Reach }> {
    const key = `${mode}|${at[0].toFixed(6)}|${at[1].toFixed(6)}`;
    const existing = this.transitReaches.get(key);
    // an earlier search that failed is simply done again
    const p = existing?.then((r) => (r.limitS >= limitS ? r : null), () => null) ?? Promise.resolve(null);
    const data = this.transitData!;
    const tuning = this.transitTuning;
    const walk = this.reach("walk", at, limitS);
    const next = p.then(async (r) => {
      if (r) return r;
      const w = await walk;
      // the walk from stops near the target, from the walk graph's own search
      const cap = Math.min(tuning.accessCapS, limitS);
      const half = cap * WALK_MS + 100;
      const proj = new LocalProjection(at);
      const eg = gridForBBox(proj, { minX: -half, minY: -half, maxX: half, maxY: half }, { minCellM: 20, maxCells: 250_000 });
      const secs = rasterizeReach(w, eg, Math.min(w.limitS, cap));
      const before = data.bytesLoaded;
      const tr = await computeTransitReach(data, mode, at, limitS, (lon, lat) => {
        const c = eg.cellAt(...proj.toXY([lon, lat]));
        return c >= 0 ? secs[c] : Infinity;
      }, tuning);
      this.bytesLoaded += data.bytesLoaded - before;
      return tr;
    });
    this.transitReaches.set(key, next);
    next.catch(() => this.transitReaches.delete(key));
    return Promise.all([next, walk]).then(([transit, walk]) => ({ transit, walk }));
  }

  /** The ride to every station of a transit search, kept with it. */
  private stationReach(how: StationRide, mode: TransitMode, at: LngLat, transit: TransitReach): Promise<Reach> {
    const key = `${how}|${mode}|${at[0].toFixed(6)}|${at[1].toFixed(6)}|${transit.limitS}`;
    let p = this.stationReaches.get(key);
    if (!p) {
      p = computeStationReach(this.ds, this.manifest.roads, how, transit, transit.limitS, this.tuning[how]).then((r) => {
        this.bytesLoaded += r.graph.bytesLoaded;
        return r;
      });
      this.stationReaches.set(key, p);
      p.catch(() => this.stationReaches.delete(key));
    }
    return p;
  }

  /**
   * Minutes from each point to a target by its quickest mode (null: over the mode's limit, or no
   * way there), for comparing towns: from the quickest spot within `MINUTES_AT_M` of each. The last search's answer,
   * and what `explain` says of it, are left alone.
   */
  async minutesAt(t: TargetQuery, points: LngLat[]): Promise<(number | null)[]> {
    const { grid, times } = await this.runTarget(t);
    const r = Math.ceil(MINUTES_AT_M / grid.cellM);
    return points.map((p) => {
      const [x, y] = grid.proj.toXY(p);
      let best = Infinity;
      for (let dx = -r; dx <= r; dx++)
        for (let dy = -r; dy <= r; dy++) {
          if (Math.hypot(dx, dy) * grid.cellM > MINUTES_AT_M && (dx || dy)) continue;
          const c = grid.cellAt(x + dx * grid.cellM, y + dy * grid.cellM);
          if (c < 0) continue;
          for (const { secs, limitS } of times) if (secs[c] <= limitS && secs[c] < best) best = secs[c];
        }
      return best < Infinity ? Math.max(1, Math.round(best / 60)) : null;
    });
  }

  /** The last result's grid and cell labels, kept for `areaWalkability`. */
  private last: { grid: Grid; labels: Int32Array; n: number } | null = null;
  /** The last search and its per-target rasters, kept for `explain`. */
  private lastRun: {
    q: Query;
    per: { grid: Grid; mask: Uint8Array; times: { mode: Mode; secs: Float32Array; limitS: number }[] }[];
  } | null = null;

  /**
   * How one point measures up against the last search: journey times to each place, inside the
   * chosen area or not, its deprivation deciles and walkability. Zones and walkability are read
   * for a small patch around the point (not the result's cached rasters, which stay warm).
   */
  async explain(at: LngLat): Promise<PointFacts | null> {
    const run = this.lastRun;
    const last = this.last;
    if (!run) return null;
    const { q } = run;
    let inResult = false;
    if (last) {
      const [x, y] = last.grid.proj.toXY(at);
      const c = last.grid.cellAt(x, y);
      inResult = c >= 0 && last.labels[c] >= 0;
    }
    const targets = q.targets.map((t, i) => {
      const p = run.per[i];
      const [x, y] = p.grid.proj.toXY(at);
      const c = p.grid.cellAt(x, y);
      const modes = p.times.map((tm) => {
        const s = c >= 0 ? tm.secs[c] : Infinity;
        return { mode: tm.mode, limitMin: Math.round(tm.limitS / 60), minutes: Number.isFinite(s) && s <= tm.limitS * 1.5 ? Math.max(1, Math.round(s / 60)) : null };
      });
      const beyondRadius = !!t.maxRadiusM && Math.hypot(x, y) > t.maxRadiusM;
      return { label: t.label, ok: c >= 0 && p.mask[c] === 1, modes, ...(beyondRadius ? { beyondRadius } : {}) };
    });
    const extent = q.extent ? { label: q.extent.label, inside: pointInExtent(at, q.extent) } : null;
    // a 90 m patch: enough to read the zone and walkability band under the point
    const proj = new LocalProjection(at);
    const patch = gridForBBox(proj, { minX: -45, minY: -45, maxX: 45, maxY: 45 }, { minCellM: 30, maxCells: 16 });
    const mid = patch.cellAt(0, 0);
    let zone: PointFacts["zone"] = null;
    try {
      const zr = await loadZonesForGrid(this.zoneSrc, patch, { maxZoom: this.manifest.zones.maxzoom });
      const zi = mid >= 0 ? zr.zoneIndex[mid] : -1;
      if (zi >= 0) {
        const z = zr.zones[zi];
        zone = { name: z.name, nat: z.nat, deciles: z.deciles };
      }
    } catch {
      zone = null; // said as "no data here"
    }
    let walkability: number | null = null;
    const wm = this.manifest.walkability;
    if (wm && this.walkSrc) {
      try {
        const bands = await loadWalkabilityForGrid(this.walkSrc, patch, { maxZoom: wm.maxzoom, layer: wm.layer });
        walkability = mid >= 0 && bands[mid] > 0 ? bands[mid] : null;
      } catch {
        walkability = null;
      }
    }
    return { at, inResult, combine: q.combine, targets, extent, zone, walkability, filters: q.filters };
  }

  /**
   * Mean walkability of each area of the last result, indexed like `result.coordinates`.
   * Separate from `run` so a commute-only search isn't held up fetching walkability tiles.
   */
  async areaWalkability(): Promise<(number | null)[] | null> {
    const last = this.last;
    const meta = this.manifest.walkability;
    if (!last || !meta || !this.walkSrc) return null;
    const bands = await this.walkability(last.grid);
    return meanWalkability(last.labels, bands, last.n, meta.step);
  }

  /** Bytes fetched so far for road graphs (zones are fetched through the shared PMTiles reader). */
  bytesLoaded = 0;

  private reach(mode: RoadMode, at: LngLat, limitS: number): Promise<Reach> {
    const key = `${mode}|${at[0].toFixed(6)}|${at[1].toFixed(6)}`;
    const existing = this.reaches.get(key);
    // one search at a longer limit answers every shorter limit
    // an earlier search that failed is simply done again
    const p = existing?.then((r) => (r.limitS >= limitS ? r : null), () => null) ?? Promise.resolve(null);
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

  private walkability(grid: Grid): Promise<Uint8Array> {
    const key = `${grid.proj.origin.join(",")}|${grid.cellM}|${grid.x0}|${grid.y0}|${grid.w}|${grid.h}`;
    let p = this.walkRasters.get(key);
    if (!p) {
      const meta = this.manifest.walkability!;
      p = loadWalkabilityForGrid(this.walkSrc!, grid, { maxZoom: meta.maxzoom, layer: meta.layer });
      this.walkRasters.set(key, p);
      p.catch(() => this.walkRasters.delete(key));
    }
    return p;
  }

  async run(q: Query): Promise<QueryResult> {
    const t0 = performance.now();
    const extent = q.extent ?? null;
    if (!q.targets.length && !extent) throw new Error("Add a place you need to get to, or choose an area to search.");
    // the cap protects target-less searches; with targets an extent only narrows the result
    if (extent) checkExtent(extent, q.targets.length === 0);
    const warnings: string[] = [];
    const walkMin = q.filters.walkability ?? 0;
    if (walkMin > 0 && (!this.manifest.walkability || !this.walkSrc))
      warnings.push("Walkability isn't available for this region yet, so it was left out.");

    const per = await Promise.all(q.targets.map((t) => this.runTarget(t)));
    let cells = per.reduce((a, p) => a + p.grid.size, 0);
    let emptyBecause = per.find((p) => p.emptyBecause)?.emptyBecause;
    let emptyFilters: QueryResult["emptyFilters"];

    // 1. The commute area (targets combined), or the extent alone, on one grid.
    let grid: Grid;
    let mask: Uint8Array;
    if (per.length === 1) ({ grid, mask } = per[0]);
    else if (per.length > 1) {
      ({ grid, mask } = combineTargets(per.map((p) => ({ grid: p.grid, mask: p.mask })), q.combine));
      cells += grid.size;
      if (!emptyBecause && q.combine === "all" && !mask.some((v) => v))
        emptyBecause = "No place meets every target at once. Try longer times, fewer filters, or “any target”.";
    } else {
      grid = gridForExtent(extent!);
      mask = new Uint8Array(grid.size).fill(1);
      cells += grid.size;
    }

    // 2. The extent limits the commute area (or is the whole area when there are no targets).
    let extentPoly: MultiPolygon | null = null;
    if (extent) {
      const em = extentMask(grid, extent);
      extentPoly = extentOutline(extent);
      const before = mask.some((v) => v);
      mask = and(mask, em);
      if (before && !mask.some((v) => v) && !emptyBecause) emptyBecause = `Nothing within reach is inside ${extent.label}.`;
    }

    // 3. Neighbourhood filters, on the same grid.
    const dep = activeFilters(q.filters.deprivation ?? {});
    const useWalk = walkMin > 0 && !!this.manifest.walkability && !!this.walkSrc;
    let excluded: MultiPolygon | null = null;
    if (dep.length || useWalk) {
      const area = mask;
      let pass: Uint8Array = new Uint8Array(grid.size).fill(1);
      let zr: ZoneRaster | null = null;
      let bands: Uint8Array | null = null;
      if (dep.length) {
        zr = await this.zones(grid);
        pass = and(pass, zoneMask(zr, q.filters.deprivation));
      }
      if (useWalk) {
        bands = await this.walkability(grid);
        pass = and(pass, walkMask(bands, walkMin));
      }
      const ex = new Uint8Array(grid.size);
      for (let c = 0; c < ex.length; c++) ex[c] = area[c] & (pass[c] ^ 1);
      excluded = contourMask(ex, grid);
      mask = and(area, pass);
      if (area.some((v) => v) && !mask.some((v) => v) && !emptyBecause) {
        const where = describeWhere(q, extent);
        const culprits: { id: string; level: number }[] = [];
        emptyBecause = explainFilters(zr, bands, q.filters, area, this.manifest, where, culprits);
        if (culprits.length) emptyFilters = { where, filters: culprits };
      }
    }

    const polys = maskToPolygonsM(mask, grid);
    const result = polygonsToLngLat(polys, grid);
    const areaKm2 = polys.reduce((a, p) => a + polygonAreaM2(p), 0) / 1e6;
    const parts = polys.length;
    const labels = labelAreas(polys, grid);
    this.last = { grid, labels, n: parts };
    this.lastRun = { q, per: per.map((p) => ({ grid: p.grid, mask: p.mask, times: p.times })) };
    const times: TimeRaster[] = per.flatMap((p, target) => p.times.map((t) => ({ ...t, target, grid: p.grid })));
    const areas = describeAreas(polys, grid, labels, times);
    if (!parts && !emptyBecause) emptyBecause = "The area left after all limits is too small to show.";
    return {
      targets: per.map((p) => p.result),
      extent: extentPoly,
      excluded,
      result,
      areaKm2,
      parts,
      areas,
      warnings,
      ...(parts ? {} : { emptyBecause, ...(emptyFilters ? { emptyFilters } : {}) }),
      stats: { ms: Math.round(performance.now() - t0), bytes: this.bytesLoaded, cells },
    };
  }

  private async runTarget(t: TargetQuery) {
    const warnings: string[] = [];
    const proj = new LocalProjection(t.at);
    const modes = (Object.entries(t.modes) as [Mode, number][]).filter(([, min]) => min > 0);
    for (const [m] of modes)
      if (!this.usable(m)) warnings.push(`${this.manifest.modes[m]?.label ?? m} isn't available yet, so it was left out.`);
    const usable = modes.filter(([m]) => this.usable(m));

    // each mode: how far it reaches, and how to write its times onto the target's grid
    type Item = { mode: Mode; min: number; bbox: BBoxM; raster: (g: Grid, limitS: number) => Float32Array; closeRadiusM: number; fillHolesM2: number };
    const items: Item[] = await Promise.all(
      usable.map(async ([m, min]): Promise<Item> => {
        if ((ROAD_MODES as string[]).includes(m)) {
          const r = await this.reach(m as RoadMode, t.at, min * 60);
          const tn = this.tuning[m as RoadMode];
          return { mode: m, min, bbox: r.bbox, raster: (g, l) => rasterizeReach(r, g, l), closeRadiusM: tn.closeRadiusM, fillHolesM2: tn.fillHolesM2 };
        }
        const { transit, walk } = await this.transitReach(m as TransitMode, t.at, min * 60);
        if (transit.truncated)
          warnings.push(`${this.manifest.modes[m]?.label ?? m}: the furthest journeys may be missing, so the area may be a little small at its edges.`);
        const tn = this.transitTuning;
        const how = t.toStation && t.toStation !== "walk" && this.usable(t.toStation) ? t.toStation : null;
        const all = how ? await this.stationReach(how, m as TransitMode, t.at, transit) : null;
        const ride = all?.settled ? all : null; // no station in time (a bus search): as on foot
        // a shape drawn along roads is closed as that mode's own is
        const shape = how && ride ? this.tuning[how] : tn;
        const bbox = unionBBox(walk.bbox, transit.bbox);
        return {
          mode: m,
          min,
          bbox: ride ? unionBBox(bbox, ride.bbox) : bbox,
          // walking all the way counts too
          raster: (g, l) => {
            const a = rasterizeTransit(transit, g, l);
            const b = rasterizeReach(walk, g, Math.min(l, walk.limitS, tn.walkOnlyCapS));
            for (let c = 0; c < a.length; c++) if (b[c] < a[c]) a[c] = b[c];
            if (ride) {
              const r = rasterizeReach(ride, g, l);
              for (let c = 0; c < a.length; c++) if (r[c] < a[c]) a[c] = r[c];
            }
            return a;
          },
          closeRadiusM: shape.closeRadiusM,
          fillHolesM2: shape.fillHolesM2,
        };
      }),
    );
    let bbox: BBoxM = emptyBBox();
    for (const it of items) bbox = unionBBox(bbox, it.bbox);
    const fallback = items.length === 0;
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
    const times: { mode: Mode; secs: Float32Array; limitS: number }[] = [];
    for (const it of items) {
      const limitS = it.min * 60;
      const secs = it.raster(grid, limitS);
      times.push({ mode: it.mode, secs, limitS });
      let mm: Uint8Array = new Uint8Array(grid.size);
      for (let c = 0; c < mm.length; c++) if (secs[c] <= limitS) mm[c] = 1;
      mm = fillHoles(closeMask(mm, grid, it.closeRadiusM), grid, it.fillHolesM2);
      modePolys[it.mode] = contourMask(mm, grid);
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

    const polys = maskToPolygonsM(mask, grid);
    const areaKm2 = polys.reduce((a, p) => a + polygonAreaM2(p), 0) / 1e6;
    const result: TargetResult = { label: t.label, at: t.at, modes: modePolys, area: polygonsToLngLat(polys, grid), areaKm2, warnings };
    return { grid, mask, polys, result, emptyBecause, times };
  }
}

function checkExtent(e: Extent, capSize: boolean): void {
  if (e.kind === "circle") {
    if (!(e.radiusM > 0)) throw new Error("Choose how far around the place to search.");
    if (capSize && e.radiusM > MAX_EXTENT_RADIUS_M) throw new Error("That search area is too big: choose up to 50 miles around a place.");
  } else {
    const [w, s, east, n] = e.bbox;
    const width = haversineM([w, (s + n) / 2], [east, (s + n) / 2]);
    const height = haversineM([w, s], [w, n]);
    if (!(width > 0 && height > 0)) throw new Error("The search area is empty.");
    if (capSize && Math.max(width, height) > MAX_EXTENT_SIDE_M) throw new Error("That area is too big to search in one go: zoom in to about the size of a county.");
  }
}

function pointInExtent(at: LngLat, e: Extent): boolean {
  if (e.kind === "circle") return haversineM(at, e.at) <= e.radiusM;
  const [w, s, east, n] = e.bbox;
  return at[0] >= w && at[0] <= east && at[1] >= s && at[1] <= n;
}

function extentCentre(e: Extent): LngLat {
  return e.kind === "circle" ? e.at : [(e.bbox[0] + e.bbox[2]) / 2, (e.bbox[1] + e.bbox[3]) / 2];
}

function extentBBoxM(e: Extent, proj: LocalProjection): BBoxM {
  if (e.kind === "circle") {
    const [cx, cy] = proj.toXY(e.at);
    return { minX: cx - e.radiusM, minY: cy - e.radiusM, maxX: cx + e.radiusM, maxY: cy + e.radiusM };
  }
  const sw = proj.toXY([e.bbox[0], e.bbox[1]]);
  const ne = proj.toXY([e.bbox[2], e.bbox[3]]);
  return { minX: sw[0], minY: sw[1], maxX: ne[0], maxY: ne[1] };
}

/** A grid covering the extent alone (target-less searches). Coarser for bigger areas. */
export function gridForExtent(e: Extent): Grid {
  const proj = new LocalProjection(extentCentre(e));
  return gridForBBox(proj, extentBBoxM(e, proj), { padM: 100, minCellM: 15, maxCells: MAX_CELLS });
}

export function extentMask(grid: Grid, e: Extent): Uint8Array {
  const m = new Uint8Array(grid.size);
  if (e.kind === "circle") {
    const [cx, cy] = grid.proj.toXY(e.at);
    const r2 = e.radiusM * e.radiusM;
    for (let c = 0; c < grid.size; c++) {
      const [x, y] = grid.cellCenterXY(c);
      if ((x - cx) ** 2 + (y - cy) ** 2 <= r2) m[c] = 1;
    }
    return m;
  }
  const [w, s, east, n] = e.bbox;
  for (let c = 0; c < grid.size; c++) {
    const [lon, lat] = grid.cellCenter(c);
    if (lon >= w && lon <= east && lat >= s && lat <= n) m[c] = 1;
  }
  return m;
}

function extentOutline(e: Extent): MultiPolygon {
  if (e.kind === "bbox") {
    const [w, s, east, n] = e.bbox;
    return { type: "MultiPolygon", coordinates: [[[[w, s], [east, s], [east, n], [w, n], [w, s]]]] };
  }
  const proj = new LocalProjection(e.at);
  const ring: [number, number][] = [];
  for (let i = 0; i <= 96; i++) {
    const a = (i / 96) * 2 * Math.PI;
    ring.push(proj.toLngLat(Math.cos(a) * e.radiusM, Math.sin(a) * e.radiusM));
  }
  return { type: "MultiPolygon", coordinates: [[ring]] };
}

function describeWhere(q: Query, extent: Extent | null): string {
  if (q.targets.length === 1) return `near ${q.targets[0].label}`;
  if (q.targets.length > 1) return "within reach";
  return extent ? `in ${extent.label}` : "here";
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
function explainFilters(
  zr: ZoneRaster | null,
  bands: Uint8Array | null,
  f: AreaFilters,
  area: Uint8Array,
  m: RegionManifest,
  where: string,
  out: { id: string; level: number }[] = [],
): string {
  const labels = Object.fromEntries(m.zones.indicators.map((i) => [i.id, i.label]));
  const culprits: string[] = [];
  const meets = (pass: Uint8Array) => {
    for (let c = 0; c < pass.length; c++) if (pass[c] & area[c]) return true;
    return false;
  };
  if (zr)
    for (const [k, v] of activeFilters(f.deprivation))
      if (!meets(zoneMask(zr, { [k]: v }))) {
        culprits.push(`${labels[k] ?? k} ≥ ${v}`);
        out.push({ id: k, level: v });
      }
  if (bands && f.walkability && !meets(walkMask(bands, f.walkability))) {
    culprits.push(`walkability ≥ ${f.walkability}`);
    out.push({ id: "walkability", level: f.walkability });
  }
  if (culprits.length === 1) return `No area ${where} meets ${culprits[0]}.`;
  if (culprits.length > 1) return `No area ${where} meets ${culprits.join(" or ")}.`;
  return `No area ${where} meets all of the ${m.locale === "en-US" ? "neighborhood" : "neighbourhood"} filters at once.`;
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
