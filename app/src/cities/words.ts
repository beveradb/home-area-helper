/** City Finder's phrases: one place, so a filter, a row and the empty list say the same thing. */

import type { CityCriterion, CityTown } from "@homearea/engine";
import { FROM_STATION } from "../state/types";
import { byMode, t } from "../words";
import type { CityFilters, TownMinutes } from "./filter";

/** With less time to spare than this, only the streets near the station are within the limit. */
const TIGHT_MIN = 8;

const number = (n: number) => n.toLocaleString("en-GB");

/** "215,000 people": the count is an estimate, so it isn't given to the last person. */
export function people(n: number): string {
  const step = n >= 100_000 ? 1000 : 100;
  return `${number(Math.round(n / step) * step)} people`;
}

export function money(v: number, unit?: string): string {
  return new Intl.NumberFormat("en-GB", { style: "currency", currency: unit ?? "GBP", maximumFractionDigits: 0, currencyDisplay: "narrowSymbol" }).format(v);
}

/** "71%", "£233,000", "6" */
export const figure = (c: CityCriterion, v: number): string => (c.kind === "share" ? `${Math.round(v * 100)}%` : c.kind === "money" ? money(v, c.unit) : number(v));

/** A filter's choice: "3 or more", "Half or more", "Up to £250,000". */
export function level(c: CityCriterion, v: number): string {
  if (c.kind === "money") return `Up to ${money(v, c.unit)}`;
  if (c.kind === "count") return `${number(v)} or more`;
  const part = { 0.25: "A quarter", 0.5: "Half", 0.75: "Three quarters" }[v] ?? `${Math.round(v * 100)}%`;
  return `${part} or more`;
}

const lower = (s: string) => s.charAt(0).toLowerCase() + s.slice(1);

/** One fact in a town's row: "6 independent cafés", "71% very walkable streets", "£233,000 typical house price". */
export function fact(c: CityCriterion, town: CityTown): string {
  const v = town.values[c.id];
  if (v === undefined) return `No figure for ${lower(c.label)}`;
  return `${figure(c, v)} ${lower(c.label)}`;
}

/** A town's facts: its size, then only what was asked about. */
export function facts(town: CityTown, f: CityFilters, criteria: CityCriterion[], minutes: TownMinutes, sort: string, locale?: string | null): string[] {
  const out = [people(town.people)];
  const m = minutes?.[town.id];
  if (f.journey && m) {
    const { mode, minutes: most, toStation, label } = f.journey;
    // what is left of the time is a short walk from the station: say so before someone goes looking for areas
    const station = FROM_STATION.includes(mode);
    const ride = station && toStation && toStation !== "walk" ? toStation : null;
    const tight = station && !ride && most - m < TIGHT_MIN;
    // a ride to the station comes on top of the limit, and isn't in the time
    out.push(`${m} min ${byMode(mode, locale)} to ${label}${tight ? ", only close to the station" : ride ? `, plus a ${t(locale).modeNoun[ride]} to the station` : ""}`);
  }
  for (const c of criteria) if ((f.values[c.id] ?? 0) > 0 || sort === c.id) out.push(fact(c, town));
  return out;
}

/** The name of a filter for "Drop …": "“Independent cafés: 10 or more”". */
export function filterName(id: string, f: CityFilters, criteria: CityCriterion[], locale?: string | null): string {
  if (id === "people") return `At least ${people(f.people)}`;
  if (id === "journey" && f.journey) return `${f.journey.minutes} min ${byMode(f.journey.mode, locale)} to ${f.journey.label}`;
  const c = criteria.find((x) => x.id === id);
  return c ? `${c.label}: ${lower(level(c, f.values[id]))}` : id;
}

/** "12 towns have no figure for typical house price, so they aren’t in the list." */
export function leftOutText(id: string, towns: number, criteria: CityCriterion[]): string {
  const what = lower(criteria.find((c) => c.id === id)?.label ?? id);
  return towns === 1 ? `1 town has no figure for ${what}, so it isn’t in the list.` : `${number(towns)} towns have no figure for ${what}, so they aren’t in the list.`;
}

export const townsFit = (n: number): string => (n === 0 ? "No town fits all of that" : n === 1 ? "1 town fits" : `${number(n)} towns fit`);
