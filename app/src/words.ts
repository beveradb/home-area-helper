/** Plain-language phrases shared by chips, cards and sheets. */

import type { AreaInfo, Mode, RegionManifest } from "@homearea/engine";
import { STATION_CATS, type TransitMode, DEFAULT_TRANSIT_TUNING } from "@homearea/engine";
import { activeCriteria, chipText, type Criterion } from "./criteria";
import type { AreaDraft, NeighbourhoodFilters, TargetDraft } from "./state/types";
import { FROM_STATION, stationRide } from "./state/types";

export const MINUTE_CHOICES = [5, 10, 15, 20, 25, 30, 40, 45, 50, 60, 75, 90, 105, 120];
export const DEFAULT_MINUTES: Partial<Record<Mode, number>> = { walk: 20, cycle: 30, drive: 30, bus: 30, coach: 60, train: 45, transit: 45 };
const TRANSIT_MODES: Mode[] = ["bus", "coach", "train", "transit"];

export type Locale = "en-GB" | "en-US";

/**
 * The phrases that differ between regions' English. Everything else in the interface is shared.
 * A region picks its set with `manifest.locale`; manifests without one are British.
 */
export interface Phrases {
  locale: Locale;
  /** lower case; capitalise with `cap()` */
  neighbourhood: string;
  neighbourhoods: string;
  colour: string;
  coloured: string;
  /** what people call the code on their address */
  postcode: string;
  placePlaceholder: string;
  areaPlaceholder: string;
  /** when nothing matches, with the region's name */
  noPlaces(region: string): string;
  /** the kinds of place someone travels to regularly: "Work, a school, a station" */
  placeKinds: string;
  /** the name of each way of travelling, on its pill */
  modeLabel: Record<string, string>;
  /** "30 min cycle", "20 min bike ride" */
  modeNoun: Record<string, string>;
  /** what a region without timetables can't do yet, said once under the travel choices */
  modesNotHere: string;
  currency: string;
  flats: string;
  /** ISO code prices are formatted in when a listing names none */
  currencyCode: string;
  /** after a monthly rent: "$1,450/mo", "£950 pcm" */
  perMonth: string;
  /** after a weekly rent (New Zealand): "$720 pw" */
  perWeek: string;
  /** one home of the kind `flats` names, lower case */
  flat: string;
  /** under homes on the map once "Show homes" has been pressed: what that press covers, and the way out */
  homesReminder: string;
}

const EN_GB: Phrases = {
  locale: "en-GB",
  neighbourhood: "neighbourhood",
  neighbourhoods: "neighbourhoods",
  colour: "colour",
  coloured: "coloured",
  postcode: "postcode",
  placePlaceholder: "Address, place or postcode",
  areaPlaceholder: "Town, address or postcode",
  noPlaces: (region) => `Nothing in ${region} matches that. Try a postcode, a street or a nearby town, or paste coordinates or a link from a map app.`,
  placeKinds: "Work, a school, a station",
  modeLabel: { walk: "Walk", cycle: "Cycle", drive: "Drive", bus: "Bus", coach: "Coach", train: "Train, Tube & tram", transit: "Any public transport" },
  modeNoun: { walk: "walk", cycle: "cycle", drive: "drive", bus: "bus", coach: "coach", train: "train", transit: "public transport" },
  modesNotHere: "Bus, coach and train journeys aren’t available here yet.",
  currency: "£",
  flats: "Flats",
  currencyCode: "GBP",
  perMonth: " pcm",
  perWeek: " pw",
  flat: "flat",
  homesReminder: "Homes load for each area you open. Hide homes to stop.",
};

const EN_US: Phrases = {
  locale: "en-US",
  neighbourhood: "neighborhood",
  neighbourhoods: "neighborhoods",
  colour: "color",
  coloured: "colored",
  postcode: "ZIP code",
  placePlaceholder: "Address, place or ZIP code",
  areaPlaceholder: "Town, address or ZIP code",
  noPlaces: (region) => `Nothing in ${region} matches that. Try a ZIP code, a street or a nearby town, or paste coordinates or a link from a map app.`,
  placeKinds: "Work, a school, a hospital",
  modeLabel: { walk: "Walk", cycle: "Bike", drive: "Drive", bus: "Bus", coach: "Intercity bus", train: "Train", transit: "Any public transit" },
  modeNoun: { walk: "walk", cycle: "bike ride", drive: "drive", bus: "bus ride", coach: "intercity bus ride", train: "train ride", transit: "transit ride" },
  modesNotHere: "Bus and train journeys aren’t available here yet.",
  currency: "$",
  flats: "Apartments",
  currencyCode: "USD",
  perMonth: "/mo",
  perWeek: "/wk",
  flat: "apartment",
  homesReminder: "Homes load for each area you open. Hide homes to stop.",
};

