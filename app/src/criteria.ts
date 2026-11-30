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
  help?: string;
  /** shown up front; the rest sit behind "More detail" */
  featured: boolean;
  levels: Level[];
  /** captions for the two ends of the scale */
  ends: [string, string];
  /** names of nations that don't publish this indicator */
  missingIn: string[];
}

/** Shown without opening "More detail" (Andrew, 2026-11-29). */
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

export function buildCriteria(m: RegionManifest): Criterion[] {
  const nations = Object.keys(m.zones.nations ?? {});
  const out: Criterion[] = [];
  if (m.walkability)
    out.push({
      id: "walkability",
      kind: "walkability",
      label: "Walkability",
      help: "How many everyday places (shops, food, cafés, parks, schools) are a short walk away, scored 0 to 100.",
      featured: true,
      levels: WALK_LEVELS,
      ends: ["Anywhere", "Everything on foot"],
      missingIn: [],
    });
  for (const ind of m.zones.indicators)
    out.push({
      id: ind.id,
      kind: "deprivation",
      label: ind.label,
      featured: FEATURED_INDICATORS.includes(ind.id),
      levels: DECILE_LEVELS,
      ends: ["Anywhere", "Only the best areas"],
      missingIn: nations.filter((n) => !ind.nations?.[n]).map((n) => m.zones.nations[n].name),
    });
  return out;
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

/** Words for any stored value, including ones older links carry that aren't an offered level. */
export function levelLabel(c: Criterion, value: number): string {
  const known = c.levels.find((l) => l.value === value);
  if (known) return known.label;
  if (c.kind === "walkability") return `Walkability ${value}+`;
  if (value <= 1) return "Any";
  return value <= 5 ? `Avoid the worst ${(value - 1) * 10}%` : `Best ${(11 - value) * 10}%`;
}

/** The levels to offer: the standard ones plus the current value when it's off the scale. */
export function levelsFor(c: Criterion, value: number): Level[] {
  if (c.levels.some((l) => l.value === value)) return c.levels;
  const short = c.kind === "walkability" ? `${value}+` : `Top ${(11 - value) * 10}%`;
  return [...c.levels, { value, label: levelLabel(c, value), short }].sort((a, b) => a.value - b.value);
}

export function activeCriteria(f: NeighbourhoodFilters, criteria: Criterion[]): { criterion: Criterion; value: number }[] {
  return criteria.map((criterion) => ({ criterion, value: getLevel(f, criterion) })).filter((x) => x.value > 0);
}

/** The next looser offered level (0 when already at the loosest). */
export function relaxed(c: Criterion, value: number): number {
  return [...c.levels].reverse().find((l) => l.value < value)?.value ?? 0;
}

/** A short phrase for a chip: "Very walkable", "Crime: better half". */
export function chipText(c: Criterion, value: number): string {
  const words = levelLabel(c, value);
  if (c.kind === "walkability") return words;
  const name = c.id === "overall" ? "Deprivation" : c.label;
  return `${name}: ${words.charAt(0).toLowerCase()}${words.slice(1)}`;
}
