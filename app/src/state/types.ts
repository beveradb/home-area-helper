import type { LngLat, Mode, PropertyPrefs, StationAccess } from "@homearea/engine";

export interface TargetDraft {
  id: string;
  /** what the user typed or picked ("Peterborough station", "PE1 1QL") */
  label: string;
  /** resolved location; null until geocoded/picked */
  at: LngLat | null;
  /** minutes per mode (0 = off) */
  modes: Partial<Record<Mode, number>>;
  /** public transport: how they'd get from home to the station (absent: on foot) */
  toStation?: StationAccess;
  /** used when no travel mode is set (miles) */
  fallbackMiles: number;
  /** optional cap on distance (miles); 0 = none */
  maxMiles: number;
}

/** Ways of travelling that can start at a station someone rides or drives to; a bus stop is walked to. */
export const FROM_STATION: Mode[] = ["coach", "train", "transit"];

/** How they'd ride to the station, when the search has a journey that starts at one (null: on foot). */
export function stationRide(t: Pick<TargetDraft, "modes" | "toStation">): "cycle" | "drive" | null {
  if (t.toStation !== "cycle" && t.toStation !== "drive") return null;
  return FROM_STATION.some((m) => (t.modes[m] ?? 0) > 0) ? t.toStation : null;
}

/** Where to look: needed when there's no commute target, optional otherwise. */
export type AreaDraft =
  | { kind: "circle"; label: string; at: LngLat | null; miles: number }
  | { kind: "bbox"; label: string; bbox: [number, number, number, number] };

export interface NeighbourhoodFilters {
  /** minimum decile per indicator (0 = off) */
  deprivation: Record<string, number>;
  /** minimum walkability score (0 = off) */
  walkability: number;
}

export interface SearchState {
  targets: TargetDraft[];
  combine: "all" | "any";
  filters: NeighbourhoodFilters;
  area: AreaDraft | null;
  prefs: PropertyPrefs;
}

export const DEFAULT_PREFS: PropertyPrefs = { channel: "rent", propertyType: "any" };

let counter = 0;
export const newId = () => `t${Date.now().toString(36)}${(counter++).toString(36)}`;

export function newTarget(partial: Partial<TargetDraft> = {}): TargetDraft {
  return { id: newId(), label: "", at: null, modes: {}, fallbackMiles: 1, maxMiles: 0, ...partial };
}

/** Walkability thresholds the UI offers (0 = off). Links snap to these. */
export const WALK_CHOICES = [0, 30, 50, 60, 70, 80, 90];

/** The strictest offered threshold that's no stricter than `v`. */
export function snapWalk(v: number): number {
  return WALK_CHOICES.filter((c) => c <= v).pop() ?? 0;
}

export const noFilters = (): NeighbourhoodFilters => ({ deprivation: {}, walkability: 0 });

/**
 * Searches saved or shared before filters became search-wide (2026-11) carried deprivation
 * filters on each target. Merge them, keeping the strictest value per indicator: with
 * "all targets" that's exactly the old result; with "any target" it's a close, safe reading.
 */
export function mergeTargetFilters(perTarget: Record<string, number>[]): Record<string, number> {
  const out: Record<string, number> = {};
  // own keys only: "constructor" would otherwise start from Object's own function and come out NaN
  for (const f of perTarget) for (const [k, v] of Object.entries(f ?? {})) if (v > 0) out[k] = Math.max(Object.hasOwn(out, k) ? out[k] : 0, v);
  return out;
}

/** A search of any vintage: current, or with per-target filters (saved before 2026-11). */
export type AnySearch = Omit<Partial<SearchState>, "targets"> & { targets: (TargetDraft & { filters?: Record<string, number> })[] };

/** Bring a stored or decoded search (any vintage) up to the current shape. */
export function normaliseSearch(s: AnySearch): SearchState {
  const legacy = mergeTargetFilters(s.targets.map((t) => t.filters ?? {}));
  const targets = s.targets.map(({ filters: _f, ...t }) => t as TargetDraft);
  return {
    targets: targets.length ? targets : [newTarget()],
    combine: s.combine === "any" ? "any" : "all",
    filters: {
      deprivation: { ...legacy, ...(s.filters?.deprivation ?? {}) },
      walkability: s.filters?.walkability ?? 0,
    },
    area: s.area ?? null,
    prefs: s.prefs ?? { ...DEFAULT_PREFS },
  };
}

export const MILE_M = 1609.344;
