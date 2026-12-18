/**
 * Public transport travel times: arrive at the target by the arrive-by time using buses, trains,
 * trams and so on, walking at either end and between stops.
 *
 * Data (written by pipeline/hah/transit.py): every stop of the region ("HAHS") and, per layer,
 * tiles of *connections* (one vehicle running between two consecutive stops) of one ordinary
 * weekday's morning ("HAHT"), sorted latest arrival first.
 *
 * The search is a reverse Connection Scan: for every stop, the latest time you can be there and
 * still arrive at the target in time. Stops near the target start from the arrive-by time less
 * the walk to the target (the walk graph's own search). Connections are scanned latest arrival
 * first; one is usable if its trip is already usable (stay on board) or if you can get from where
 * it arrives in time; then its departure stop can be left from that late (less a minute to board),
 * and so can stops a short walk from it. Tiles are loaded as far out as each layer could carry
 * someone in the time left, and the scan is run again while that reaches new tiles.
 *
 * Travel time is the journey itself, door to door: the quickest that arrives in the last half hour
 * before the arrive-by time (Andrew, 2026-12-16: "what people generally mean"). Timing every journey
 * to the arrive-by time itself counted the wait after it: Peterborough to King's Cross, 59 minutes
 * on a train that gets in at 08:35, read 83. So the search is run for arrival times five minutes
 * apart and each stop keeps its shortest; waiting before and between vehicles always counts.
 */

import type { DataSource } from "./data";
import { haversineM, type LngLat, lonLatToTile, LocalProjection, tileKey, tilesWithin } from "./geo";
import { type BBoxM, emptyBBox, extendBBox, type Grid } from "./grid";
import type { TransitMode } from "./manifest";
import { spreadOnFoot, WALK_MS } from "./surface";

/** Connection categories, as pipeline/hah/transit.py numbers them. */
export const CAT = { bus: 1, coach: 2, rail: 3, metro: 4, tram: 5, ferry: 6, other: 7 } as const;
/** In a tile's category byte: no boarding at the departure stop / no alighting at the arrival stop (GTFS pickup_type / drop_off_type 1). */
export const NO_BOARD = 0x40;
export const NO_ALIGHT = 0x80;
const CAT_MASK = 0x3f;
/** What leaves from a station someone would cycle or drive to; buses and trams leave from the street. */
export const STATION_CATS: ReadonlySet<number> = new Set<number>([CAT.coach, CAT.rail, CAT.metro, CAT.ferry]);

export interface TransitLayerMeta {
  id: string;
  z: number;
  /** fastest a vehicle in this layer covers ground, as the crow flies (m/s) */
  maxSpeedMs: number;
  cats: number[];
}

export interface TransitTuning {
  /** longest walk to the first stop or from the last (seconds) */
  accessCapS: number;
  /** longest walk between two stops to change (metres, as the crow flies) */
  transferM: number;
  /** walking distance per metre as the crow flies, for walks between stops and to the first stop */
  detour: number;
  /** be at a stop this long before the vehicle leaves (seconds) */
  boardS: number;
  closeRadiusM: number;
  fillHolesM2: number;
  /** longest journey made on foot alone that a public transport mode counts (seconds; TravelTime counts 15 minutes) */
  walkOnlyCapS: number;
  /** a journey may arrive this long before the arrive-by time and not count the wait until it (seconds) */
  arriveSpanS: number;
  /** the arrival times tried in that span are this far apart: at most this much waiting is still counted */
  arriveStepS: number;
}

export const DEFAULT_TRANSIT_TUNING: TransitTuning = {
  accessCapS: 900,
  transferM: 400,
  detour: 1.3,
  boardS: 60,
  closeRadiusM: 80,
  fillHolesM2: 40_000,
  walkOnlyCapS: 900,
  arriveSpanS: 1800,
  arriveStepS: 300,
};

export interface TransitMeta {
  /** path of the stops file, relative to the region's root */
  stops: string;
  /** the day the timetables are for (YYYY-MM-DD) */
  date: string;
  /** seconds after midnight that connection times count from; times end at the arrive-by time */
  windowStartS: number;
  windowS: number;
  trips: number;
  layers: TransitLayerMeta[];
  /** the categories each offered mode may ride */
  modes: Partial<Record<TransitMode, number[]>>;
  tuning?: Partial<TransitTuning>;
}

export interface Stops {
  n: number;
  lon: Float64Array;
  lat: Float64Array;
}

