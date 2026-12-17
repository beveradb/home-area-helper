/** City Finder's towns for a region: one file beside its manifest (docs/DATA.md, "cities.json"). */

import type { CitiesFile, RegionManifest } from "@homearea/engine";

/** A version made before manifests named the file may still have it, under its usual name. */
const fileFor = (m: RegionManifest): string => m.cities?.file ?? "cities.json";

/** The region's towns, or null where it has none yet. Throws when they couldn't be read. */
export async function loadCities(base: string, manifest: RegionManifest, fetchFn: typeof fetch = fetch): Promise<CitiesFile | null> {
  const url = `${base}/${fileFor(manifest)}`;
  const r = await fetchFn(url);
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`HTTP ${r.status} for ${url}`);
  return (await r.json()) as CitiesFile;
}

/** Whether to offer comparing towns at all. When it can't be told, it isn't offered. */
export async function hasCities(base: string, manifest: RegionManifest, fetchFn: typeof fetch = fetch): Promise<boolean> {
  if (manifest.cities) return manifest.cities.count > 0;
  try {
    return (await fetchFn(`${base}/${fileFor(manifest)}`, { method: "HEAD" })).ok;
  } catch {
    return false;
  }
}
