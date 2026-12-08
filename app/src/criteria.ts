/**
 * The neighbourhood criteria a region offers, built from its manifest. Every screen that
 * shows or edits a criterion (the step, the chips, the empty-result helpers) reads this list,
 * so a region that publishes another indicator gets it everywhere without UI changes.
 */

import type { RegionManifest } from "@homearea/engine";
import type { NeighbourhoodFilters } from "./state/types";

export interface Level {
  /** the stored threshold (0 = off) */
  value: number;
  label: string;
  /** what fits in a cell of the scale ("70+", "30%") */
  short: string;
}

export interface Criterion {
  id: string;
  kind: "walkability" | "deprivation";
  label: string;
  /** the name used in chips ("Deprivation", "Hardship"); walkability chips need none */
  chip: string;
  help?: string;
  /** shown up front; the rest sit behind "More detail" */
  featured: boolean;
  levels: Level[];
  /** captions for the two ends of the scale */
  ends: [string, string];
  /** what scores 1 and 10 mean, for the map key and popups */
  scale: [string, string];
  /** names of nations that don't publish this indicator */
  missingIn: string[];
  /** said under the criterion while it's in use, where the region's data stops at a border */
  coverageNote?: string;
  /**
   * said under the criterion while it's in use, where the publisher's score counts a protected
   * characteristic (disability, family status, age, ethnicity, language): the region's own words
   */
  caution?: string;
}

/**
 * The fallbacks for a manifest published before indicators carried their own wording
 * (`featured`, `words`): the GB deprivation wording. Newer manifests decide all of this.
 */
export const FEATURED_INDICATORS = ["overall", "crime", "education"];

const WALK_LEVELS: Level[] = [
  { value: 0, label: "Any", short: "Any" },
  { value: 50, label: "Somewhat walkable", short: "50+" },
  { value: 70, label: "Very walkable", short: "70+" },
  { value: 90, label: "Walker’s paradise", short: "90+" },
];

const DECILE_LEVELS: Level[] = [
  { value: 0, label: "Any", short: "Any" },
  { value: 4, label: "Avoid the worst 30%", short: "Top 70%" },
  { value: 6, label: "Better half", short: "Top half" },
  { value: 8, label: "Best 30%", short: "Top 30%" },
  { value: 10, label: "Best 10%", short: "Top 10%" },
];
const DECILE_ENDS: [string, string] = ["Anywhere", "Only the best areas"];
const DECILE_SCALE: [string, string] = ["Worst", "Best"];

export function buildCriteria(m: RegionManifest): Criterion[] {
  const nations = Object.keys(m.zones.nations ?? {});
  const out: Criterion[] = [];
  if (m.walkability)
    out.push({
      id: "walkability",
      kind: "walkability",
      label: "Walkability",
      chip: "Walkability",
      help: "How many everyday places (shops, food, cafés, parks, schools) are a short walk away, scored 0 to 100.",
      featured: true,
      levels: WALK_LEVELS,
      ends: ["Anywhere", "Everything on foot"],
      scale: ["Car-dependent", "Very walkable"],
      missingIn: [],
    });
  for (const ind of m.zones.indicators)
    out.push({
      id: ind.id,
      kind: "deprivation",
      label: ind.label,
      chip: ind.words?.chip ?? (ind.id === "overall" ? "Deprivation" : ind.label),
      ...(ind.words?.help ? { help: ind.words.help } : {}),
      featured: ind.featured ?? FEATURED_INDICATORS.includes(ind.id),
      levels: ind.words?.levels?.length ? ind.words.levels : DECILE_LEVELS,
      ends: ind.words?.ends ?? DECILE_ENDS,
      scale: ind.words?.scale ?? DECILE_SCALE,
      missingIn: nations.filter((n) => !ind.nations?.[n]).map((n) => m.zones.nations[n].name),
      ...(m.zones.coverageNote ? { coverageNote: m.zones.coverageNote } : {}),
      ...(ind.words?.caution ? { caution: ind.words.caution } : {}),
    });
  return out;
}

/** What scores 1 and 10 of an indicator mean, in the region's words ("Worst"/"Best" by default). */
export function scaleWords(m: RegionManifest, indicator?: string): [string, string] {
  const ind = m.zones.indicators.find((i) => i.id === indicator) ?? m.zones.indicators[0];
  return ind?.words?.scale ?? DECILE_SCALE;
}

