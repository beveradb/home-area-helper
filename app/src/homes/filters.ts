/**
 * The same checks the listings service makes, so the homes already on the map can be narrowed at
 * once while the service is asked. The catalogue itself is the engine's (`homeFilters.ts`).
 */

import { type Entry, entry, type FilterValue } from "@homearea/engine";
import type { Listing, ListingFilters } from "./types";

export { type Channel, type FilterValue, type More, type Kind, type Choice, type Entry, ENTRIES, SECTIONS, entry, MAX_KEYS, MAX_TEXT, sourceFor, entriesFor, choicesFor, sanitiseMore, effective, activeCount, upstreamIds, withLegacy, sourceParams, rightmoveOnly } from "@homearea/engine";

// complete on both channels (every min/max entry is): an unknown value passes a check we make ourselves
const ours = (e: Entry) => e.complete === true && (e.tag !== undefined || e.field !== undefined || e.kind === "types");
// "otherType": a home that's none of the choices is still of a known type, so a type filter leaves it out (as the service)
const typeTags = (e: Entry) => new Set(["otherType", ...(Array.isArray(e.choices) ? e.choices : Object.values(e.choices ?? {}).flat()).map(([v]) => String(v))]);

/** Whether a home passes one filter: on what its listing says, or its source having applied it. As the service's `check`. */
export function check(id: string, home: Listing, v: FilterValue): boolean {
  const e = entry(id);
  if (!e) return true;
  const tags = new Set(home.tags ?? []);
  const stamped = tags.has(`ok:${id}`);
  switch (e.kind) {
    case "category": {
      if (v === "either") return true;
      const known = !!e.tag && tags.has(e.tag);
      return v === "hide" ? !known : known || stamped;
    }
    case "flag":
      return (!!e.tag && tags.has(e.tag)) || stamped;
    case "types": {
      const all = typeTags(e);
      const known = [...tags].filter((t) => all.has(t));
      return !known.length || known.some((t) => String(v).split(",").includes(t)) || stamped;
    }
    case "text": {
      const text = e.field ? (home as unknown as Record<string, unknown>)[e.field] : undefined;
      if (typeof text === "string" && text) {
        const low = text.toLowerCase();
        return String(v).toLowerCase().split(/\s+/).filter(Boolean).every((w) => low.includes(w));
      }
      return stamped;
    }
  }
  const value = e.field ? (home as unknown as Record<string, unknown>)[e.field] : undefined;
  if (value === undefined || value === null) return stamped || ours(e);
  if (e.kind === "min") return (value as number) >= (v as number);
  if (e.kind === "max") return (value as number) <= (v as number);
  if (e.kind === "date") return String(value).slice(0, 10) <= String(v);
  return true;
}

const overlaps = (lo: number | undefined, hi: number | undefined, min?: number, max?: number) => !((min != null && hi != null && hi < min) || (max != null && lo != null && lo > max));

/** Every filter, as the service applies them. */
export function passes(h: Listing, f: ListingFilters): boolean {
  const u = h.units;
  if (!overlaps(u?.minPrice ?? h.price, u?.maxPrice ?? h.price, f.minPrice, f.maxPrice)) return false;
  if (!overlaps(u?.minBeds ?? h.beds, u?.maxBeds ?? h.beds, f.minBeds, f.maxBeds)) return false;
  return Object.entries(f.more ?? {}).every(([k, v]) => v === "either" || check(k, h, v));
}