export interface ConnTile {
  layer: number;
  z: number;
  x: number;
  y: number;
  m: number;
  depStop: Uint32Array;
  arrStop: Uint32Array;
  trip: Uint32Array;
  dep: Uint16Array;
  arr: Uint16Array;
  cat: Uint8Array;
}

function aligned(bytes: Uint8Array): Uint8Array {
  return bytes.byteOffset % 4 === 0 ? bytes : bytes.slice();
}

export function parseStops(bytes: Uint8Array): Stops {
  const buf = aligned(bytes);
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  if (String.fromCharCode(buf[0], buf[1], buf[2], buf[3]) !== "HAHS" || buf[4] !== 1) throw new Error("not a HAHS v1 file");
  const n = dv.getUint32(8, true);
  if (buf.byteLength !== 12 + n * 8) throw new Error("HAHS length mismatch");
  const lonE6 = new Int32Array(buf.buffer, buf.byteOffset + 12, n);
  const latE6 = new Int32Array(buf.buffer, buf.byteOffset + 12 + n * 4, n);
  const lon = new Float64Array(n);
  const lat = new Float64Array(n);
  for (let i = 0; i < n; i++) {
    lon[i] = lonE6[i] / 1e6;
    lat[i] = latE6[i] / 1e6;
  }
  return { n, lon, lat };
}

export function parseConnTile(bytes: Uint8Array): ConnTile {
  const buf = aligned(bytes);
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  if (String.fromCharCode(buf[0], buf[1], buf[2], buf[3]) !== "HAHT" || buf[4] !== 1) throw new Error("not a HAHT v1 tile");
  const layer = buf[5];
  const z = buf[6];
  const x = dv.getUint32(8, true);
  const y = dv.getUint32(12, true);
  const m = dv.getUint32(16, true);
  let off = buf.byteOffset + 20;
  const take = <T>(ctor: { new (b: ArrayBufferLike, o: number, l: number): T; BYTES_PER_ELEMENT: number }): T => {
    const a = new ctor(buf.buffer, off, m);
    off += m * ctor.BYTES_PER_ELEMENT;
    return a;
  };
  const t: ConnTile = {
    layer, z, x, y, m,
    depStop: take(Uint32Array),
    arrStop: take(Uint32Array),
    trip: take(Uint32Array),
    dep: take(Uint16Array),
    arr: take(Uint16Array),
    cat: take(Uint8Array),
  };
  if (off - buf.byteOffset !== buf.byteLength) throw new Error("HAHT tile length mismatch");
  return t;
}

/** A region's stops and the connection tiles loaded so far (kept for the session: they're small). */
export class TransitData {
  private stopsP: Promise<Stops> | null = null;
  private tiles = new Map<string, Promise<ConnTile | null>>();
  /** stops bucketed on a ~transfer-sized grid, for walks between stops */
  private buckets: Map<number, number[]> | null = null;
  private bucketDeg = { lon: 0, lat: 0 };
  private bucketRadiusM = 0;
  bytesLoaded = 0;

  constructor(
    private readonly ds: DataSource,
    readonly meta: TransitMeta,
  ) {}

  stops(): Promise<Stops> {
    if (!this.stopsP) {
      const p = this.ds.getBytes(this.meta.stops).then((b) => {
        if (!b) throw new Error("This region's public transport stops are missing.");
        this.bytesLoaded += b.byteLength;
        return parseStops(b);
      });
      p.catch(() => {
        if (this.stopsP === p) this.stopsP = null; // let the next search try again
      });
      this.stopsP = p;
    }
    return this.stopsP;
  }

  tile(layer: TransitLayerMeta, x: number, y: number): Promise<ConnTile | null> {
    const path = `transit/${layer.id}/${layer.z}/${x}/${y}.bin`;
    let p = this.tiles.get(path);
    if (!p) {
      p = this.ds.getBytes(path).then((b) => {
        if (!b) return null; // no stops there (sea, or outside the region)
        this.bytesLoaded += b.byteLength;
        return parseConnTile(b);
      });
      p.catch(() => this.tiles.delete(path));
      this.tiles.set(path, p);
    }
    return p;
  }

