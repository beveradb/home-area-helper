/**
 * Whom a region's areas are compared with, said where the neighbourhood score is chosen
 * (Andrew, 2026-12-11: "a 7 in Bahia and a 7 in São Paulo aren't the same level"). Synchronous
 * and small, so it needs neither the lazily loaded explainer nor anything but the manifest.
 *
 * Most regions rank every area against every other in the region. A few rank within parts of
 * it, each part on its own: Great Britain by nation (each publishes its own index), Canada by
 * province (as Statistics Canada compares them), Brazil by state (`pipeline/hah/zones/br.py`).
 * A US state is one region ranked within itself. The pipeline's `decileNote` says the same in
 * longer words; this table is checked against each region's explainer (`ranking.scope`) by
 * `methodology.test.ts`.
 */

import type { RegionManifest } from "@homearea/engine";
import { t } from "../words";
import type { RankingScope } from "./types";

/** Regions ranked within their parts: the part's name and two parts to compare in the example. */
const SPLIT: Record<string, { part: Exclude<RankingScope, "region">; examples: [string, string] }> = {
  gb: { part: "nation", examples: ["England", "Scotland"] },
  ca: { part: "province", examples: ["Quebec", "Ontario"] },
  br: { part: "state", examples: ["Bahia", "São Paulo"] },
};

/** How a region's areas are ranked: across the whole region, or within each part of it. */
export function rankingScope(regionId: string, m?: Pick<RegionManifest, "zones">): RankingScope {
  const split = SPLIT[regionId];
  if (split) return split.part;
  // a US state is ranked within the state, which is the whole region
  if (regionId.startsWith("us-")) return "state";
  // a region publishing several nations we have no words for: ranked within each, as GB is
  if (m && Object.keys(m.zones.nations ?? {}).length > 1) return "nation";
  return "region";
}

/** True when areas are ranked within parts of the region, so a score means different things across a line. */
export function rankedInParts(regionId: string, m?: Pick<RegionManifest, "zones">): boolean {
  return Boolean(SPLIT[regionId]) || (!regionId.startsWith("us-") && Boolean(m && Object.keys(m.zones.nations ?? {}).length > 1));
}

/**
 * One or two plain sentences saying whom the areas are compared with, in the region's words.
 * "Compared with other neighborhoods in South Carolina." / "Neighbourhoods are compared only with
 * others in the same state, so a 7 in Bahia and a 7 in São Paulo aren't the same level."
 * Null for a region with no neighbourhood measure.
 */
export function rankingLine(m: RegionManifest): string | null {
  if (!m.zones.indicators.length) return null;
  const w = t(m.locale);
  const nations = Object.values(m.zones.nations ?? {}).map((n) => n.name);
  // a manifest whose indicators don't explain themselves is an older GB one: say what the scores are first
  const what = m.zones.indicators.some((i) => i.words?.help) ? "" : `“Best” and “worst” compare ${w.neighbourhoods} on official deprivation measures. `;
  if (rankedInParts(m.id, m)) {
    const split = SPLIT[m.id];
    const part = split?.part ?? "nation";
    // name the parts when there are few enough to read ("England, Scotland or Wales")
    const named = nations.length > 1 && nations.length <= 4 ? ` (${nations.slice(0, -1).join(", ")} or ${nations[nations.length - 1]})` : "";
    const [a, b] = split?.examples ?? [nations[0], nations[1]];
    const Nbhds = w.neighbourhoods.charAt(0).toUpperCase() + w.neighbourhoods.slice(1);
    return `${what}${Nbhds} are compared only with others in the same ${part}${named}, so a 7 in ${a} and a 7 in ${b} aren’t the same level.`;
  }
  const named = nations.length === 1 ? nations[0] : m.name;
  // "the District of Columbia", as a person writes it
  const place = /^District of /.test(named) ? `the ${named}` : named;
  return `${what}Compared with other ${w.neighbourhoods} in ${place}.`;
}
