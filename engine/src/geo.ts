/** Geodesy helpers shared by the engine. Coordinates are always [lon, lat] (GeoJSON order). */

export type LngLat = [number, number];

export const EARTH_R = 6_371_008.8;
const RAD = Math.PI / 180;

export function haversineM(a: LngLat, b: LngLat): number {
  const p1 = a[1] * RAD;
  const p2 = b[1] * RAD;
  const dp = p2 - p1;
  const dl = (b[0] - a[0]) * RAD;
  const h = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
  return 2 * EARTH_R * Math.asin(Math.min(1, Math.sqrt(h)));
}

/**
 * Equirectangular projection around an origin, in metres. Accurate to well under 1% within
 * ~150 km of the origin at British latitudes, which covers every query the app allows.
 */
export class LocalProjection {
  readonly kx: number;
  readonly ky: number;
  constructor(readonly origin: LngLat) {
    this.ky = EARTH_R * RAD;
    this.kx = this.ky * Math.cos(origin[1] * RAD);
  }
  toXY(p: LngLat): [number, number] {
    return [(p[0] - this.origin[0]) * this.kx, (p[1] - this.origin[1]) * this.ky];
  }
  toLngLat(x: number, y: number): LngLat {
    return [this.origin[0] + x / this.kx, this.origin[1] + y / this.ky];
  }
}

export interface TileXY {
  x: number;
  y: number;
}

export function lonLatToTile(lon: number, lat: number, z: number): TileXY {
  const n = 2 ** z;
  const x = Math.floor(((lon + 180) / 360) * n);
  const latR = Math.max(-85.0511, Math.min(85.0511, lat)) * RAD;
  const y = Math.floor(((1 - Math.log(Math.tan(latR) + 1 / Math.cos(latR)) / Math.PI) / 2) * n);
  return { x: Math.min(n - 1, Math.max(0, x)), y: Math.min(n - 1, Math.max(0, y)) };
}

/** All tiles at zoom z intersecting the bounding box of a circle. */
export function tilesWithin(center: LngLat, radiusM: number, z: number): TileXY[] {
  const proj = new LocalProjection(center);
  const sw = proj.toLngLat(-radiusM, -radiusM);
  const ne = proj.toLngLat(radiusM, radiusM);
  const a = lonLatToTile(sw[0], sw[1], z);
  const b = lonLatToTile(ne[0], ne[1], z);
  const out: TileXY[] = [];
  for (let x = Math.min(a.x, b.x); x <= Math.max(a.x, b.x); x++)
    for (let y = Math.min(a.y, b.y); y <= Math.max(a.y, b.y); y++) out.push({ x, y });
  return out;
}

export const tileKey = (x: number, y: number): number => x * 65536 + y;
export const tileKeyXY = (key: number): TileXY => ({ x: Math.floor(key / 65536), y: key % 65536 });