  /** Stops within `radiusM` of stop `s` (not `s` itself), with distances. */
  near(stops: Stops, s: number, radiusM: number, out: { stop: number; m: number }[]): void {
    if (!this.buckets || this.bucketRadiusM !== radiusM) {
      this.bucketRadiusM = radiusM;
      // buckets at least radiusM wide everywhere: sized at the region's furthest latitude from the equator
      let maxLat = 0;
      for (let i = 0; i < stops.n; i++) maxLat = Math.max(maxLat, Math.abs(stops.lat[i]));
      this.bucketDeg = { lat: radiusM / 111_195, lon: radiusM / (111_195 * Math.cos((Math.min(maxLat, 89) * Math.PI) / 180)) };
      this.buckets = new Map();
      for (let i = 0; i < stops.n; i++) {
        const k = bucketKey(stops.lon[i], stops.lat[i], this.bucketDeg);
        const b = this.buckets.get(k);
        if (b) b.push(i);
        else this.buckets.set(k, [i]);
      }
    }
    out.length = 0;
    const bx = Math.floor(stops.lon[s] / this.bucketDeg.lon);
    const by = Math.floor(stops.lat[s] / this.bucketDeg.lat);
    const here: LngLat = [stops.lon[s], stops.lat[s]];
    for (let dx = -1; dx <= 1; dx++)
      for (let dy = -1; dy <= 1; dy++) {
        const b = this.buckets.get((bx + dx) * 1_000_003 + (by + dy));
        if (!b) continue;
        for (const w of b) {
          if (w === s) continue;
          const m = haversineM(here, [stops.lon[w], stops.lat[w]]);
          if (m <= radiusM) out.push({ stop: w, m });
        }
      }
  }
}

function bucketKey(lon: number, lat: number, deg: { lon: number; lat: number }): number {
  return Math.floor(lon / deg.lon) * 1_000_003 + Math.floor(lat / deg.lat);
}

export interface TransitReach {
  mode: TransitMode;
  target: LngLat;
  limitS: number;
  /** per stop: seconds from being at the stop to arriving at the target, on the quickest journey that counts (Infinity: none) */
  need: Float32Array;
  /** the same for boarding a train, metro, ferry or coach there (Infinity: only buses or trams, or not in time) */
  stationNeed: Float32Array;
  stops: Stops;
  tuning: TransitTuning;
  bbox: BBoxM;
  /** connections scanned in the last pass, and passes run */
  scanned: number;
  passes: number;
  /** the pass limit stopped the search with tiles still to load: the area may be too small at its edges */
  truncated: boolean;
}

const NEVER = -1e9;
const MAX_PASSES = 4;

/**
 * Each stop's shortest journey by one mode. `egress(lon, lat)` gives the walk from a point to the
 * target in seconds (Infinity when it's further than a walk), from the walk graph's search.
 */
