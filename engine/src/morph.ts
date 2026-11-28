/**
 * Morphological closing of a boolean grid mask: dilate by r, then erode by r. Fills gaps
 * narrower than ~2r between reachable corridors (the fields between two village roads)
 * without pushing the outer edge outwards. Distances use the same two-pass chamfer transform
 * as walking spread, so the whole thing is linear in the number of cells.
 */

import type { Grid } from "./grid";

/** Chamfer distance (metres) from every cell to the nearest cell where `inside` is true. */
export function distanceTo(inside: (c: number) => boolean, grid: Grid): Float32Array {
  const { w, h, cellM } = grid;
  const d = new Float32Array(w * h);
  for (let c = 0; c < d.length; c++) d[c] = inside(c) ? 0 : Infinity;
  const o = cellM;
  const g = cellM * Math.SQRT2;
  for (let j = 0; j < h; j++)
    for (let i = 0; i < w; i++) {
      const c = j * w + i;
      let v = d[c];
      if (i > 0 && d[c - 1] + o < v) v = d[c - 1] + o;
      if (j > 0) {
        if (d[c - w] + o < v) v = d[c - w] + o;
        if (i > 0 && d[c - w - 1] + g < v) v = d[c - w - 1] + g;
        if (i < w - 1 && d[c - w + 1] + g < v) v = d[c - w + 1] + g;
      }
      d[c] = v;
    }
  for (let j = h - 1; j >= 0; j--)
    for (let i = w - 1; i >= 0; i--) {
      const c = j * w + i;
      let v = d[c];
      if (i < w - 1 && d[c + 1] + o < v) v = d[c + 1] + o;
      if (j < h - 1) {
        if (d[c + w] + o < v) v = d[c + w] + o;
        if (i < w - 1 && d[c + w + 1] + g < v) v = d[c + w + 1] + g;
        if (i > 0 && d[c + w - 1] + g < v) v = d[c + w - 1] + g;
      }
      d[c] = v;
    }
  return d;
}

export function closeMask(mask: Uint8Array, grid: Grid, radiusM: number): Uint8Array {
  if (radiusM < grid.cellM) return mask;
  const toInside = distanceTo((c) => mask[c] === 1, grid);
  // dilated = within r of the mask; eroding = staying r away from anything outside the dilation
  // cells on the grid's edge count as "outside" unless reachable: beyond the grid is unknown
  const { w, h } = grid;
  const edge = (c: number) => c % w === 0 || c % w === w - 1 || c < w || c >= w * (h - 1);
  const toOutsideDilated = distanceTo((c) => toInside[c] > radiusM || (edge(c) && !mask[c]), grid);
  const out = new Uint8Array(mask.length);
  for (let c = 0; c < out.length; c++) out[c] = mask[c] || toOutsideDilated[c] > radiusM ? 1 : 0;
  return out;
}

/**
 * Fill enclosed holes (unreachable pockets fully surrounded by reachable cells) smaller than
 * maxAreaM2: the middle of a field between village roads, not a lake or a filtered-out estate.
 */
export function fillHoles(mask: Uint8Array, grid: Grid, maxAreaM2: number): Uint8Array {
  const maxCells = maxAreaM2 / (grid.cellM * grid.cellM);
  if (maxCells < 1) return mask;
  const { w, h } = grid;
  const out = mask.slice();
  const seen = new Uint8Array(mask.length);
  const stack: number[] = [];
  const comp: number[] = [];
  for (let start = 0; start < mask.length; start++) {
    if (mask[start] || seen[start]) continue;
    // flood the unreachable component containing `start`
    comp.length = 0;
    let touchesEdge = false;
    stack.push(start);
    seen[start] = 1;
    while (stack.length) {
      const c = stack.pop()!;
      comp.push(c);
      const i = c % w;
      const j = (c - i) / w;
      if (i === 0 || j === 0 || i === w - 1 || j === h - 1) touchesEdge = true;
      if (i > 0 && !mask[c - 1] && !seen[c - 1]) (seen[c - 1] = 1), stack.push(c - 1);
      if (i < w - 1 && !mask[c + 1] && !seen[c + 1]) (seen[c + 1] = 1), stack.push(c + 1);
      if (j > 0 && !mask[c - w] && !seen[c - w]) (seen[c - w] = 1), stack.push(c - w);
      if (j < h - 1 && !mask[c + w] && !seen[c + w]) (seen[c + w] = 1), stack.push(c + w);
    }
    if (!touchesEdge && comp.length <= maxCells) for (const c of comp) out[c] = 1;
  }
  return out;
}
