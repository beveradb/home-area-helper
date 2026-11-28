import type { RegionManifest, RegionsIndex } from "@homearea/engine";
import { DATA_URL, DEFAULT_REGION } from "../config";

export interface LoadedRegion {
  manifest: RegionManifest;
  /** absolute URL of the region's version root */
  base: string;
}

export async function loadRegion(id = DEFAULT_REGION, dataUrl = DATA_URL, fetchFn: typeof fetch = fetch): Promise<LoadedRegion> {
  const idx = (await (await fetchFn(`${dataUrl}/regions.json`, { cache: "no-cache" })).json()) as RegionsIndex;
  const entry = idx.regions.find((r) => r.id === id) ?? idx.regions[0];
  if (!entry) throw new Error("No regions are published yet.");
  const base = `${dataUrl}/${entry.path}`;
  const manifest = (await (await fetchFn(`${base}/manifest.json`)).json()) as RegionManifest;
  return { manifest, base };
}
