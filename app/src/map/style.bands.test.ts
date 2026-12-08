/** A large country's basemap in several files, one per band of zooms (`manifest.basemap.more`). */
import { describe, expect, test } from "vitest";
import type { RegionManifest } from "@homearea/engine";
import { bandedTile, basemapTiles } from "./style";

const manifest = (more?: RegionManifest["basemap"]["more"]) =>
  ({ basemap: { file: "basemap/se.pmtiles", glyphs: "g", sprite: "s", maxzoom: 13, ...(more ? { more } : {}) } }) as RegionManifest;
const base = "https://data.test/se/2026-12-08";

describe("basemap bands", () => {
  test("one file: the PMTiles archive itself", () => {
    expect(basemapTiles(manifest(), base)).toEqual({ url: `pmtiles://${base}/basemap/se.pmtiles` });
  });
  test("several files: a tile address per zoom, read from the file whose band holds it", () => {
    const src = basemapTiles(manifest([{ file: "basemap/se-z12.pmtiles", minzoom: 12, maxzoom: 12 }, { file: "basemap/se-z13.pmtiles", minzoom: 13, maxzoom: 13 }]), base);
    if (!("tiles" in src)) throw new Error("expected tiles");
    expect(src.minzoom).toBe(0);
    expect(src.maxzoom).toBe(13);
    const at = (z: number) => bandedTile(src.tiles[0].replace("{z}", String(z)).replace("{x}", "5").replace("{y}", "7"));
    expect(at(0)).toBe(`pmtiles://${base}/basemap/se.pmtiles/0/5/7`);
    expect(at(11)).toBe(`pmtiles://${base}/basemap/se.pmtiles/11/5/7`);
    expect(at(12)).toBe(`pmtiles://${base}/basemap/se-z12.pmtiles/12/5/7`);
    expect(at(13)).toBe(`pmtiles://${base}/basemap/se-z13.pmtiles/13/5/7`);
  });
  test("anything else is refused", () => {
    expect(() => bandedTile("pmbands://x")).toThrow();
    expect(() => bandedTile(`pmbands://${base}/?0:a.pmtiles,12@x:b.pmtiles#12/1/1`)).toThrow();
  });
  test("an old manifest's address is unchanged", () => {
    const src = basemapTiles(manifest([{ file: "basemap/se-z12.pmtiles", minzoom: 12, maxzoom: 13 }]), base);
    if (!("tiles" in src)) throw new Error("expected tiles");
    expect(src.tiles[0]).toBe(`pmbands://${base}/?0:basemap/se.pmtiles,12:basemap/se-z12.pmtiles#{z}/{x}/{y}`);
  });
});

describe("basemap bands split by area", () => {
  // Canada-like: z0-10 whole, z11 in two stripes (columns 300-500 and 500-700 at z11),
  // z12 in three (columns 600-900, 900-1100, 1100-1400 at z12), z13 unsplit
  const more = [
    { file: "basemap/ca-z11-0.pmtiles", minzoom: 11, maxzoom: 11, x: [300, 500] as [number, number] },
    { file: "basemap/ca-z11-1.pmtiles", minzoom: 11, maxzoom: 11, x: [500, 700] as [number, number] },
    { file: "basemap/ca-z12-0.pmtiles", minzoom: 12, maxzoom: 12, x: [600, 900] as [number, number] },
    { file: "basemap/ca-z12-1.pmtiles", minzoom: 12, maxzoom: 12, x: [900, 1100] as [number, number] },
    { file: "basemap/ca-z12-2.pmtiles", minzoom: 12, maxzoom: 12, x: [1100, 1400] as [number, number] },
    { file: "basemap/ca-z13.pmtiles", minzoom: 13, maxzoom: 14 },
  ];
  const src = basemapTiles({ basemap: { file: "basemap/ca.pmtiles", glyphs: "g", sprite: "s", maxzoom: 14, more } } as RegionManifest, base);
  if (!("tiles" in src)) throw new Error("expected tiles");
  const file = (z: number, x: number) => {
    const url = bandedTile(src.tiles[0].replace("{z}", String(z)).replace("{x}", String(x)).replace("{y}", "7"));
    expect(url.endsWith(`/${z}/${x}/7`)).toBe(true);
    return url.slice(`pmtiles://${base}/basemap/`.length, url.indexOf(`/${z}/${x}/7`));
  };

  test("the stripes are in the address", () => {
    expect(src.tiles[0]).toContain("11@300-500:basemap/ca-z11-0.pmtiles,11@500-700:basemap/ca-z11-1.pmtiles,12@600-900:");
    expect(src.tiles[0]).toContain(",13:basemap/ca-z13.pmtiles#");
  });
  test("below the split bands: the first file", () => {
    expect(file(0, 0)).toBe("ca.pmtiles");
    expect(file(10, 260)).toBe("ca.pmtiles");
  });
  test("a tile at a stripe's edge is in the stripe that starts there", () => {
    expect(file(11, 499)).toBe("ca-z11-0.pmtiles");
    expect(file(11, 500)).toBe("ca-z11-1.pmtiles");
    expect(file(12, 899)).toBe("ca-z12-0.pmtiles");
    expect(file(12, 900)).toBe("ca-z12-1.pmtiles");
    expect(file(12, 1099)).toBe("ca-z12-1.pmtiles");
    expect(file(12, 1100)).toBe("ca-z12-2.pmtiles");
  });
  test("the first and last stripes, and columns beyond them", () => {
    expect(file(11, 300)).toBe("ca-z11-0.pmtiles");
    expect(file(11, 699)).toBe("ca-z11-1.pmtiles");
    expect(file(12, 600)).toBe("ca-z12-0.pmtiles");
    expect(file(12, 1399)).toBe("ca-z12-2.pmtiles");
    expect(file(12, 10)).toBe("ca-z12-0.pmtiles"); // west of every stripe: the nearest (it has nothing there)
    expect(file(12, 4000)).toBe("ca-z12-2.pmtiles");
  });
  test("deeper zooms go to the stripe holding their column at the band's minzoom", () => {
    const deep = basemapTiles(
      { basemap: { file: "basemap/ca.pmtiles", glyphs: "g", sprite: "s", maxzoom: 15, more: [
        { file: "basemap/ca-z12-0.pmtiles", minzoom: 12, maxzoom: 15, x: [600, 900] },
        { file: "basemap/ca-z12-1.pmtiles", minzoom: 12, maxzoom: 15, x: [900, 1400] },
      ] } } as RegionManifest, base);
    if (!("tiles" in deep)) throw new Error("expected tiles");
    const at = (z: number, x: number) => bandedTile(deep.tiles[0].replace("{z}", String(z)).replace("{x}", String(x)).replace("{y}", "1"));
    expect(at(13, 1799)).toContain("/ca-z12-0.pmtiles/13/1799/1"); // 1799 >> 1 = 899
    expect(at(13, 1800)).toContain("/ca-z12-1.pmtiles/13/1800/1"); // 900
    expect(at(15, 900 * 8 - 1)).toContain("/ca-z12-0.pmtiles/");
    expect(at(15, 900 * 8)).toContain("/ca-z12-1.pmtiles/");
    expect(at(14, 3599)).toContain("/ca-z12-0.pmtiles/");
    expect(at(14, 3600)).toContain("/ca-z12-1.pmtiles/");
  });
  test("an unsplit band after split ones", () => {
    expect(file(13, 2400)).toBe("ca-z13.pmtiles");
    expect(file(14, 5)).toBe("ca-z13.pmtiles");
  });
});
