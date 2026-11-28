/**
 * Deprivation zones on the query grid: decode the zones vector tiles covering a grid,
 * rasterise each zone (even-odd fill, so holes stay holes) into a zone-index raster, then turn
 * filters into a mask cheaply (a lookup per zone), which keeps filter sliders interactive.
 */

import { PbfReader } from "pbf";
import { VectorTile } from "@mapbox/vector-tile";
import { type LngLat, lonLatToTile } from "./geo";
import type { Grid } from "./grid";

/** Anything that returns raw (decompressed) MVT bytes for z/x/y, e.g. a PMTiles archive. */
export interface ZoneTileSource {
  getTile(z: number, x: number, y: number): Promise<Uint8Array | null>;
}

export type Nation = string;

export interface ZoneInfo {
  code: string;
  name: string;
  nat: Nation;
  deciles: Record<string, number>;
}

export interface ZoneRaster {
  zoneIndex: Int32Array; // -1 = no zone (sea, outside the region)
  zones: ZoneInfo[];
  tilesRead: number;
}

export const ZONE_LAYER = "zones";
const NON_INDICATOR = new Set(["c", "n", "nat"]);

/** Coarser grids read lower-zoom (pre-simplified) tiles: fewer bytes, same answer at that resolution. */
export function zoneZoomForCell(cellM: number, maxZoom = 12, minZoom = 8): number {
  const z = cellM <= 30 ? 12 : cellM <= 60 ? 11 : cellM <= 120 ? 10 : cellM <= 240 ? 9 : 8;
  return Math.max(minZoom, Math.min(maxZoom, z));
}

function tileToLngLat(z: number, x: number, y: number, px: number, py: number, extent: number): LngLat {
  const n = 2 ** z;
  const lon = ((x + px / extent) / n) * 360 - 180;
  const yy = (y + py / extent) / n;
  const lat = (Math.atan(Math.sinh(Math.PI * (1 - 2 * yy))) * 180) / Math.PI;
  return [lon, lat];
}

export async function loadZonesForGrid(src: ZoneTileSource, grid: Grid, opts: { maxZoom?: number } = {}): Promise<ZoneRaster> {
  const z = zoneZoomForCell(grid.cellM, opts.maxZoom);
  const sw = grid.proj.toLngLat(grid.x0, grid.y0);
  const ne = grid.proj.toLngLat(grid.x0 + grid.w * grid.cellM, grid.y0 + grid.h * grid.cellM);
  const a = lonLatToTile(sw[0], sw[1], z);
  const b = lonLatToTile(ne[0], ne[1], z);
  const coords: [number, number][] = [];
  for (let x = Math.min(a.x, b.x); x <= Math.max(a.x, b.x); x++)
    for (let y = Math.min(a.y, b.y); y <= Math.max(a.y, b.y); y++) coords.push([x, y]);
  const tiles = await Promise.all(coords.map(([x, y]) => src.getTile(z, x, y)));

  const zoneIndex = new Int32Array(grid.size).fill(-1);
  const zones: ZoneInfo[] = [];
  const byCode = new Map<string, number>();
  const proj = grid.proj;
  let tilesRead = 0;
  tiles.forEach((bytes, ti) => {
    if (!bytes) return;
    tilesRead++;
    const [tx, ty] = coords[ti];
    const layer = new VectorTile(new PbfReader(bytes)).layers[ZONE_LAYER];
    if (!layer) return;
    for (let f = 0; f < layer.length; f++) {
      const feat = layer.feature(f);
      if (feat.type !== 3) continue; // polygons only
      const p = feat.properties as Record<string, string | number>;
      const code = String(p.c);
      let idx = byCode.get(code);
      if (idx === undefined) {
        const deciles: Record<string, number> = {};
        for (const [k, v] of Object.entries(p)) if (!NON_INDICATOR.has(k) && typeof v === "number") deciles[k] = v;
        idx = zones.length;
        zones.push({ code, name: String(p.n ?? code), nat: String(p.nat ?? ""), deciles });
        byCode.set(code, idx);
      }
      const rings = feat.loadGeometry().map((ring) =>
        ring.map((pt) => {
          const [x, y] = proj.toXY(tileToLngLat(z, tx, ty, pt.x, pt.y, layer.extent));
          return [(x - grid.x0) / grid.cellM, (y - grid.y0) / grid.cellM] as [number, number];
        }),
      );
      fillEvenOdd(rings, grid.w, grid.h, zoneIndex, idx);
    }
  });
  return { zoneIndex, zones, tilesRead };
}

/**
 * Scanline fill of a set of rings (in grid cell units) with the even-odd rule: a cell is inside
 * when its centre is enclosed by an odd number of rings. Writes `value` into `out`.
 */
export function fillEvenOdd(rings: [number, number][][], w: number, h: number, out: Int32Array, value: number): void {
  let minY = Infinity;
  let maxY = -Infinity;
  for (const r of rings) for (const [, y] of r) {
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  const j0 = Math.max(0, Math.ceil(minY - 0.5));
  const j1 = Math.min(h - 1, Math.floor(maxY - 0.5));
  const xs: number[] = [];
  for (let j = j0; j <= j1; j++) {
    const yc = j + 0.5;
    xs.length = 0;
    for (const r of rings) {
      for (let k = 0, n = r.length; k < n; k++) {
        const [x1, y1] = r[k];
        const [x2, y2] = r[(k + 1) % n];
        if ((y1 <= yc && y2 > yc) || (y2 <= yc && y1 > yc)) xs.push(x1 + ((yc - y1) / (y2 - y1)) * (x2 - x1));
      }
    }
    xs.sort((p, q) => p - q);
    for (let k = 0; k + 1 < xs.length; k += 2) {
      const i0 = Math.max(0, Math.ceil(xs[k] - 0.5));
      const i1 = Math.min(w - 1, Math.floor(xs[k + 1] - 0.5));
      for (let i = i0; i <= i1; i++) out[j * w + i] = value;
    }
  }
}

export type Filters = Record<string, number>;

/** Active filters only (value > 0). */
export function activeFilters(filters: Filters): [string, number][] {
  return Object.entries(filters).filter(([, v]) => v > 0);
}

/**
 * Which zones pass every filter. A zone whose nation doesn't publish a filtered indicator
 * fails that filter: we can't claim it meets a threshold we have no data for.
 */
export function zonePasses(zones: ZoneInfo[], filters: Filters): Uint8Array {
  const active = activeFilters(filters);
  const pass = new Uint8Array(zones.length);
  zones.forEach((z, i) => {
    pass[i] = active.every(([k, min]) => z.deciles[k] !== undefined && z.deciles[k] >= min) ? 1 : 0;
  });
  return pass;
}

/** 1 where the cell's zone passes every filter. With no active filters, every cell passes. */
export function zoneMask(zr: ZoneRaster, filters: Filters): Uint8Array {
  const mask = new Uint8Array(zr.zoneIndex.length);
  if (activeFilters(filters).length === 0) return mask.fill(1);
  const pass = zonePasses(zr.zones, filters);
  for (let c = 0; c < mask.length; c++) {
    const zi = zr.zoneIndex[c];
    mask[c] = zi >= 0 ? pass[zi] : 0;
  }
  return mask;
}
