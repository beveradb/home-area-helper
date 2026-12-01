import { describe, expect, test } from "vitest";
import { bboxOf, cellsSpanned, clipArea, MAX_PIECES, MAX_VERTICES, planLookup, pointInArea, simplifyArea, zoomByFor } from "./geometry";
import type { BBox } from "./types";

const square = (w: number, s: number, e: number, n: number) => [[w, s], [e, s], [e, n], [w, n], [w, s]];
const REGION: BBox = [-83.9, 31.6, -78, 35.7];

describe("cells", () => {
  test("a box is counted in cells of 0.05°, and an edge on a grid line doesn't pull in the next cell", () => {
    expect(cellsSpanned([-79.95, 32.75, -79.9, 32.8])).toBe(1);
    expect(cellsSpanned([-79.96, 32.76, -79.94, 32.79])).toBe(2);
    expect(cellsSpanned([-80.0, 32.7, -79.8, 32.9])).toBe(16);
    expect(cellsSpanned([-80.01, 32.7, -79.8, 32.9])).toBe(20);
  });
  test("zoomByFor brings any view down to one that always fits", () => {
    for (const view of [[-80.2, 32.6, -79.7, 32.95], [-80, 32.7, -79.84, 32.8], [-81, 32, -79, 34]] as BBox[]) {
      const by = zoomByFor(view);
      const k = 2 ** by;
      const cx = (view[0] + view[2]) / 2;
      const cy = (view[1] + view[3]) / 2;
      const after: BBox = [cx - (view[2] - view[0]) / 2 / k, cy - (view[3] - view[1]) / 2 / k, cx + (view[2] - view[0]) / 2 / k, cy + (view[3] - view[1]) / 2 / k];
      expect(cellsSpanned(after)).toBeLessThanOrEqual(16);
    }
    expect(zoomByFor([-79.95, 32.76, -79.9, 32.8])).toBe(0);
  });
});

describe("clipping an area to the view", () => {
  const area = [square(-80.0, 32.7, -79.9, 32.8)];

  test("the part in view comes back as one polygon inside the view", () => {
    const pieces = clipArea(area, [-79.95, 32.75, -79.8, 32.9]);
    expect(pieces).toHaveLength(1);
    expect(bboxOf(pieces[0][0])).toEqual([-79.95, 32.75, -79.9, 32.8]);
    expect(pieces[0][0][0]).toEqual(pieces[0][0].at(-1)); // closed
  });

  test("an area the view cuts in two gives two polygons, the larger first", () => {
    // a U shape: two arms joined along the bottom, the view covers only the arms
    const u = [[[-80.0, 32.7], [-79.9, 32.7], [-79.9, 32.8], [-79.93, 32.8], [-79.93, 32.73], [-79.98, 32.73], [-79.98, 32.8], [-80.0, 32.8], [-80.0, 32.7]]];
    const pieces = clipArea(u, [-80.1, 32.75, -79.8, 32.9]);
    expect(pieces).toHaveLength(2);
    expect(bboxOf(pieces[0][0])).toEqual([-79.93, 32.75, -79.9, 32.8]);
    expect(bboxOf(pieces[1][0])).toEqual([-80, 32.75, -79.98, 32.8]);
  });

  test("holes are kept, and a point in one is not in the area", () => {
    const holed = [square(-80.0, 32.7, -79.9, 32.8), square(-79.96, 32.74, -79.94, 32.76)];
    const pieces = clipArea(holed, [-80.1, 32.6, -79.8, 32.9]);
    expect(pieces[0]).toHaveLength(2);
    expect(pointInArea(-79.95, 32.75, holed)).toBe(false);
    expect(pointInArea(-79.92, 32.75, holed)).toBe(true);
    expect(pointInArea(-79.85, 32.75, holed)).toBe(false);
  });

  test("nothing in view, nothing to ask for", () => {
    expect(clipArea(area, [-79.5, 32.7, -79.4, 32.8])).toEqual([]);
    expect(planLookup(area, [-79.5, 32.7, -79.4, 32.8], REGION)).toEqual({ kind: "away" });
  });
});

describe("planning a lookup", () => {
  test("a small area in a wide view is asked for whole", () => {
    const plan = planLookup([square(-79.95, 32.76, -79.92, 32.8)], [-81, 32, -79, 34], REGION);
    expect(plan.kind).toBe("ok");
    if (plan.kind === "ok") expect(plan.pieces).toHaveLength(1);
  });

  test("a part in view wider than 16 cells means zoom in, and says whether the whole area would fit", () => {
    const big = [square(-80.4, 32.5, -79.8, 33.1)];
    const plan = planLookup(big, [-80.5, 32.4, -79.7, 33.2], REGION);
    expect(plan).toMatchObject({ kind: "wide", fitsArea: false });
    if (plan.kind === "wide") expect(plan.zoomBy).toBeGreaterThan(0);
    // the same area with only a corner in view is fine
    expect(planLookup(big, [-79.9, 33.0, -79.7, 33.2], REGION).kind).toBe("ok");
    // an area that would fit, seen in a view where another part of it... still fits
    const medium = [square(-80.0, 32.7, -79.85, 32.85)];
    expect(planLookup(medium, [-81, 32, -79, 34], REGION).kind).toBe("ok");
  });

  test("at most three pieces are asked for per move", () => {
    // a comb: five teeth joined below the view
    const teeth: number[][] = [[-80.0, 32.7]];
    for (let i = 0; i < 5; i++) {
      const x = -80.0 + i * 0.02;
      teeth.push([x, 32.8], [x + 0.01, 32.8], [x + 0.01, 32.72]);
      if (i < 4) teeth.push([x + 0.02, 32.72]);
    }
    teeth.push([-79.91, 32.7], [-80.0, 32.7]);
    const plan = planLookup([teeth], [-80.1, 32.75, -79.8, 32.9], REGION);
    expect(plan.kind).toBe("ok");
    if (plan.kind === "ok") expect(plan.pieces).toHaveLength(MAX_PIECES);
  });

  test("the request never leaves the region's box", () => {
    const edge = [square(-78.1, 33.8, -77.9, 33.9)]; // pokes out of the east side
    const plan = planLookup(edge, [-78.3, 33.7, -77.8, 34], REGION);
    expect(plan.kind).toBe("ok");
    if (plan.kind === "ok") expect(bboxOf(plan.pieces[0][0])[2]).toBeLessThan(-78);
  });
});

describe("simplifying", () => {
  test("a very detailed outline is brought within the vertex budget and stays closed", () => {
    const ring: number[][] = [];
    for (let i = 0; i < 6000; i++) {
      const a = (i / 6000) * Math.PI * 2;
      const r = 0.05 + 0.002 * Math.sin(a * 200);
      ring.push([-79.95 + r * Math.cos(a), 32.78 + r * Math.sin(a)]);
    }
    ring.push(ring[0]);
    const out = simplifyArea([ring]);
    expect(out[0].length).toBeLessThanOrEqual(MAX_VERTICES);
    expect(out[0].length).toBeGreaterThan(20);
    expect(out[0][0]).toEqual(out[0].at(-1));
    expect(JSON.stringify({ type: "Polygon", coordinates: out }).length).toBeLessThan(64 * 1024);
  });
  test("a simple outline is only rounded", () => {
    expect(simplifyArea([square(-80.000001, 32.7, -79.9, 32.8)])[0]).toEqual(square(-80, 32.7, -79.9, 32.8));
  });
});
