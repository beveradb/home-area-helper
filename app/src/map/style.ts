import { layers, namedFlavor } from "@protomaps/basemaps";
import type { RegionManifest } from "@homearea/engine";
import type { StyleSpecification } from "maplibre-gl";

export const INK = "#2A2233";
/** The one action colour: buttons, and the answer on the map (both are things you can tap). */
export const ACTION = "#4338F0";
/** "Ruled out by your neighbourhood choices": a quiet plum-grey, never louder than the answer. */
export const RULED_OUT = "#8A7F8E";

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

const GB_NATIONS = ["eng", "wal", "sco"];

/**
 * The short credit for the zone data in the map's corner. Great Britain's three indices keep
 * the line they have always had; another region is credited with the source its manifest
 * names for its first measure. (The full credits are in How this works.)
 */
export function zonesCredit(m: RegionManifest): string {
  const nations = Object.keys(m.zones.nations ?? {});
  if (!nations.length || nations.every((n) => GB_NATIONS.includes(n))) return "IoD2025 · WIMD 2025 · SIMD 2020v2 (OGL)";
  const sources = [...new Set(Object.values(m.zones.indicators[0]?.nations ?? {}))];
  return sources.join(" · ").replace(/[<>&]/g, "");
}

export function buildStyle(m: RegionManifest, base: string): StyleSpecification {
  // pale and warm, so the only strong colour on the map is the answer
  const flavor = { ...namedFlavor("light"), background: "#C9DDEA", earth: "#FBF4EC", water: "#C9DDEA", park_a: "#E4ECD9", park_b: "#DCE7D0" };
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
        attribution: zonesCredit(m),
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
