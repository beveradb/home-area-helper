import type { QueryResult } from "@homearea/engine";
import { expect, test } from "vitest";
import { leastZoom, resultBox } from "./bounds";

const square = (w: number, s: number, e: number, n: number) => ({ type: "MultiPolygon" as const, coordinates: [[[[w, s], [e, s], [e, n], [w, n], [w, s]]]] });
const result = (r: object) => ({ targets: [], extent: null, result: { type: "MultiPolygon", coordinates: [] }, ...r }) as unknown as QueryResult;
const pin = (x: number, y: number) => ({ at: [x, y], modes: {} });

test("an answer is framed with its pins", () => {
  expect(resultBox(result({ result: square(0, 50, 1, 51), targets: [pin(3, 52)] }))).toEqual([0, 50, 3, 52]);
  expect(resultBox(null)).toBeNull();
});

test("inside a limit, the answer is framed, not the whole limit, and not a pin far outside it", () => {
  const limit = { extent: square(0, 50, 10, 60), result: square(4, 54, 5, 55) };
  expect(resultBox(result({ ...limit, targets: [pin(20, 40)] }))).toEqual([4, 54, 5, 55]);
  expect(resultBox(result({ ...limit, targets: [pin(6, 56)] }))).toEqual([4, 54, 6, 56]);
});

test("nothing found inside a limit: the limit is shown", () => {
  expect(resultBox(result({ extent: square(0, 50, 10, 60), targets: [pin(20, 40)] }))).toEqual([0, 50, 10, 60]);
});

test("how far out a map can go inside a box: the tighter of its two sides", () => {
  expect(leastZoom([-180, -85.0511, 180, 85.0511], 1024, 512)).toBeCloseTo(1, 3);
  expect(leastZoom([-180, -85.0511, 180, 85.0511], 512, 2048)).toBeCloseTo(2, 3);
});
