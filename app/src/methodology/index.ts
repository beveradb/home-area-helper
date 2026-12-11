/**
 * The "How the scores are made" content, one module per region in `./regions/<id>.ts`, loaded
 * only when someone opens the explainer: each module is its own chunk, so none of it is in the
 * main bundle. Every US state shares `us.ts`, which is given the state's name.
 *
 * A module exports `methodology`: a `Methodology`, or (for a family of regions such as the US
 * states) a function of the region's name that returns one.
 */

import type { Methodology } from "./types";

type Content = Methodology | ((name: string) => Methodology);
export type ContentModules = Record<string, () => Promise<unknown>>;

/** Every region's content, by file path ("./regions/gb.ts"), each fetched on first use. */
const REGION_MODULES: ContentModules = import.meta.glob("./regions/*.ts");

/** The content file a region reads: "gb" → "gb", "us-sc" → "us". */
export function contentId(regionId: string): string {
  return regionId.startsWith("us-") ? "us" : regionId;
}

/** True when a region has a content file (without loading it). */
export function hasMethodology(regionId: string, modules: ContentModules = REGION_MODULES): boolean {
  return `./regions/${contentId(regionId)}.ts` in modules;
}

/**
 * How a region's scores and travel times are made, or null when it has no content file or the file fails to
 * load (every region has one, `methodology.test.ts`: so the sheet says it couldn't be loaded and points to
 * the sources in How this works).
 * `name` is the region's own name ("South Carolina"), for content shared by a family of regions.
 */
export async function loadMethodology(regionId: string, name = "", modules: ContentModules = REGION_MODULES): Promise<Methodology | null> {
  const load = modules[`./regions/${contentId(regionId)}.ts`];
  if (!load) return null;
  try {
    const mod = (await load()) as { methodology?: Content; default?: Content };
    const content = mod.methodology ?? mod.default;
    if (!content) return null;
    return typeof content === "function" ? content(name) : content;
  } catch {
    return null;
  }
}
