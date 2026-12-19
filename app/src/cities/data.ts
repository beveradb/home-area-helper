/** City Finder's towns for a region: one file beside its manifest (docs/DATA.md, "towns.json"). */

import type { CitiesFile, PricesFile, RegionManifest } from "@homearea/engine";

/** A version made before manifests named the file may still have it, under its usual name. */
const fileFor = (m: RegionManifest): string => m.cities?.file ?? "towns.json";

/** The region's towns, or null where it has none yet. Throws when they couldn't be read. */
export async function loadCities(base: string, manifest: RegionManifest, fetchFn: typeof fetch = fetch): Promise<CitiesFile | null> {
  const url = `${base}/${fileFor(manifest)}`;
  const r = await fetchFn(url);
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`HTTP ${r.status} for ${url}`);
  const file = (await r.json()) as CitiesFile;
  return manifest.locale === "en-US" ? americanised(file) : file;
}

const US_WORDS: [RegExp, string][] = [
  [/(n)eighbourhood/gi, "$1eighborhood"],
  [/Doctors’ surgeries/g, "Doctors’ offices"],
  [/takeaways/g, "takeout"],
];
const american = (s: string) => US_WORDS.reduce((t, [from, to]) => t.replace(from, to), s);

/** The file's own words are British; an American region's are read in its English. */
const americanised = (f: CitiesFile): CitiesFile => ({ ...f, criteria: f.criteria.map((c) => ({ ...c, label: american(c.label), how: american(c.how) })), missing: f.missing.map((m) => ({ ...m, label: american(m.label) })) });

/** Each town's typical price by type of home (`prices.json`), or null where the version has none. Throws when it couldn't be read. */
export async function loadPrices(base: string, name = "prices.json", fetchFn: typeof fetch = fetch): Promise<PricesFile | null> {
  const url = `${base}/${name}`;
  const r = await fetchFn(url);
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`HTTP ${r.status} for ${url}`);
  return (await r.json()) as PricesFile;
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
