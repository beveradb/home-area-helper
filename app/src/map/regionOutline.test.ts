import { describe, expect, it } from "vitest";
import { decodeRings, hasOutline, outlineFrom, regionOutline } from "./regionOutline";

const lines = (o: { line: GeoJSON.FeatureCollection }) => (o.line.features[0].geometry as GeoJSON.MultiLineString).coordinates;

describe("the region's outline on its map", () => {
  it("decodes thousandths of a degree, first point absolute and then differences", () => {
    expect(decodeRings([[-97740, 30270, 10, 0, 0, 10]])).toEqual([[[-97.74, 30.27], [-97.73, 30.27], [-97.73, 30.28]]]);
  });

  it("draws every ring closed, a lake as well as the land around it, and nothing for no rings", () => {
    const o = outlineFrom([
      [[0, 0], [4, 0], [4, 4], [0, 4]],
      [[1, 1], [2, 1], [2, 2], [1, 2]],
    ])!;
    expect(lines(o)).toHaveLength(2);
    expect(lines(o)[0].at(-1)).toEqual([0, 0]);
    expect(outlineFrom([])).toBeNull();
  });

  it("has Texas where Texas is, Great Britain in pieces, and nothing for a region without a file", async () => {
    const pts = lines((await regionOutline("us-tx"))!).flat();
    const lons = pts.map((p) => p[0]);
    const lats = pts.map((p) => p[1]);
    expect(Math.min(...lons)).toBeCloseTo(-106.6, 0);
    expect(Math.max(...lons)).toBeCloseTo(-93.5, 0);
    expect(Math.min(...lats)).toBeCloseTo(25.8, 0);
    expect(Math.max(...lats)).toBeCloseTo(36.5, 0);
    expect(lines((await regionOutline("gb"))!).length).toBeGreaterThan(10); // the mainland and the islands
    for (const id of ["gb", "us-sc", "us-nc", "us-tx"]) expect(hasOutline(id), id).toBe(true);
    expect(hasOutline("nl")).toBe(true);
    expect(hasOutline("de")).toBe(false);
    expect(await regionOutline("de")).toBeNull();
  });
});
