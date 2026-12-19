/** Which towns fit, and in what order. Towns are never scored: each filter and each order is one plain number. */

import { type CitiesFile, type CityTown, haversineM, type LngLat, type Mode, type PricesFile, type StationAccess } from "@homearea/engine";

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

interface Test {
  id: string;
  ok: (t: CityTown) => boolean;
  /** the town has no figure to test */
  blank?: (t: CityTown) => boolean;
}

/** One test for each filter in use, by the id it is named by ("people", "journey", or a criterion's). */
function tests(file: CitiesFile, f: CityFilters, minutes: TownMinutes): Test[] {
  const out: Test[] = [];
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
      blank: (t) => t.values[c.id] === undefined,
      ok: (t) => {
        const v = t.values[c.id];
        return v !== undefined && (c.kind === "money" ? v <= want : v >= want);
      },
    });
  }
  return out;
}

/**
 * The towns with one type of home's prices in place of every type's: the filter, the order and the
 * words then all follow it. The file as it is for any type, or a type it hasn't.
 */
export function ofType(file: CitiesFile, prices: PricesFile | null, type: string | null): CitiesFile {
  const kind = prices?.types.find((t) => t.id === type);
  if (!prices || !kind || !file.criteria.some((c) => c.id === prices.of)) return file;
  const of = prices.of;
  return {
    ...file,
    criteria: file.criteria.map((c) => (c.id === of ? { ...c, label: kind.price, how: prices.how } : c)),
    towns: file.towns.map((t) => {
      const { [of]: _, ...rest } = t.values;
      const v = prices.towns[t.id]?.[kind.id];
      return { ...t, values: v === undefined ? rest : { ...rest, [of]: v } };
    }),
  };
}

/** The filters a town doesn't meet, by id. One it has no figure for is `unknown`, not missed. */
export const misses = (file: CitiesFile, f: CityFilters, minutes: TownMinutes, t: CityTown): string[] => tests(file, f, minutes).filter((x) => !x.ok(t) && !x.blank?.(t)).map((x) => x.id);

/** The filters that can't be told for a town, by id: it has no figure for them. */
export const unknown = (file: CitiesFile, f: CityFilters, t: CityTown): string[] => tests(file, f, null).filter((x) => x.blank?.(t)).map((x) => x.id);

/** How many towns are out of the list only for want of a figure, by the filter that needs it. */
export function leftOut(file: CitiesFile, f: CityFilters, minutes: TownMinutes): { id: string; towns: number }[] {
  const all = tests(file, f, minutes);
  const only = file.towns.filter((t) => all.some((x) => x.blank?.(t)) && all.every((x) => x.ok(t) || x.blank?.(t)));
  return all.map((x) => ({ id: x.id, towns: only.filter((t) => x.blank?.(t)).length })).filter((x) => x.towns > 0);
}

/** A bigger town this close (metres) says which of two towns of one name is meant. */
const BESIDE_M = 40_000;
/** How well known a town is likely to be, by its size: a name people can place beats a nearer one they can't. */
const known = (people: number) => (people >= 100_000 ? 2 : people >= 50_000 ? 1 : 0);

/** What to call each town, by id. Towns of one name are told apart by the bigger town near them: "Newport, near Cardiff". */
export function townNames(file: CitiesFile): Record<string, string> {
  const count = new Map<string, number>();
  for (const t of file.towns) count.set(t.name, (count.get(t.name) ?? 0) + 1);
  return Object.fromEntries(
    file.towns.map((t) => {
      if (count.get(t.name) === 1) return [t.id, t.name];
      const near = file.towns
        .filter((x) => x.people > t.people && x.name !== t.name)
        .map((x) => ({ x, m: haversineM(t.point, x.point) }))
        .filter(({ m }) => m <= BESIDE_M)
        .sort((a, b) => known(b.x.people) - known(a.x.people) || a.m - b.m)[0];
      return [t.id, near ? `${t.name}, near ${near.x.name}` : t.name];
    }),
  );
}

export const inRing = ([x, y]: LngLat, ring: [number, number][]): boolean => {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i];
    const [xj, yj] = ring[j];
    if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
};

/** A place someone looked up this far from a town's middle (metres) still means that town. */
const NEAR_TOWN_M = 10_000;

/**
 * The town a place is in, or the nearest one close by. Places are looked up with the app's own
 * search, which knows their other names, so "Vienna" finds Wien.
 */
export function townAtPoint(file: CitiesFile, at: LngLat): CityTown | null {
  const inside = file.towns.filter((t) => t.outline.some((r) => inRing(at, r)));
  const near = (inside.length ? inside : file.towns).map((t) => ({ t, m: haversineM(at, t.point) })).sort((a, b) => a.m - b.m)[0];
  return near && (inside.length || near.m <= NEAR_TOWN_M) ? near.t : null;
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