export async function computeTransitReach(
  data: TransitData,
  mode: TransitMode,
  target: LngLat,
  limitS: number,
  egress: (lon: number, lat: number) => number,
  tuning: TransitTuning = DEFAULT_TRANSIT_TUNING,
): Promise<TransitReach> {
  const meta = data.meta;
  const cats = new Set(meta.modes[mode] ?? []);
  const layers = meta.layers.filter((l) => l.cats.some((c) => cats.has(c)));
  const stops = await data.stops();
  // the arrival times tried, in the tiles' clock: the arrive-by time, then earlier ones
  const arrivals: number[] = [];
  for (let off = 0; off <= tuning.arriveSpanS && off < meta.windowS; off += tuning.arriveStepS) arrivals.push(meta.windowS - off);
  const A = arrivals[0];
  const earliestFor = (by: number) => by - Math.min(limitS, by);
  const earliest = earliestFor(arrivals[arrivals.length - 1]); // of all of them: what the tiles are read for
  const accessCap = Math.min(tuning.accessCapS, limitS);

  // stops a walk from the target
  const tau = new Int32Array(stops.n).fill(NEVER);
  const proj = new LocalProjection(target);
  for (let s = 0; s < stops.n; s++) {
    const [x, y] = proj.toXY([stops.lon[s], stops.lat[s]]);
    if (Math.abs(x) > accessCap * WALK_MS || Math.abs(y) > accessCap * WALK_MS) continue;
    const w = egress(stops.lon[s], stops.lat[s]);
    if (w <= accessCap) {
      tau[s] = Math.floor(A - w);
    }
  }
  const tauStart = tau.slice();

  const loaded = new Set<string>();
  const tiles: ConnTile[] = [];
  const want = (reached: Int32Array | null, from = earliest): { layer: TransitLayerMeta; x: number; y: number }[] => {
    const out: { layer: TransitLayerMeta; x: number; y: number }[] = [];
    const add = (layer: TransitLayerMeta, at: LngLat, leftS: number) => {
      if (leftS <= 0) return;
      for (const { x, y } of tilesWithin(at, leftS * layer.maxSpeedMs, layer.z)) {
        const k = `${layer.id}/${x}/${y}`;
        if (loaded.has(k)) continue;
        loaded.add(k);
        out.push({ layer, x, y });
      }
    };
    for (const layer of layers) {
      if (!reached) {
        add(layer, target, limitS);
        continue;
      }
      // from every stop reached, as far as the time left could carry someone (one tile key per
      // stop's own tile is enough to skip repeats cheaply)
      const seen = new Set<number>();
      for (let s = 0; s < stops.n; s++) {
        if (reached[s] === NEVER) continue;
        const left = reached[s] - from;
        const r = left * layer.maxSpeedMs;
        const t = lonLatToTile(stops.lon[s], stops.lat[s], layer.z);
        const key = tileKey(t.x, t.y) * 64 + Math.min(63, Math.floor(r / 5000));
        if (seen.has(key)) continue;
        seen.add(key);
        add(layer, [stops.lon[s], stops.lat[s]], left);
      }
    }
    return out;
  };

  let todo = want(null);
  let passes = 0;
  let scanned = 0;
  const nearBuf: { stop: number; m: number }[] = [];
  const walkFactor = tuning.detour / WALK_MS;
  const tripOK = new Uint8Array(meta.trips);
  // the latest time someone can board a vehicle at each stop (what areas are drawn from: a walk to a
  // stop near where you board, then on to it, is the first walk and keeps to its cap)
  const board = new Int32Array(stops.n);
  const need = new Float32Array(stops.n).fill(Infinity);
  const stationBoard = new Int32Array(stops.n);
  const stationNeed = new Float32Array(stops.n).fill(Infinity);
  while (todo.length && passes < MAX_PASSES) {
    const got = await Promise.all(todo.map((t) => data.tile(t.layer, t.x, t.y)));
    for (const t of got) if (t) tiles.push(t);
    passes++;
    todo = [];
    scanned = 0;
    // sorted once: the order is the same whenever the journey has to arrive
    const c = gather(tiles, cats, earliest);
    need.fill(Infinity);
    stationNeed.fill(Infinity);
    for (const by of arrivals) {
      const from = earliestFor(by);
      for (let s = 0; s < stops.n; s++) tau[s] = tauStart[s] === NEVER ? NEVER : tauStart[s] - (A - by);
      board.fill(NEVER);
      stationBoard.fill(NEVER);
      tripOK.fill(0);
      for (let j = c.n - 1; j >= 0; j--) {
        const i = c.order[j];
        const trip = c.trip[i];
        const flags = c.flags[i];
        if (!tripOK[trip]) {
          // getting off here: allowed, and in time to go on from where it arrives
          if (flags & NO_ALIGHT || c.arr[i] > tau[c.arrStop[i]]) continue;
          tripOK[trip] = 1;
        }
        if (flags & NO_BOARD) continue; // ride through, but no one gets on here
        const u = c.depStop[i];
        const cand = c.dep[i] - tuning.boardS;
        if (cand < from) continue;
        if (cand > board[u]) board[u] = cand;
        if (cand > stationBoard[u] && STATION_CATS.has(c.cat[i])) stationBoard[u] = cand;
        if (cand <= tau[u]) continue;
        tau[u] = cand;
        data.near(stops, u, tuning.transferM, nearBuf);
        for (const { stop: w, m } of nearBuf) {
          const t = Math.floor(cand - m * walkFactor);
          if (t > tau[w] && t >= from) tau[w] = t;
        }
      }
      scanned += c.n;
      for (let s = 0; s < stops.n; s++) {
        if (stationBoard[s] !== NEVER && by - stationBoard[s] <= limitS) stationNeed[s] = Math.min(stationNeed[s], by - stationBoard[s]);
        if (board[s] === NEVER) continue; // walking alone is the walk mode's area, added by the query
        const n = by - board[s];
        if (n <= limitS && n < need[s]) need[s] = n;
      }
      todo.push(...want(tau, from));
    }
  }

  const bbox = emptyBBox();
  extendBBox(bbox, 0, 0);
  for (let s = 0; s < stops.n; s++) {
    if (need[s] === Infinity) continue;
    const pad = Math.min(accessCap, limitS - need[s]) * (WALK_MS / tuning.detour);
    const [x, y] = proj.toXY([stops.lon[s], stops.lat[s]]);
    extendBBox(bbox, x - pad, y - pad);
    extendBBox(bbox, x + pad, y + pad);
  }
  return { mode, target, limitS, need, stationNeed, stops, tuning, bbox, scanned, passes, truncated: todo.length > 0 };
}

