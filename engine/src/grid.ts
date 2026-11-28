/** A regular metre grid in a local projection, row 0 at the south edge. */

import { LocalProjection, type LngLat } from "./geo";

export interface BBoxM {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

export class Grid {
  readonly w: number;
  readonly h: number;
  constructor(
    readonly proj: LocalProjection,
    readonly cellM: number,
    readonly x0: number, // metres, west edge
    readonly y0: number, // metres, south edge
    w: number,
    h: number,
  ) {
    this.w = Math.max(1, w);
    this.h = Math.max(1, h);
  }

  get size(): number {
    return this.w * this.h;
  }

  /** Cell column/row containing projected point (x, y), or -1 when outside. */
  cellAt(x: number, y: number): number {
    const i = Math.floor((x - this.x0) / this.cellM);
    const j = Math.floor((y - this.y0) / this.cellM);
    if (i < 0 || j < 0 || i >= this.w || j >= this.h) return -1;
    return j * this.w + i;
  }

  cellCenterXY(idx: number): [number, number] {
    const i = idx % this.w;
    const j = Math.floor(idx / this.w);
    return [this.x0 + (i + 0.5) * this.cellM, this.y0 + (j + 0.5) * this.cellM];
  }

  cellCenter(idx: number): LngLat {
    const [x, y] = this.cellCenterXY(idx);
    return this.proj.toLngLat(x, y);
  }

  /** Grid corner (i, j) in [0..w] x [0..h] to lon/lat (used when vectorising contours). */
  cornerToLngLat(i: number, j: number): LngLat {
    return this.proj.toLngLat(this.x0 + i * this.cellM, this.y0 + j * this.cellM);
  }
}

/** Smallest cell size such that the padded bbox fits within maxCells, never finer than minCellM. */
export function gridForBBox(
  proj: LocalProjection,
  bbox: BBoxM,
  opts: { padM?: number; minCellM?: number; maxCells?: number } = {},
): Grid {
  const pad = opts.padM ?? 0;
  const minCell = opts.minCellM ?? 20;
  const maxCells = opts.maxCells ?? 2_500_000;
  const minX = bbox.minX - pad;
  const minY = bbox.minY - pad;
  const width = bbox.maxX - bbox.minX + 2 * pad;
  const height = bbox.maxY - bbox.minY + 2 * pad;
  const cell = Math.max(minCell, Math.sqrt((width * height) / maxCells));
  const w = Math.ceil(width / cell);
  const h = Math.ceil(height / cell);
  return new Grid(proj, cell, minX, minY, w, h);
}

export function emptyBBox(): BBoxM {
  return { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
}

export function extendBBox(b: BBoxM, x: number, y: number): void {
  if (x < b.minX) b.minX = x;
  if (x > b.maxX) b.maxX = x;
  if (y < b.minY) b.minY = y;
  if (y > b.maxY) b.maxY = y;
}

export function unionBBox(a: BBoxM, b: BBoxM): BBoxM {
  return {
    minX: Math.min(a.minX, b.minX),
    minY: Math.min(a.minY, b.minY),
    maxX: Math.max(a.maxX, b.maxX),
    maxY: Math.max(a.maxY, b.maxY),
  };
}
