import type { LngLat, Mode, PropertyPrefs } from "@homearea/engine";

export interface TargetDraft {
  id: string;
  /** what the user typed or picked ("Peterborough station", "PE1 1QL") */
  label: string;
  /** resolved location; null until geocoded/picked */
  at: LngLat | null;
  /** minutes per mode (0 = off) */
  modes: Partial<Record<Mode, number>>;
  /** minimum decile per indicator (0 = off) */
  filters: Record<string, number>;
  /** used when no travel mode is set (miles) */
  fallbackMiles: number;
  /** optional cap on distance (miles); 0 = none */
  maxMiles: number;
}

export interface SearchState {
  targets: TargetDraft[];
  combine: "all" | "any";
  prefs: PropertyPrefs;
}

export const DEFAULT_PREFS: PropertyPrefs = { channel: "rent", propertyType: "any" };

let counter = 0;
export const newId = () => `t${Date.now().toString(36)}${(counter++).toString(36)}`;

export function newTarget(partial: Partial<TargetDraft> = {}): TargetDraft {
  return { id: newId(), label: "", at: null, modes: {}, filters: {}, fallbackMiles: 1, maxMiles: 0, ...partial };
}

export const MILE_M = 1609.344;
