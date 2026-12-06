/**
 * The home filters, from the catalogue the listings service shares (listings/hah_listings/filters.json):
 * which a region offers, their defaults, and the parameters a source (or a portal link) is sent.
 */

import catalogue from "../../listings/hah_listings/filters.json";

export type Channel = "buy" | "rent";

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
  /** our own check sees every home the source sends: true, or per channel */
  complete?: boolean | Partial<Record<Channel, boolean>>;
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
export function sourceFor(m: { listings?: { url: string; channels: Channel[]; source?: string }; portals?: string[] }): string | null {
  // the listings' first source, as the manifest names it (the Netherlands: "funda"); before 2026-12-06 only US regions had listings, from Redfin
  if (m.listings) return m.listings.source ?? "redfin";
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
      return !!t && tokens(e!, more[k]).every((x) => x in t);
    });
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

/** The URL parameters a source or portal is sent for these filters, the same names merged with commas (as the service's `upstream`). */
export function sourceParams(source: string, channel: Channel, more: More): [string, string][] {
  const merged = new Map<string, string[]>();
  for (const k of Object.keys(more).sort()) {
    const e = entry(k);
    const t = e?.up?.[source]?.[channel];
    if (!e || !t) continue;
    const v = more[k];
    const toks = tokens(e, v);
    // a value the source can take only in part isn't sent
    if (!toks.every((x) => x in t)) continue;
    for (const tok of toks) {
      // split the template before the value goes in, so a value can't add a parameter
      for (const pair of t[tok].split("&")) {
        const [name, tpl = ""] = pair.split("=");
        const m = typeof v === "string" ? /^(\d{4})-(\d{2})-(\d{2})$/.exec(v) : null;
        const val = tpl.replaceAll("{v}", String(v)).replaceAll("{mdy}", m ? `${m[2]}/${m[3]}/${m[1]}` : String(v));
        const got = merged.get(name) ?? [];
        if (!got.includes(val)) got.push(val);
        merged.set(name, got);
      }
    }
  }
  return [...merged].map(([n, vs]) => [n, vs.join(",")]);
}

/** What Zoopla's and OnTheMarket's links carry besides price and beds: houses or flats, and the shared and retirement flags. */
const CARRIED_EVERYWHERE = new Set(["houseShare", "sharedOwnership", "retirement"]);
const GB_HOUSES = ["detached", "semi-detached", "terraced", "bungalow"];

/** The filters set (beyond the defaults) that only Rightmove's link can take, by label. */
export function rightmoveOnly(p: { channel: Channel; propertyType?: "any" | "flats" | "houses"; includeShared?: boolean; includeRetirement?: boolean; more?: More }): string[] {
  const eff = effective(withLegacy(p, "rightmove"), "rightmove", p.channel);
  const out: string[] = [];
  for (const k of Object.keys(eff)) {
    const e = entry(k)!;
    if (CARRIED_EVERYWHERE.has(k) || e.default?.rightmove === eff[k]) continue;
    if (k === "propertyTypes") {
      const t = String(eff[k]).split(",").sort().join(",");
      if (t === "flat" || t === [...GB_HOUSES].sort().join(",")) continue;
    }
    out.push(e.label);
  }
  return out;
}
