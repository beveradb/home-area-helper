import { describe, expect, test } from "vitest";
import { direction, placeEdgeLabels, type Px } from "./edgeLabels";

const square = (x0: number, y0: number, x1: number, y1: number): Px[] => [
  [x0, y0],
  [x1, y0],
  [x1, y1],
  [x0, y1],
  [x0, y0],
];

describe("labels on the edges of the why layers", () => {
  test("the first label goes up, the next ones round the clock", () => {
    expect(direction(0, 4)[1]).toBeCloseTo(-1);
    expect(direction(1, 4)[0]).toBeCloseTo(1);
    expect(direction(2, 4)[1]).toBeCloseTo(1);
  });

  test("a label sits on its shape's edge, the side it is pulled to", () => {
    const spots = placeEdgeLabels([{ id: "a", rings: [square(100, 100, 900, 700)] }], { width: 1000, height: 800 });
    expect(spots.a?.[1]).toBe(100); // the top edge
  });

  test("only edges in view count; a shape with none in view gets no label", () => {
    const spots = placeEdgeLabels(
      [
        { id: "big", rings: [square(-500, 300, 1500, 2000)] },
        { id: "gone", rings: [square(-900, -900, -100, -100)] },
      ],
      { width: 1000, height: 800 },
    );
    expect(spots.big?.[1]).toBe(300); // its top edge, the part on screen
    expect(spots.gone).toBeNull();
  });

  test("two shapes with the same edge don't put their labels on top of each other", () => {
    const ring = square(200, 200, 800, 600);
    const spots = placeEdgeLabels(
      [
        { id: "a", rings: [ring] },
        { id: "b", rings: [ring] },
      ],
      { width: 1000, height: 800 },
    );
    const [a, b] = [spots.a!, spots.b!];
    expect(Math.abs(a[0] - b[0]) > 150 || Math.abs(a[1] - b[1]) > 34).toBe(true);
  });
});

describe("labels when zoomed in or partly covered", () => {
  test("a side far longer than the screen still gets its label where it crosses the screen", () => {
    const huge = square(-400_000, 300, 400_000, 900_000);
    expect(placeEdgeLabels([{ id: "a", rings: [huge] }], { width: 1000, height: 800 }).a?.[1]).toBeCloseTo(300);
  });

  test("no label under something covering the map", () => {
    const spots = placeEdgeLabels([{ id: "a", rings: [square(100, 100, 900, 700)] }], { width: 1000, height: 800, avoid: { x0: 0, y0: 0, x1: 1000, y1: 400 } });
    expect(spots.a![1]).toBeGreaterThan(400);
  });
});

test("a label goes on a shape's big part, not on a small island further out", () => {
  const island = square(880, 380, 900, 400); // far right, tiny
  const main = square(300, 200, 700, 600);
  const spots = placeEdgeLabels([{ id: "x", rings: [main] }, { id: "a", rings: [main, island] }], { width: 1000, height: 800 });
  expect(spots.a![0]).toBeLessThanOrEqual(700); // pulled right, but onto the big part's edge
});

test("a label keeps off every pin it is given, not just the sheet", () => {
  // where the label goes with nothing in the way; then a pin there
  const free = placeEdgeLabels([{ id: "a", rings: [square(200, 200, 800, 600)] }], { width: 1000, height: 800, box: { w: 180, h: 36 } }).a!;
  const pin = { x0: free[0] - 20, y0: free[1] - 20, x1: free[0] + 20, y1: free[1] + 20 };
  const spots = placeEdgeLabels([{ id: "a", rings: [square(200, 200, 800, 600)] }], { width: 1000, height: 800, box: { w: 180, h: 36 }, avoid: [pin] });
  const s = spots.a!;
  expect(s).not.toBeNull();
  expect(s[0] > pin.x0 - 90 && s[0] < pin.x1 + 90 && s[1] > pin.y0 - 18 && s[1] < pin.y1 + 18).toBe(false);
});

test("labels as wide as their words never overlap, and stay inside the map", () => {
  // three nested squares (three reaches), each label 360 px wide: a 180 px guess would let them touch
  const shapes = [0, 60, 120].map((d, i) => ({ id: String(i), rings: [square(200 + d, 150 + d, 800 - d, 650 - d)], box: { w: 360, h: 32 } }));
  const spots = placeEdgeLabels(shapes, { width: 1000, height: 800, margin: 8, box: { w: 180, h: 36 } });
  const placed = Object.values(spots).filter((p): p is Px => !!p);
  expect(placed.length).toBeGreaterThan(1);
  for (const p of placed) expect(p[0] - 180 >= 8 && p[0] + 180 <= 992).toBe(true);
  for (let i = 0; i < placed.length; i++)
    for (let j = i + 1; j < placed.length; j++)
      expect(Math.abs(placed[i][0] - placed[j][0]) >= 360 || Math.abs(placed[i][1] - placed[j][1]) >= 32).toBe(true);
});