interface Gathered {
  n: number;
  depStop: Uint32Array;
  arrStop: Uint32Array;
  trip: Uint32Array;
  dep: Uint16Array;
  arr: Uint16Array;
  cat: Uint8Array;
  /** NO_BOARD | NO_ALIGHT */
  flags: Uint8Array;
  /** indices, by arrival then departure ascending: scan it backwards */
  order: Uint32Array;
}

/** The connections a mode may ride, from every loaded tile, in scan order. */
export function gather(tiles: ConnTile[], cats: Set<number>, earliest: number): Gathered {
  let total = 0;
  for (const t of tiles) for (let i = 0; i < t.m; i++) if (cats.has(t.cat[i] & CAT_MASK) && t.dep[i] >= earliest) total++;
  const g: Gathered = {
    n: total,
    depStop: new Uint32Array(total),
    arrStop: new Uint32Array(total),
    trip: new Uint32Array(total),
    dep: new Uint16Array(total),
    arr: new Uint16Array(total),
    cat: new Uint8Array(total),
    flags: new Uint8Array(total),
    order: new Uint32Array(total),
  };
  let k = 0;
  for (const t of tiles)
    for (let i = 0; i < t.m; i++) {
      if (!cats.has(t.cat[i] & CAT_MASK) || t.dep[i] < earliest) continue;
      g.depStop[k] = t.depStop[i];
      g.arrStop[k] = t.arrStop[i];
      g.trip[k] = t.trip[i];
      g.dep[k] = t.dep[i];
      g.arr[k] = t.arr[i];
      g.cat[k] = t.cat[i] & CAT_MASK;
      g.flags[k] = t.cat[i] & (NO_BOARD | NO_ALIGHT);
      k++;
    }
  if (total < 2 ** 21) {
    // one number per connection: (arrival, departure) in the high bits, the index in the low 21
    const keys = new Float64Array(total);
    for (let i = 0; i < total; i++) keys[i] = (g.arr[i] * 65536 + g.dep[i]) * 2 ** 21 + i;
    keys.sort();
    for (let i = 0; i < total; i++) g.order[i] = keys[i] % 2 ** 21;
  } else {
    const idx = Array.from({ length: total }, (_, i) => i);
    idx.sort((a, b) => g.arr[a] - g.arr[b] || g.dep[a] - g.dep[b]);
    g.order.set(idx);
  }
  return g;
}

/**
 * Seconds to the target from every cell by public transport alone (walking to the first stop
 * as the crow flies, at walking speed over the detour factor); combine with the walk-only times
 * for the whole mode. `limitS` may be lower than the reach's.
 */
export function rasterizeTransit(reach: TransitReach, grid: Grid, limitS: number = reach.limitS): Float32Array {
  if (limitS > reach.limitS) throw new Error("rasterizeTransit: limit exceeds the computed reach");
  const out = new Float32Array(grid.size).fill(Infinity);
  const { stops, need } = reach;
  for (let s = 0; s < stops.n; s++) {
    const n = need[s];
    if (n > limitS) continue;
    const [x, y] = grid.proj.toXY([stops.lon[s], stops.lat[s]]);
    const c = grid.cellAt(x, y);
    if (c >= 0 && n < out[c]) out[c] = n;
  }
  spreadOnFoot(out, grid, Math.min(reach.tuning.accessCapS, limitS), limitS, WALK_MS / reach.tuning.detour);
  return out;
}

/** Minutes from a point to the target (for tests and tools): best stop within the access walk. */
export function transitSecondsAt(reach: TransitReach, at: LngLat): number {
  let best = Infinity;
  const { stops, need, tuning } = reach;
  const walkFactor = tuning.detour / WALK_MS;
  for (let s = 0; s < stops.n; s++) {
    if (need[s] === Infinity) continue;
    const w = haversineM(at, [stops.lon[s], stops.lat[s]]) * walkFactor;
    if (w > tuning.accessCapS) continue;
    best = Math.min(best, need[s] + w);
  }
  return best;
}
