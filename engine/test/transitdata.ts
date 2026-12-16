/** Transit files made by hand for tests, in the formats pipeline/hah/transit.py writes. */
import type { LngLat } from "../src/geo";

export type Conn = [dep: number, arr: number, depT: number, arrT: number, trip: number, cat: number];

export function stopsBytes(stops: LngLat[]): Uint8Array {
  const b = new Uint8Array(12 + stops.length * 8);
  const dv = new DataView(b.buffer);
  b.set([72, 65, 72, 83, 1]);
  dv.setUint32(8, stops.length, true);
  stops.forEach(([lon, lat], i) => {
    dv.setInt32(12 + i * 4, Math.round(lon * 1e6), true);
    dv.setInt32(12 + stops.length * 4 + i * 4, Math.round(lat * 1e6), true);
  });
  return b;
}

export function connTileBytes(layer: number, z: number, x: number, y: number, conns: Conn[]): Uint8Array {
  const sorted = [...conns].sort((a, b) => b[3] - a[3] || b[2] - a[2]);
  const m = sorted.length;
  const b = new Uint8Array(20 + m * 17);
  const dv = new DataView(b.buffer);
  b.set([72, 65, 72, 84, 1, layer, z, 0]);
  dv.setUint32(8, x, true);
  dv.setUint32(12, y, true);
  dv.setUint32(16, m, true);
  sorted.forEach((c, i) => {
    dv.setUint32(20 + i * 4, c[0], true);
    dv.setUint32(20 + m * 4 + i * 4, c[1], true);
    dv.setUint32(20 + m * 8 + i * 4, c[4], true);
    dv.setUint16(20 + m * 12 + i * 2, c[2], true);
    dv.setUint16(20 + m * 14 + i * 2, c[3], true);
    b[20 + m * 16 + i] = c[5];
  });
  return b;
}
