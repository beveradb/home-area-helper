import { expect, test } from "vitest";
import { LocalProjection } from "./geo";
import { Grid } from "./grid";
import { closeMask, distanceTo } from "./morph";

const grid = new Grid(new LocalProjection([0, 52]), 10, 0, 0, 100, 60);
const rect = (m: Uint8Array, x0: number, y0: number, x1: number, y1: number) => {
  for (let j = y0; j < y1; j++) for (let i = x0; i < x1; i++) m[j * grid.w + i] = 1;
};

test("distanceTo is ~euclidean", () => {
  const d = distanceTo((c) => c === 30 * grid.w + 50, grid);
  expect(d[30 * grid.w + 80]).toBeCloseTo(300, 0);
  expect(d[50 * grid.w + 70]).toBeGreaterThan(282);
  expect(d[50 * grid.w + 70]).toBeLessThan(300);
});

test("closing fills a narrow gap between two corridors but not a wide one, and doesn't grow the outside", () => {
  const m = new Uint8Array(grid.size);
  rect(m, 10, 10, 90, 14); // road A
  rect(m, 10, 20, 90, 24); // road B, 60 m away
  rect(m, 10, 45, 90, 49); // road C, 210 m from B
  const closed = closeMask(m, grid, 50);
  expect(closed[17 * grid.w + 50]).toBe(1); // gap between A and B filled
  expect(closed[35 * grid.w + 50]).toBe(0); // wide gap stays open
  expect(closed[5 * grid.w + 50]).toBe(0); // no growth outwards
  expect(closed[12 * grid.w + 95]).toBe(0); // or beyond the ends
  expect(closeMask(m, grid, 5)).toBe(m); // radius below a cell is a no-op
});
