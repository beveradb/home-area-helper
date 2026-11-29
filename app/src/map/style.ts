import { layers, namedFlavor } from "@protomaps/basemaps";
import type { RegionManifest } from "@homearea/engine";
import type { StyleSpecification } from "maplibre-gl";

export const INK = "#1B2A33";
export const MAGENTA = "#B0306A";
export const MODE_COLOURS: Record<string, string> = {
  walk: "#1D4ED8",
  cycle: "#7C3AED",
  drive: "#A16207",
  bus: "#0E7490",
  coach: "#0E7490",
  train: "#0E7490",
  transit: "#0E7490",
};

/** Decile 1 (most deprived) .. 10 (least deprived): rust through pale to deep teal. */
export const DECILE_COLOURS = ["#8C2D04", "#B5470B", "#D66E2C", "#E9A06A", "#F2CFA8", "#CFE3DC", "#93C6B7", "#5BA394", "#2F7F72", "#155E54"];

/** Choropleth id for walkability (the rest are deprivation indicator ids). */
export const WALK_SHADE = "walkability";

/** Walkability bands 10..90: pale through deep blue. */
export const WALK_COLOURS = ["#EEF2F7", "#DCE6F1", "#C2D5EA", "#A3C1E0", "#7FA8D3", "#5A8EC5", "#3C74B3", "#255C9C", "#14437C"];

export function walkColourExpr(): unknown {
  return ["match", ["get", "s"], ...WALK_COLOURS.flatMap((c, i) => [(i + 1) * 10, c]), "rgba(0,0,0,0)"];
}

export function decileColourExpr(indicator: string): unknown {
  return ["match", ["get", indicator], ...DECILE_COLOURS.flatMap((c, i) => [i + 1, c]), "rgba(0,0,0,0)"];
}

export function buildStyle(m: RegionManifest, base: string): StyleSpecification {
  const flavor = { ...namedFlavor("light"), background: "#E9EEEA", earth: "#F4F7F4", water: "#BFD6DE", park_a: "#DCE8DA", park_b: "#D3E3D1" };
  const all = layers("basemap", flavor, { lang: "en" });
  const baseLayers = all.filter((l) => l.type !== "symbol");
  const labels = all.filter((l) => l.type === "symbol");
  return {
    version: 8,
    glyphs: `${base}/${m.basemap.glyphs}`,
    sprite: `${base}/${m.basemap.sprite}/light`,
    sources: {
      basemap: {
        type: "vector",
        url: `pmtiles://${base}/${m.basemap.file}`,
        attribution: '<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap</a>, <a href="https://protomaps.com">Protomaps</a>',
      },
      zones: {
        type: "vector",
        url: `pmtiles://${base}/${m.zones.file}`,
        attribution: "IoD2025 · WIMD 2025 · SIMD 2020v2 (OGL)",
      },
      ...(m.walkability ? { walk: { type: "vector" as const, url: `pmtiles://${base}/${m.walkability.file}` } } : {}),
    },
    layers: [
      ...baseLayers,
      {
        id: "zones-fill",
        type: "fill",
        source: "zones",
        "source-layer": m.zones.layer,
        paint: { "fill-color": decileColourExpr("overall") as never, "fill-opacity": 0 },
      },
      ...(m.walkability
        ? [
            {
              id: "walk-fill",
              type: "fill",
              source: "walk",
              "source-layer": m.walkability.layer,
              paint: { "fill-color": walkColourExpr() as never, "fill-opacity": 0 },
            },
          ]
        : []),
      {
        id: "zones-line",
        type: "line",
        source: "zones",
        "source-layer": m.zones.layer,
        minzoom: 11,
        paint: { "line-color": "#FFFFFF", "line-width": 0.5, "line-opacity": 0 },
      },
      ...labels,
    ] as StyleSpecification["layers"],
  };
}

/** 16x16 diagonal hatch for the result area, drawn in survey ink. */
export function hatchImage(): ImageData {
  const size = 16;
  const data = new Uint8ClampedArray(size * size * 4);
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const d = (x + y) % 8;
      if (d === 0 || d === 1) {
        const i = (y * size + x) * 4;
        data[i] = 0x1b;
        data[i + 1] = 0x2a;
        data[i + 2] = 0x33;
        data[i + 3] = d === 0 ? 150 : 70;
      }
    }
  return new ImageData(data, size, size);
}
