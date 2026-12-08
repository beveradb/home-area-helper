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
  });
});
