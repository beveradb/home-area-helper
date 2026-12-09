import { layers, namedFlavor } from "@protomaps/basemaps";
import type { RegionManifest } from "@homearea/engine";
import type { StyleSpecification } from "maplibre-gl";

export const INK = "#2A2233";
/** The one action colour: buttons, and the answer on the map (both are things you can tap). */
export const ACTION = "#4338F0";
/** "Ruled out by your neighbourhood choices": a quiet plum-grey, never louder than the answer. */
export const RULED_OUT = "#8A7F8E";
/**
 * Each way of travelling's reach in "Why these areas?": muted and told apart by lightness as
 * well as hue, none near the indigo answer or the ruled-out grey.
 */
export const MODE_COLOURS: Record<string, string> = {
  drive: "#B5470B",
  transit: "#155E54",
  train: "#0F6E8C",
  bus: "#946200",
  coach: "#6B4226",
  cycle: "#B03A7A",
  walk: "#3F7D20",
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

/**
 * Where the basemap's tiles come from: one PMTiles file, or, for a large country whose basemap is
 * several files (`basemap.more`, each a band of zooms), a tile address per zoom that `bandedTile`
 * turns into a request to the right file. A band split by area (entries with `x`) is written
 * "<minzoom>@<x0>-<x1>:<file>"; an unsplit one stays "<minzoom>:<file>".
 */
export function basemapTiles(m: RegionManifest, base: string): { url: string } | { tiles: string[]; minzoom: number; maxzoom: number } {
  if (!m.basemap.more?.length) return { url: `pmtiles://${base}/${m.basemap.file}` };
  const files = [{ file: m.basemap.file, minzoom: 0 }, ...m.basemap.more]
    .map((f) => `${f.minzoom}${"x" in f && f.x ? `@${f.x[0]}-${f.x[1]}` : ""}:${f.file}`)
    .join(",");
  return { tiles: [`${BANDS}://${base}/?${files}#{z}/{x}/{y}`], minzoom: 0, maxzoom: m.basemap.maxzoom };
}

/** The protocol name of a basemap in several files. */
export const BANDS = "pmbands";

/**
 * A banded tile address ("pmbands://<region base>/?0:basemap/se.pmtiles,12:basemap/se-z12.pmtiles#12/2200/1210")
 * as the PMTiles address of the same tile in the file whose band holds its zoom: the last band
 * that starts at or below it. In a band split by area ("12@1000-1040:basemap/ca-z12-0.pmtiles,
 * 12@1040-1090:…") the stripe holding the tile's column at the band's minzoom (x >> (z - minzoom));
 * a tile beyond every stripe (no land there) goes to the nearest, which has nothing for it.
 */
export function bandedTile(url: string): string {
  const m = /^pmbands:\/\/(.*)\/\?([^#]*)#(\d+)\/(\d+)\/(\d+)$/.exec(url);
  if (!m) throw new Error(`not a banded basemap tile: ${url}`);
  const z = Number(m[3]);
  const x = Number(m[4]);
  const files = m[2].split(",").map((f) => {
    const head = /^(\d+)(?:@(\d+)-(\d+))?$/.exec(f.slice(0, f.indexOf(":")));
    if (!head) throw new Error(`not a banded basemap tile: ${url}`);
    return { from: Number(head[1]), x0: head[2] ? Number(head[2]) : undefined, x1: head[3] ? Number(head[3]) : undefined, file: f.slice(f.indexOf(":") + 1) };
  });
  const from = Math.max(...files.filter((f) => f.from <= z).map((f) => f.from), Math.min(...files.map((f) => f.from)));
  const band = files.filter((f) => f.from === from).sort((a, b) => (a.x0 ?? 0) - (b.x0 ?? 0));
  const col = Math.floor(x / 2 ** (z - from)); // x >> (z - from), without 32-bit overflow
  const pick =
    band.find((f) => f.x0 === undefined || (f.x0 <= col && col < (f.x1 as number))) ??
    (col < (band[0].x0 ?? 0) ? band[0] : band[band.length - 1]);
  return `pmtiles://${m[1]}/${pick.file}/${m[3]}/${m[4]}/${m[5]}`;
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
        ...basemapTiles(m, base),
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