/** The phrases for a region's locale (British when the manifest names none, or one we lack). */
export function t(locale?: string | null): Phrases {
  return locale === "en-US" ? EN_US : EN_GB;
}

export const cap = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1);

/** The name of a way of travelling in the region's words (not the manifest's own label). */
export function modeLabel(m: Mode, manifest: RegionManifest): string {
  // a region with timetables names its own vehicles ("Train, metro & tram" has no Tube)
  if (manifest.transit && TRANSIT_MODES.includes(m) && manifest.modes[m]?.label) return manifest.modes[m].label;
  return t(manifest.locale).modeLabel[m] ?? manifest.modes[m]?.label ?? m;
}

/** The arrive-by time as the region writes it: "09:00", or "9 am". */
export function clock(hhmm: string, locale?: string | null): string {
  if (t(locale).locale !== "en-US") return hhmm;
  const [h, min] = hhmm.split(":").map(Number);
  if (!Number.isFinite(h) || !Number.isFinite(min)) return hhmm;
  return `${h % 12 || 12}${min ? `:${String(min).padStart(2, "0")}` : ""} ${h < 12 ? "am" : "pm"}`;
}

/** "08:30 and 09:00": when a public transport journey has to get in. */
export function arrivalWindow(manifest: RegionManifest): string {
  const [h, m] = manifest.arriveBy.split(":").map(Number);
  const first = h * 60 + m - DEFAULT_TRANSIT_TUNING.arriveSpanS / 60;
  const from = `${String(Math.floor(first / 60)).padStart(2, "0")}:${String(first % 60).padStart(2, "0")}`;
  return `${clock(from, manifest.locale)} and ${clock(manifest.arriveBy, manifest.locale)}`;
}

/** Which journey a public transport time is: the engine's rule (`arriveSpanS`), in words. */
export function journeyCounted(manifest: RegionManifest): string {
  const us = t(manifest.locale).locale === "en-US";
  return `the quickest ${us ? "trip" : "journey"} that gets in between ${arrivalWindow(manifest)}, with the walks and any wait for a connection. Waiting after you arrive isn’t counted.`;
}

// the same in every locale so far
const BY: Record<string, string> = { walk: "on foot", cycle: "by bike", drive: "by car", bus: "by bus", coach: "by coach", train: "by train", transit: "by public transport" };

const BY_US: Record<string, string> = { coach: "by intercity bus", transit: "by transit" };

export const byMode = (m: Mode, locale?: string | null): string => (locale === "en-US" ? BY_US[m] : undefined) ?? BY[m] ?? m;

export function areaSize(km2: number, imperial: boolean): string {
  const x = imperial ? km2 / 2.58999 : km2;
  return `${x.toFixed(x < 10 ? 1 : 0)} ${imperial ? "sq miles" : "km²"}`;
}

/** The region's ways of travelling that start at a station someone could ride to: not where they are all buses and trams. */
export function stationModes(manifest?: RegionManifest): Mode[] {
  if (!manifest) return FROM_STATION;
  const cats = manifest.transit?.modes;
  return FROM_STATION.filter((m) => manifest.modes[m]?.enabled !== false && (!cats?.[m as TransitMode] || cats[m as TransitMode]!.some((c) => STATION_CATS.has(c))));
}

/** "30 min cycle to Leeds station", "20 min bike ride to Work", "60 min train to London, plus a cycle to the station" (or just the place until a way to travel is chosen). */
export function targetChip(target: TargetDraft, manifest?: RegionManifest): string {
  // ways of travelling the region can't answer yet (from older links) are left out of the words
  const modes = (Object.entries(target.modes) as [Mode, number][]).filter(([m, v]) => v > 0 && manifest?.modes[m]?.enabled !== false);
  const place = target.label || "a place";
  if (!modes.length) return place;
  const noun = t(manifest?.locale).modeNoun;
  const ride = modes.some(([m]) => stationModes(manifest).includes(m)) ? stationRide(target) : null;
  return `${modes.map(([m, v]) => `${v} min ${noun[m] ?? m}`).join(" or ")} to ${place}${ride ? `, plus a ${noun[ride]} to the station` : ""}`;
}

/** A distance stored in miles, said in the region's units: "3 miles", "1 mile", "4.8 km". */
export function distance(miles: number, imperial: boolean): string {
  if (imperial) return `${miles} ${miles === 1 ? "mile" : "miles"}`;
  const km = miles * 1.609344;
  return `${km < 10 ? Math.round(km * 10) / 10 : Math.round(km)} km`;
}

