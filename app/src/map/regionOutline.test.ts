import { describe, expect, it } from "vitest";
import { decodeRings, outlineFrom, regionOutline, signedArea } from "./regionOutline";

describe("the region's outline on its map", () => {
  it("decodes thousandths of a degree, first point absolute and then differences", () => {
    expect(decodeRings([[-97740, 30270, 10, 0, 0, 10]])).toEqual([[[-97.74, 30.27], [-97.73, 30.27], [-97.73, 30.28]]]);
  });

  it("winds an anticlockwise ring positive", () => {
    expect(signedArea([[0, 0], [1, 0], [1, 1], [0, 1]])).toBeGreaterThan(0);
    expect(signedArea([[0, 0], [0, 1], [1, 1], [1, 0]])).toBeLessThan(0);
  });

  it("cuts the pieces out of the dimmed world as clockwise holes, but not a lake inside a piece", () => {
    const piece: [number, number][] = [[0, 0], [4, 0], [4, 4], [0, 4]];
    const lake: [number, number][] = [[1, 1], [2, 1], [2, 2], [1, 2]];
    const o = outlineFrom([piece, lake])!;
    const [world, ...holes] = (o.mask.features[0].geometry as GeoJSON.Polygon).coordinates;
    expect(signedArea(world as [number, number][])).toBeGreaterThan(0);
    expect(holes).toHaveLength(1);
    expect(signedArea(holes[0] as [number, number][])).toBeLessThan(0);
    expect((o.line.features[0].geometry as GeoJSON.MultiLineString).coordinates).toHaveLength(2); // the lake is drawn
    expect(outlineFrom([])).toBeNull();
  });

  it("has Texas where Texas is, Great Britain in pieces, and nothing for a region without a file", async () => {
    const tx = (await regionOutline("us-tx"))!;
    const pts = (tx.line.features[0].geometry as GeoJSON.MultiLineString).coordinates.flat();
    const lons = pts.map((p) => p[0]);
    const lats = pts.map((p) => p[1]);
    expect(Math.min(...lons)).toBeCloseTo(-106.6, 0);
    expect(Math.max(...lons)).toBeCloseTo(-93.5, 0);
    expect(Math.min(...lats)).toBeCloseTo(25.8, 0);
    expect(Math.max(...lats)).toBeCloseTo(36.5, 0);
    const gb = (await regionOutline("gb"))!;
    expect((gb.mask.features[0].geometry as GeoJSON.Polygon).coordinates.length).toBeGreaterThan(10); // the world, the mainland, the islands
    for (const id of ["us-sc", "us-nc"]) expect(await regionOutline(id), id).not.toBeNull();
    expect(await regionOutline("nl")).toBeNull();
  });
});