/**
 * A closing line under the criteria for indicators that don't explain themselves: manifests
 * whose indicators carry no help text use the GB deprivation wording. Null otherwise.
 */
export function indicatorsNote(m: RegionManifest): string | null {
  if (!m.zones.indicators.length || m.zones.indicators.some((i) => i.words?.help)) return null;
  const nations = Object.values(m.zones.nations ?? {}).map((n) => n.name);
  return `“Best” and “worst” compare neighbourhoods on official deprivation measures${nations.length > 1 ? `, within each nation (${nations.join(", ")}) separately` : ""}.`;
}

export function getLevel(f: NeighbourhoodFilters, c: Criterion): number {
  const v = c.kind === "walkability" ? f.walkability : (f.deprivation[c.id] ?? 0);
  // decile 1 lets every area through, so it means "off"
  return c.kind === "deprivation" && v <= 1 ? 0 : v;
}

export function withLevel(f: NeighbourhoodFilters, c: Criterion, value: number): NeighbourhoodFilters {
  if (c.kind === "walkability") return { ...f, walkability: value };
  return { ...f, deprivation: { ...f.deprivation, [c.id]: value } };
}

/** The share an offered level names: "Avoid the worst 30%" at 4, "Best 30%" at 8, "Top 70%" at 4. */
const shares = (value: number): number[] => [(11 - value) * 10, (value - 1) * 10];

/**
 * Words for a decile the scale doesn't offer (older links carry them), copied from the
 * criterion's own nearest level on the same side of the middle with its percentage swapped:
 * "Best 30%" gives "Best 40%", "Avoid the highest 30%" gives "Avoid the highest 20%". So the
 * wording stays the region's. Null when no offered level names a percentage.
 */
function fromNearest(c: Criterion, value: number, field: "label" | "short"): string | null {
  const side = (v: number) => v >= 6;
  const near = c.levels.filter((l) => l.value > 1 && side(l.value) === side(value)).sort((a, b) => Math.abs(a.value - value) - Math.abs(b.value - value));
  for (const l of near) {
    const [top, bottom] = shares(l.value);
    const [wantTop, wantBottom] = shares(value);
    if (l[field].includes(`${top}%`)) return l[field].replace(`${top}%`, `${wantTop}%`);
    if (l[field].includes(`${bottom}%`)) return l[field].replace(`${bottom}%`, `${wantBottom}%`);
  }
  return null;
}

/** Words for any stored value, including ones older links carry that aren't an offered level. */
export function levelLabel(c: Criterion, value: number): string {
  const known = c.levels.find((l) => l.value === value);
  if (known) return known.label;
  if (c.kind === "walkability") return `Walkability ${value}+`;
  if (value <= 1) return c.levels.find((l) => l.value === 0)?.label ?? "Any";
  return fromNearest(c, value, "label") ?? `${value} or more out of 10`;
}

/** The levels to offer: the standard ones plus the current value when it's off the scale. */
export function levelsFor(c: Criterion, value: number): Level[] {
  if (c.levels.some((l) => l.value === value)) return c.levels;
  const short = c.kind === "walkability" ? `${value}+` : (fromNearest(c, value, "short") ?? `${value}+`);
  return [...c.levels, { value, label: levelLabel(c, value), short }].sort((a, b) => a.value - b.value);
}

export function activeCriteria(f: NeighbourhoodFilters, criteria: Criterion[]): { criterion: Criterion; value: number }[] {
  return criteria.map((criterion) => ({ criterion, value: getLevel(f, criterion) })).filter((x) => x.value > 0);
}

/** The next looser offered level (0 when already at the loosest). */
export function relaxed(c: Criterion, value: number): number {
  return [...c.levels].reverse().find((l) => l.value < value)?.value ?? 0;
}

/** A short phrase for a chip: "Very walkable", "Crime: better half", "Hardship: lower half". */
export function chipText(c: Criterion, value: number): string {
  const words = levelLabel(c, value);
  if (c.kind === "walkability") return words;
  return `${c.chip}: ${words.charAt(0).toLowerCase()}${words.slice(1)}`;
}