export function areaChip(a: AreaDraft, imperial: boolean): string {
  if (a.kind === "bbox") return a.label && a.label !== "the map view" ? `In ${a.label}` : "In the map area";
  return `Within ${distance(a.miles, imperial)} of ${a.label || "a place"}`;
}

export function neighbourhoodChip(f: NeighbourhoodFilters, criteria: Criterion[], locale?: string | null): string {
  const on = activeCriteria(f, criteria);
  if (!on.length) return `Any ${t(locale).neighbourhood}`;
  const first = on.slice(0, 2).map((x) => chipText(x.criterion, x.value));
  return on.length > 2 ? `${first.join(", ")} +${on.length - 2}` : first.join(", ");
}

/** "from 14 min by bike", naming the place when there are several. */
export function journeyText(area: AreaInfo, targets: { label: string }[], locale?: string | null): string {
  if (!area.minutes.length) return "";
  const many = targets.length > 1;
  // "from" with several places too: "1 min by bike to Alexanderplatz" reads as the whole trip
  return area.minutes.map((m) => `from ${m.minutes} min ${byMode(m.mode, locale)}${many ? ` to ${targets[m.target]?.label ?? "your place"}` : ""}`).join(", ");
}

/** "Homes in Headingley", "Homes near Yaxley", "Homes 2 miles north of Leeds". */
export function homesIn(name: string): string {
  return /^(\d|Around |Near )/.test(name) ? `Homes ${name.charAt(0).toLowerCase()}${name.slice(1)}` : `Homes in ${name}`;
}

export function modesNotHere(manifest: RegionManifest): string | null {
  if (manifest.transit) return null; // the region has timetables: what it lacks, it lacks
  const off = (Object.entries(manifest.modes) as [Mode, { label: string; enabled: boolean }][]).filter(([, m]) => !m.enabled);
  return off.length ? t(manifest.locale).modesNotHere : null;
}

/**
 * The day the public transport times are for, said once a public transport mode is chosen:
 * "Public transport times follow the timetable for Tuesday 15 December, …" (null without timetables)
 */
export function timetableNote(manifest: RegionManifest, modes: Partial<Record<Mode, number>>): string | null {
  const tr = manifest.transit;
  if (!tr || !TRANSIT_MODES.some((m) => (modes[m] ?? 0) > 0)) return null;
  const d = new Date(`${tr.date}T12:00:00Z`);
  const us = t(manifest.locale).locale === "en-US";
  const day = d.toLocaleDateString(us ? "en-US" : "en-GB", { weekday: "long", day: "numeric", month: "long", timeZone: "UTC" });
  // timetables hold a morning: a limit that could start before it finds only the later arrivals
  const longest = Math.max(...TRANSIT_MODES.map((m) => modes[m] ?? 0));
  const starts = tr.windowStartS;
  const early = starts !== undefined && longest * 60 > tr.windowS - DEFAULT_TRANSIT_TUNING.arriveSpanS
    ? ` Only ${us ? "trips" : "journeys"} setting off after ${clock(`${String(Math.floor(starts / 3600)).padStart(2, "0")}:${String((starts / 60) % 60).padStart(2, "0")}`, manifest.locale)} are included.`
    : "";
  return us
    ? `Transit times follow the schedule for ${day}: ${journeyCounted(manifest)}${early}`
    : `Public transport times follow the timetable for ${day}: ${journeyCounted(manifest)}${early}`;
}

/** "walkability and deprivation", "walkability and hardship": what the region's criteria are about. */
export function criteriaNames(criteria: Criterion[]): string {
  const walk = criteria.find((c) => c.kind === "walkability");
  const index = criteria.find((c) => c.kind !== "walkability");
  return [walk, index].filter((c): c is Criterion => !!c).map((c) => c.chip.toLowerCase()).join(" and ");
}

/** "Lisburn", "Lisburn and Bangor", "Lisburn, Bangor and Holywood". */
export function listWords(items: string[]): string {
  return items.length < 2 ? (items[0] ?? "") : `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

/** A failed search in our words: the browser's own for a lost connection ("Failed to fetch", "Load failed") help no one. */
export function searchError(raw: string | null | undefined): string {
  if (!raw) return "Something went wrong running the search.";
  return /failed to fetch|load failed|networkerror|network (error|connection)|^HTTP \d/i.test(raw) ? "We couldn’t load the map data. Check your connection, then try again." : raw;
}
