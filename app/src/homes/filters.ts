/**
 * The home filters, from the catalogue the listings service shares (listings/hah_listings/filters.json):
 * which a region offers, their defaults, and the same checks the service makes, so the homes already
 * on the map can be narrowed at once while the service is asked.
 */

import catalogue from "../../../listings/hah_listings/filters.json";
import type { Channel, Listing, ListingFilters } from "./types";

export type FilterValue = boolean | string | number;
export type More = Record<string, FilterValue>;
export type Kind = "flag" | "category" | "types" | "min" | "max" | "date" | "text";
export type Choice = [string | number, string];

export interface Entry {
  id: string;
  label: string;
  kind: Kind;
  section: string;
  channels: Channel[];
  sources: string[];
  tag?: string;
  field?: string;
  complete?: boolean;
  hint?: string;
  choices?: Choice[] | Partial<Record<Channel, Choice[]>>;
  default?: Record<string, string>;
  up?: Record<string, Partial<Record<Channel, Record<string, string>>>>;
}

export const ENTRIES = catalogue.filters as Entry[];
export const SECTIONS = catalogue.sections as [string, string][];
const BY_ID = new Map(ENTRIES.map((e) => [e.id, e]));
export const entry = (id: string): Entry | undefined => BY_ID.get(id);

/** Most filters a share link may carry, and the longest text one. */
export const MAX_KEYS = 40;
export const MAX_TEXT = 100;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

/** Where a region's filters come from: its listings service (Redfin first), or the British portals' links. */
export function sourceFor(m: { listings?: { url: string; channels: Channel[] }; portals?: string[] }): string | null {
  if (m.listings) return "redfin";
  if (m.portals?.includes("rightmove")) return "rightmove";
  return null;
}

export const entriesFor = (source: string | null, channel: Channel): Entry[] => (source ? ENTRIES.filter((e) => e.sources.includes(source) && e.channels.includes(channel)) : []);

export function choicesFor(e: Entry, channel: Channel): Choice[] {
  const c = e.choices;
  if (!c) return [];
  return Array.isArray(c) ? c : (c[channel] ?? []);
}

function valueOk(e: Entry, v: unknown, channel?: Channel): boolean {
  switch (e.kind) {
    case "flag":
      return v === true;
    case "category":
      return v === "only" || v === "hide" || v === "either";
    case "types": {
      if (typeof v !== "string" || !v) return false;
      const all = new Set((channel ? choicesFor(e, channel) : [...Object.values(e.choices ?? {})].flat() as Choice[]).map(([x]) => String(x)));
      return v.split(",").every((p) => all.has(p));
    }
    case "min":
    case "max":
      return typeof v === "number" && Number.isFinite(v) && v >= 0 && v <= 1e9;
    case "date":
      return typeof v === "string" && DATE.test(v);
    case "text":
      return typeof v === "string" && v.trim().length > 0;
  }
}

/** A filter set from anywhere (a share link, storage): unknown ids and bad values are dropped one by one. */
export function sanitiseMore(raw: unknown): More {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return {};
  const keys = Object.keys(raw);
  if (keys.length > 1000) return {};
  const out: More = {};
  for (const k of keys) {
    if (Object.keys(out).length >= MAX_KEYS) break;
    const e = BY_ID.get(k);
    let v = (raw as Record<string, unknown>)[k];
    if (!e) continue;
    if (e.kind === "text" && typeof v === "string") v = v.slice(0, MAX_TEXT);
    if (valueOk(e, v)) out[k] = v as FilterValue;
  }
  return out;
}

/** What a search asks, once defaults are applied: only filters this source offers, and nothing set to "either". */
export function effective(more: More | undefined, source: string | null, channel: Channel): More {
  const out: More = {};
  for (const e of entriesFor(source, channel)) {
    const v = more && Object.hasOwn(more, e.id) ? more[e.id] : source ? e.default?.[source] : undefined;
    if (v === undefined || v === "either" || !valueOk(e, v, channel)) continue;
    out[e.id] = v;
  }
  return out;
}

/** How many filters are set beyond the defaults (for "More filters · 3 on"). */
export function activeCount(more: More | undefined, source: string | null, channel: Channel): number {
  const eff = effective(more, source, channel);
  return Object.keys(eff).filter((k) => !(source && entry(k)?.default?.[source] === eff[k]) && entry(k)?.section !== "basics").length;
}

function tokens(e: Entry, v: FilterValue): string[] {
  if (e.kind === "flag") return ["true"];
  if (e.kind === "category") return [String(v)];
  if (e.kind === "types") return String(v).split(",");
  return ["*"];
}

/** The filters a source applies itself (the service sends them upstream). */
export function upstreamIds(source: string, channel: Channel, more: More): string[] {
  return Object.keys(more)
    .sort()
    .filter((k) => {
      const e = entry(k);
      const t = e?.up?.[source]?.[channel];
      return !!t && tokens(e!, more[k]).some((x) => x in t);
    });
}

const ours = (e: Entry) => !!e.complete && (e.tag !== undefined || e.field !== undefined || e.kind === "types");
const typeTags = (e: Entry) => new Set((Array.isArray(e.choices) ? e.choices : Object.values(e.choices ?? {}).flat()).map(([v]) => String(v)));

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

/** The filters a search's preferences mean, including those set before the catalogue (propertyType, the two include boxes). */
export function withLegacy(p: { channel?: Channel; propertyType?: "any" | "flats" | "houses"; includeShared?: boolean; includeRetirement?: boolean; more?: More }, source: string | null): More {
  const out: More = { ...(p.more ?? {}) };
  const typeId = source === "rightmove" ? "propertyTypes" : "types";
  if (!(typeId in out) && p.propertyType && p.propertyType !== "any") {
    const us = { houses: "house,townhouse", flats: "condo,apartment" };
    const gb = { houses: "detached,semi-detached,terraced,bungalow", flats: "flat" };
    out[typeId] = (source === "rightmove" ? gb : us)[p.propertyType];
  }
  if (source === "rightmove") {
    if (p.includeShared && !("houseShare" in out)) out.houseShare = "either";
    if (p.includeShared && !("sharedOwnership" in out)) out.sharedOwnership = "either";
    if (p.includeRetirement && !("retirement" in out)) out.retirement = "either";
  }
  return out;
}
