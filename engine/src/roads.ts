/**
 * Road graph tiles ("HAHR" v1, written by pipeline/hah/roads/tiles.py) and a lazily loaded
 * multi-tile graph. Nodes are addressed by a single number: slot * 2^22 + local index.
 */

import type { DataSource } from "./data";
import { tileKey, tileKeyXY } from "./geo";

export type RoadMode = "walk" | "cycle" | "drive";
export const FOREIGN_BIT = 0x8000_0000;
export const SLOT_SHIFT = 4_194_304; // 2^22 nodes per tile max

export interface RoadTile {
  mode: number;
  z: number;
  x: number;
  y: number;
  n: number;
  m: number;
  lonE6: Int32Array;
  latE6: Int32Array;
  inOffset: Uint32Array;
  srcRef: Uint32Array;
  foreignTile: Uint32Array;
  foreignIndex: Uint32Array;
  costDs: Uint16Array;
  cls: Uint8Array;
  flags: Uint8Array;
}

export function parseRoadTile(bytes: Uint8Array): RoadTile {
  // Copy if the view isn't 4-byte aligned (typed-array views require alignment).
  const buf = bytes.byteOffset % 4 === 0 ? bytes : bytes.slice();
  const dv = new DataView(buf.buffer, buf.byteOffset, buf.byteLength);
  const magic = String.fromCharCode(buf[0], buf[1], buf[2], buf[3]);
  if (magic !== "HAHR" || buf[4] !== 1) throw new Error("not a HAHR v1 tile");
  const mode = buf[5];
  const z = buf[6];
  const x = dv.getUint32(8, true);
  const y = dv.getUint32(12, true);
  const n = dv.getUint32(16, true);
  const m = dv.getUint32(20, true);
  const f = dv.getUint32(24, true);
  let off = buf.byteOffset + 28;
  const take = <T>(ctor: { new (b: ArrayBufferLike, o: number, l: number): T; BYTES_PER_ELEMENT: number }, count: number): T => {
    const arr = new ctor(buf.buffer, off, count);
    off += count * ctor.BYTES_PER_ELEMENT;
    return arr;
  };
  const tile: RoadTile = {
    mode, z, x, y, n, m,
    lonE6: take(Int32Array, n),
    latE6: take(Int32Array, n),
    inOffset: take(Uint32Array, n + 1),
    srcRef: take(Uint32Array, m),
    foreignTile: take(Uint32Array, f),
    foreignIndex: take(Uint32Array, f),
    costDs: take(Uint16Array, m),
    cls: take(Uint8Array, m),
    flags: take(Uint8Array, n),
  };
  if (off - buf.byteOffset !== buf.byteLength) throw new Error("HAHR tile length mismatch");
  return tile;
}

/** Loads road tiles on demand and resolves cross-tile references. */
export class TiledGraph {
  readonly tiles: RoadTile[] = [];
  private readonly slotByKey = new Map<number, number>();
  private readonly missing = new Set<number>(); // tiles that don't exist (sea, outside region)
  bytesLoaded = 0;

  constructor(
    private readonly ds: DataSource,
    readonly mode: RoadMode,
    readonly z: number,
  ) {}

  slotOf(key: number): number | undefined {
    return this.slotByKey.get(key);
  }

  isKnown(key: number): boolean {
    return this.slotByKey.has(key) || this.missing.has(key);
  }

  async ensureTiles(keys: Iterable<number>): Promise<void> {
    const todo = [...new Set(keys)].filter((k) => !this.isKnown(k));
    const loaded = await Promise.all(
      todo.map(async (k) => {
        const { x, y } = tileKeyXY(k);
        const bytes = await this.ds.getBytes(`roads/${this.mode}/${this.z}/${x}/${y}.bin`);
        return [k, bytes] as const;
      }),
    );
    for (const [k, bytes] of loaded) {
      if (!bytes) {
        this.missing.add(k);
        continue;
      }
      this.bytesLoaded += bytes.byteLength;
      const t = parseRoadTile(bytes);
      this.slotByKey.set(k, this.tiles.length);
      this.tiles.push(t);
    }
  }

  lon(id: number): number {
    return this.tiles[Math.floor(id / SLOT_SHIFT)].lonE6[id % SLOT_SHIFT] / 1e6;
  }
  lat(id: number): number {
    return this.tiles[Math.floor(id / SLOT_SHIFT)].latE6[id % SLOT_SHIFT] / 1e6;
  }

  /** Key of the tile a slot came from. */
  keyOfSlot(slot: number): number {
    const t = this.tiles[slot];
    return tileKey(t.x, t.y);
  }
}
