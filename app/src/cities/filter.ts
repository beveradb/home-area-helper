/** Which towns fit, and in what order. Towns are never scored: each filter and each order is one plain number. */

import type { CitiesFile, CityTown, LngLat, Mode, StationAccess } from "@homearea/engine";

export interface CityJourney {
  label: string;
  at: LngLat;
  mode: Mode;
  minutes: number;
  toStation?: StationAccess;
}

export interface CityFilters {
  /** at least this many people (0: any) */
  people: number;
  /** by criterion id: the least a town may have, or for money the most (0: any) */
  values: Record<string, number>;
  journey: CityJourney | null;
}

export const noCityFilters = (): CityFilters => ({ people: 0, values: {}, journey: null });

/** The sizes the "At least … people" filter offers. */
export const PEOPLE_LEVELS = [10_000, 25_000, 50_000, 100_000, 250_000];

/** Minutes to the journey's place by town id; null: too far, or no way there. Null as a whole: not known yet. */
export type TownMinutes = Record<string, number | null> | null;

/** One test for each filter in use, by the id it is named by ("people", "journey", or a criterion's). */
function tests(file: CitiesFile, f: CityFilters, minutes: TownMinutes): { id: string; ok: (t: CityTown) => boolean }[] {
  const out: { id: string; ok: (t: CityTown) => boolean }[] = [];
  if (f.journey && minutes) {
    const most = f.journey.minutes;
    out.push({ id: "journey", ok: (t) => (minutes[t.id] ?? Infinity) <= most });
  }
  if (f.people > 0) out.push({ id: "people", ok: (t) => t.people >= f.people });
  for (const c of file.criteria) {
    const want = f.values[c.id] ?? 0;
    if (!(want > 0)) continue;
    out.push({
      id: c.id,
      ok: (t) => {
        const v = t.values[c.id];
        return v !== undefined && (c.kind === "money" ? v <= want : v >= want);
      },
    });
  }
  return out;
}

export function matchTowns(file: CitiesFile, f: CityFilters, minutes: TownMinutes): CityTown[] {
  const all = tests(file, f, minutes);
  return file.towns.filter((t) => all.every((x) => x.ok(t)));
}

/** For an empty list: the one filter that brings back the most towns when it's taken off (null: no single one does). */
export function blockingFilter(file: CitiesFile, f: CityFilters, minutes: TownMinutes): { id: string; towns: number } | null {
  const all = tests(file, f, minutes);
  const freed = all.map(({ id }) => ({ id, towns: file.towns.filter((t) => all.every((x) => x.id === id || x.ok(t))).length }));
  const best = freed.sort((a, b) => b.towns - a.towns)[0];
  return best?.towns ? best : null;
}

/** "people", "journey" or a criterion's id. Most first; for journeys and prices, least first. */
export function sortTowns(towns: CityTown[], by: string, file: CitiesFile, minutes: TownMinutes): CityTown[] {
  const least = by === "journey" || file.criteria.find((c) => c.id === by)?.kind === "money";
  const value = (t: CityTown): number | null => (by === "people" ? t.people : by === "journey" ? (minutes?.[t.id] ?? null) : (t.values[by] ?? null));
  return [...towns].sort((a, b) => {
    const x = value(a);
    const y = value(b);
    if (x === null || y === null) return (x === null ? 1 : 0) - (y === null ? 1 : 0) || b.people - a.people;
    return (least ? x - y : y - x) || b.people - a.people;
  });
}
