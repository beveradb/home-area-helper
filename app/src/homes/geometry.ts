/**
 * The part of an area that is in the map view, as polygons the listings service will accept:
 * one Polygon per request, inside the region, at most 16 cells of 0.05° and 2,000 vertices.
 */

import { simplifyRing } from "@homearea/engine";
import polygonClipping from "polygon-clipping";
import type { BBox } from "./types";

type Ring = number[][];
export type Rings = Ring[];

/** The service's grid: it fetches and caches by cells of this size (listings `cell_deg`). */
export const CELL_DEG = 0.05;
/** A request may cover at most this many cells (listings `max_cells`). */
export const MAX_CELLS = 16;
/** Ours is stricter than the service's 2,000, to leave room for the corners clipping adds. */
export const MAX_VERTICES = 1500;
/** Requests per map move: the largest pieces of the area in view. */
export const MAX_PIECES = 3;
/** A view no wider or taller than this always fits in 16 cells, wherever the grid lines fall. */
export const SAFE_SPAN_DEG = 3 * CELL_DEG;
/** Pieces smaller than this (about 20 m square) are slivers left by clipping. */
const MIN_PIECE_DEG2 = 4e-8;
const DP = 1e5;

const round = (v: number): number => Math.round(v * DP) / DP;

export function ringArea(ring: Ring): number {
  let a = 0;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) a += (ring[j][0] + ring[i][0]) * (ring[j][1] - ring[i][1]);
  return Math.abs(a) / 2;
}

export function bboxOf(ring: Ring): BBox {
  let w = Infinity;
  let s = Infinity;
  let e = -Infinity;
  let n = -Infinity;
  for (const [x, y] of ring) {
    if (x < w) w = x;
    if (x > e) e = x;
    if (y < s) s = y;
    if (y > n) n = y;
  }
  return [w, s, e, n];
}

/** How many grid cells a box spans. An edge lying on a grid line does not pull in the next cell. */
export function cellsSpanned([w, s, e, n]: BBox, cell = CELL_DEG): number {
  const eps = 1e-9;
  const across = Math.floor((e - eps) / cell) - Math.floor((w + eps) / cell) + 1;
  const up = Math.floor((n - eps) / cell) - Math.floor((s + eps) / cell) + 1;
  return Math.max(1, across) * Math.max(1, up);
}

export const fitsInOneRequest = (b: BBox): boolean => cellsSpanned(b) <= MAX_CELLS;

function inRing(x: number, y: number, ring: Ring): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** Inside the outer ring and in none of the holes. */
export function pointInArea(lon: number, lat: number, rings: Rings): boolean {
  if (!rings.length || !inRing(lon, lat, rings[0])) return false;
  for (let i = 1; i < rings.length; i++) if (inRing(lon, lat, rings[i])) return false;
  return true;
}

function tidy(ring: Ring): Ring {
  const out: Ring = [];
  for (const [x, y] of ring) {
    const p = [round(x), round(y)];
    const last = out[out.length - 1];
    if (!last || last[0] !== p[0] || last[1] !== p[1]) out.push(p);
  }
  if (out.length && (out[0][0] !== out[out.length - 1][0] || out[0][1] !== out[out.length - 1][1])) out.push([...out[0]]);
  return out;
}

const count = (rings: Rings): number => rings.reduce((a, r) => a + r.length, 0);

/**
 * An area's outline at about one-metre precision and within the vertex budget: detail is
 * dropped (10 m at first, then doubling) until it fits. Holes that simplify away are left out.
 */
export function simplifyArea(rings: Rings, maxVertices = MAX_VERTICES): Rings {
  let out = rings.map(tidy).filter((r) => r.length >= 4);
  for (let tol = 0.0001; count(out) > maxVertices && tol < 0.05; tol *= 2) {
    out = rings
      .map((r) => tidy(simplifyRing(r, tol) as Ring))
      .filter((r, i) => r.length >= 4 && (i === 0 || ringArea(r) > tol * tol));
  }
  return out;
}

function intersect(a: BBox, b: BBox): BBox | null {
  const w = Math.max(a[0], b[0]);
  const s = Math.max(a[1], b[1]);
  const e = Math.min(a[2], b[2]);
  const n = Math.min(a[3], b[3]);
  return w < e && s < n ? [w, s, e, n] : null;
}

const rectRing = ([w, s, e, n]: BBox): Ring => [
  [w, s],
  [e, s],
  [e, n],
  [w, n],
  [w, s],
];

/**
 * The pieces of an area inside a box, largest first. If the clipper cannot make sense of the
 * outline, the answer is the box itself where it overlaps the area (the caller keeps only the
 * homes that are really inside the area either way).
 */
export function clipArea(rings: Rings, box: BBox): Rings[] {
  const overlap = rings.length ? intersect(bboxOf(rings[0]), box) : null;
  if (!overlap) return [];
  let pieces: Rings[];
  try {
    pieces = polygonClipping.intersection([rings as [number, number][][]], [[rectRing(box) as [number, number][]]]) as Rings[];
  } catch {
    pieces = [[rectRing(overlap)]];
  }
  return pieces
    .map((p) => p.map(tidy).filter((r) => r.length >= 4))
    .filter((p) => p.length > 0 && ringArea(p[0]) >= MIN_PIECE_DEG2)
    .sort((a, b) => ringArea(b[0]) - ringArea(a[0]));
}

/** How many zoom levels (in quarter steps) bring a view down to a span that always fits one request. */
export function zoomByFor(view: BBox): number {
  const span = Math.max(view[2] - view[0], view[3] - view[1]);
  return Math.max(0, Math.ceil(Math.log2(span / (SAFE_SPAN_DEG * 0.98)) * 4) / 4);
}

export type Plan =
  /** none of the area is in view */
  | { kind: "away" }
  /** the part in view is more than one request may cover; `fitsArea`: the whole area would fit */
  | { kind: "wide"; fitsArea: boolean; centre: [number, number]; zoomBy: number }
  | { kind: "ok"; pieces: Rings[] };

/**
 * What to ask for, given an area (already simplified), the map view and the region's box.
 * At most `MAX_PIECES` polygons, each within the cell limit.
 */
export function planLookup(rings: Rings, view: BBox, regionBBox: BBox): Plan {
  // a hair inside the region, so rounding can't put a corner outside it
  const region: BBox = [regionBBox[0] + 1e-5, regionBBox[1] + 1e-5, regionBBox[2] - 1e-5, regionBBox[3] - 1e-5];
  const box = intersect(view, region);
  const pieces = box ? clipArea(rings, box) : [];
  if (!pieces.length) return { kind: "away" };
  const biggest = bboxOf(pieces[0][0]);
  if (!fitsInOneRequest(biggest)) {
    return {
      kind: "wide",
      fitsArea: fitsInOneRequest(bboxOf(rings[0])),
      centre: [(biggest[0] + biggest[2]) / 2, (biggest[1] + biggest[3]) / 2],
      zoomBy: zoomByFor(view),
    };
  }
  return { kind: "ok", pieces: pieces.filter((p) => fitsInOneRequest(bboxOf(p[0]))).slice(0, MAX_PIECES) };
}

/** True when `inner` lies wholly within `outer`. */
export const contains = (outer: BBox, inner: BBox): boolean => inner[0] >= outer[0] && inner[1] >= outer[1] && inner[2] <= outer[2] && inner[3] <= outer[3];

export const inBox = (lon: number, lat: number, b: BBox): boolean => lon >= b[0] && lon <= b[2] && lat >= b[1] && lat <= b[3];
