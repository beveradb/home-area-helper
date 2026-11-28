/** Douglas-Peucker simplification for closed rings in planar (metre) coordinates. */

import type { Position } from "geojson";

function perpDist(p: Position, a: Position, b: Position): number {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const len2 = dx * dx + dy * dy;
  if (len2 === 0) return Math.hypot(p[0] - a[0], p[1] - a[1]);
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len2));
  return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
}

function dp(pts: Position[], tol: number, first: number, last: number, keep: Uint8Array): void {
  // iterative to avoid deep recursion on long rings
  const stack: [number, number][] = [[first, last]];
  while (stack.length) {
    const [f, l] = stack.pop()!;
    let maxD = 0;
    let idx = -1;
    for (let i = f + 1; i < l; i++) {
      const d = perpDist(pts[i], pts[f], pts[l]);
      if (d > maxD) {
        maxD = d;
        idx = i;
      }
    }
    if (idx >= 0 && maxD > tol) {
      keep[idx] = 1;
      stack.push([f, idx], [idx, l]);
    }
  }
}

/**
 * Simplify a closed ring (first point == last point). The ring is split at the vertex farthest
 * from its first point so both halves are simplified as open polylines and the ring stays
 * closed. Returns at least a triangle (4 positions) when the input has one.
 */
export function simplifyRing(ring: Position[], tol: number): Position[] {
  const closed = ring.length > 1 && ring[0][0] === ring[ring.length - 1][0] && ring[0][1] === ring[ring.length - 1][1];
  const pts = closed ? ring.slice(0, -1) : ring.slice();
  const n = pts.length;
  if (n <= 3 || tol <= 0) return closed ? ring : [...pts, pts[0]];
  let far = 0;
  let farD = -1;
  for (let i = 1; i < n; i++) {
    const d = Math.hypot(pts[i][0] - pts[0][0], pts[i][1] - pts[0][1]);
    if (d > farD) {
      farD = d;
      far = i;
    }
  }
  const loop = [...pts, pts[0]];
  const keep = new Uint8Array(loop.length);
  keep[0] = keep[far] = keep[loop.length - 1] = 1;
  dp(loop, tol, 0, far, keep);
  dp(loop, tol, far, loop.length - 1, keep);
  let out = loop.filter((_, i) => keep[i]);
  if (out.length < 4) {
    // keep a triangle: add the point farthest from the first-far chord
    let best = -1;
    let bestD = -1;
    for (let i = 1; i < n; i++) {
      if (i === far) continue;
      const d = perpDist(pts[i], pts[0], pts[far]);
      if (d > bestD) {
        bestD = d;
        best = i;
      }
    }
    out = best < far ? [pts[0], pts[best], pts[far], pts[0]] : [pts[0], pts[far], pts[best], pts[0]];
  }
  return out;
}
