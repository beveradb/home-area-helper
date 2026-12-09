import type { RegionManifest } from "@homearea/engine";

/**
 * Where a region's map opens: the whole region, fitted to the screen (Andrew, 2026-12-09: "it
 * should zoom in to show the whole country, not whatever region we think is most populated").
 * The region's `area` ring where it has one (its data's own shape), else its box. The manifest's
 * `defaultView` is no longer the map's first view; search still uses its centre as a hint.
 */
export function initialBounds(m: Pick<RegionManifest, "bbox" | "area">): [[number, number], [number, number]] {
  if (m.area?.length) {
    let [w, s, e, n] = [Infinity, Infinity, -Infinity, -Infinity];
    for (const [lon, lat] of m.area) {
      w = Math.min(w, lon);
      e = Math.max(e, lon);
      s = Math.min(s, lat);
      n = Math.max(n, lat);
    }
    return [[w, s], [e, n]];
  }
  const [w, s, e, n] = m.bbox;
  return [[w, s], [e, n]];
}
