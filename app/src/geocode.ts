/**
 * Geocoding from static files on the data host, with no third-party service:
 * - coordinates, map links and Plus Codes, read here (coords.ts);
 * - postcodes (UK: full or outward-only; US: five-digit ZIP codes) and a gazetteer of towns,
 *   stations, universities and hospitals (pipeline/hah/geocode.py);
 * - where the region has them, every other named thing in OpenStreetMap and its street
 *   addresses (pipeline/hah/find.py, which documents the files).
 */

import type { LngLat, RegionManifest } from "@homearea/engine";
import { formatPoint, inBBox, parsePlace, recoverPlusCode } from "./coords";

export interface PlaceResult {
  label: string;
  detail: string;
  kind: string;
  at: LngLat;
  /** a point outside this region's map: shown, but it can't be chosen here */
  outside?: boolean;
  /** not a place but a line of advice in the list (a short link we can't open) */
  note?: boolean;
}

export type NearEntry = [name: string, kind: string, lon: number, lat: number, rank: number];
/** `alt`: other names it goes by, "; "-separated ("USC"); newer data only */
type NameEntry = [name: string, kind: string, lon: number, lat: number, rank: number, ctx: string, alt?: string];

/**
 * A lookup table with no prototype: a word from the data ("constructor", "toString") must never
 * find Object's own properties. (Found by comparing against Photon: a street word crashed search.)
 */
const table = <T,>(o: Record<string, T>): Record<string, T> => Object.assign(Object.create(null) as Record<string, T>, o);

/** How well a row's name, or any of its other names, answers the query. */
function bestFit(query: string[], e: NameEntry): number {
  const names = [e[0], ...(e[6] ? e[6].split("; ") : [])];
  return Math.max(...names.map((n) => nameFit(query, n)));
}

/** Like bestFit, judged on the typed words found in the name, when the rest are in its context. */
function contextFit(query: string[], e: NameEntry): number {
  const names = [e[0], ...(e[6] ? e[6].split("; ") : [])];
  return Math.max(
    ...names.map((n) => {
      const words = streetWords(n);
      const own = query.filter((t) => words.some((w) => w.startsWith(t)));
      return own.some((t) => !STOP.has(t)) ? nameFit(own, n) : 0;
    }),
  );
}

const KIND_LABEL: Record<string, string> = table({
  city: "City",
  town: "Town",
  village: "Village",
  suburb: "Area",
  quarter: "Area",
  neighbourhood: "Neighbourhood",
  hamlet: "Hamlet",
  station: "Station",
  university: "University",
  hospital: "Hospital",
});

/** Words that describe a kind of place rather than name it: used to rank, not to match. */
const KIND_HINTS: Record<string, string> = table({
  station: "station", railway: "station", rail: "station", train: "station",
  hospital: "hospital", university: "university", uni: "university",
});

const FULL_PC = /\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})\b/i;
/** A whole US ZIP code as typed, with or without the +4. */
const ZIP = /^(\d{5})(?:-\d{4})?$/;
/** A ZIP code somewhere in free text ("…, Charleston, SC 29401"). */
const ZIP_IN_TEXT = /\b(\d{5})(?:-\d{4})?\b/;
const OUTWARD_PC = /^([A-Z]{1,2}\d[A-Z\d]?)$/i;

export function normalise(text: string): string {
  return text
    .replace(/['’`]/g, "") // "McDonald's" is "mcdonalds": an apostrophe joins, it doesn't split
    .toLowerCase() // before the marks go: "İ" lower-cases to "i" plus a mark
    .replace(/ß/g, "ss")
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

export function findPostcode(text: string): { outward: string; full: string } | null {
  const m = text.toUpperCase().match(FULL_PC);
  return m ? { outward: m[1], full: m[1] + m[2] } : null;
}

export interface GeocoderOptions {
  /** how postcode-like input is read and sharded (the manifest's `geocode.postcode`) */
  postcode?: "uk" | "us-zip";
  /** the region's spelling, for the kind of place shown beside a name */
  locale?: string;
  /** the named-things and address index (the manifest's `geocode.find`), where the region has one */
  find?: FindMeta;
  /** the region's box: points outside it are shown but can't be chosen */
  bbox?: [number, number, number, number];
  /** the region's middle, for completing short Plus Codes */
  centre?: LngLat;
}

export interface FindMeta {
  find: string;
  findKeys: string;
  addr: string;
  addrKeys: string;
}

/**
 * `numbers`: mapped addresses (an empty number marks just where a street is, for streets with
 * none). `ranges`: US Census address ranges, one per side of a block: house numbers `from`..`to`
 * running from the block's first point to its last.
 */
type StreetRow = [
  street: string,
  ctx: string,
  numbers: [number: string, lon: number, lat: number][],
  ranges?: [from: number, to: number, lon1: number, lat1: number, lon2: number, lat2: number][],
];

/** Where a house number falls along the block whose range holds it (same side: same odd/even). */
export function placeInRanges(n: number, ranges: NonNullable<StreetRow[3]>): LngLat | null {
  for (const [from, to, x1, y1, x2, y2] of ranges) {
    const lo = Math.min(from, to);
    const hi = Math.max(from, to);
    if (n < lo || n > hi) continue;
    if (from % 2 === to % 2 && n % 2 !== from % 2) continue; // the other side of the street
    const t = to === from ? 0.5 : (n - from) / (to - from);
    return [Math.round((x1 + (x2 - x1) * t) * 1e5) / 1e5, Math.round((y1 + (y2 - y1) * t) * 1e5) / 1e5];
  }
  return null;
}

/** Abbreviations people type, spelled out. Keep in step with pipeline/hah/find.py. */
export const STREET_WORDS: Record<string, string> = table({
  st: "street", rd: "road", ave: "avenue", av: "avenue", blvd: "boulevard", dr: "drive", ln: "lane", ct: "court",
  pl: "place", hwy: "highway", pkwy: "parkway", cir: "circle", ter: "terrace", sq: "square", cres: "crescent",
  gdns: "gardens", gr: "grove", cl: "close", mt: "mount", trl: "trail", xing: "crossing", expy: "expressway",
  fwy: "freeway", n: "north", s: "south", e: "east", w: "west", ne: "northeast", nw: "northwest", se: "southeast",
  sw: "southwest",
});
/** Kinds of street and directions: never the word to look a street up by when it has another. */
const GENERIC_STREET = new Set(
  ("street road avenue boulevard drive lane court place highway parkway circle terrace square crescent gardens " +
    "grove close way trail crossing expressway freeway walk row hill park view mews rise green loop run path pike " +
    "alley north south east west northeast northwest southeast southwest old new the upper lower great little us sc " +
    "state route county of").split(" "),
);
/** Kinds of street: when one is typed, the street's name must have it ("main st" isn't Main Avenue). */
const STREET_TYPES = new Set(
  ("street road avenue boulevard drive lane court place highway parkway circle terrace square crescent gardens " +
    "grove close way trail crossing expressway freeway walk row mews rise loop path pike alley").split(" "),
);
/** Words that end street names but aren't kinds of street: enough to look for a street. */
const STREETISH = new Set(["hill", "park", "view", "green", "run", "rise", "gate", "bank", "side", "end", "fields", "meadows", "heights"]);
/** Directions: when typed, they count towards which street it is ("N Lakewood Dr"). */
const DIRECTIONS = new Set(["north", "south", "east", "west", "northeast", "northwest", "southeast", "southwest"]);
/** Words that are in names but that nobody needs to type. */
const STOP = new Set(["the", "of", "and", "at", "in", "on", "for", "a", "an", "de", "la", "le", "by"]);
/** Parts after a comma that only say which country or state: dropped before searching. */
const COUNTRY_PART =
  /^(?:usa?|united states(?: of america)?|south carolina|sc|s c|uk|united kingdom|great britain|gb|england|scotland|wales|cymru)(?: \d{5}(?: \d{4})?)?$/;
/** A part that names a flat or unit ("Flat 2", "Apt 3B", "Suite 100", "#4"): not a place to match. */
const UNIT_PART = /^(?:flat|apt|apartment|unit|suite|ste|room|floor|#)\s*\S*$/i;
/** A house number at the start of an address: "1620", "12a", "10-12", "4/2". */
const HOUSE_NUMBER = /^(\d+[a-z]?(?:\s*[-/]\s*\d+[a-z]?)?)\s+(.+)$/i;

/** Ordinals spelled out, as numbers: "Sixteenth Ave" is OSM's "16th Avenue". */
const ORDINALS = table(
  Object.fromEntries(
    ("first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth " +
      "sixteenth seventeenth eighteenth nineteenth twentieth")
      .split(" ")
      .map((w, i) => [w, `${i + 1}${i + 1 === 1 ? "st" : i + 1 === 2 ? "nd" : i + 1 === 3 ? "rd" : "th"}`]),
  ),
);

export const streetWords = (text: string): string[] =>
  normalise(text)
    .split(" ")
    .filter(Boolean)
    .map((w) => STREET_WORDS[w] ?? ORDINALS[w] ?? w);

/** Every query word must start a word of the row; "of" and "the" may be left out. */
function matchesAll(query: string[], words: string[]): boolean {
  // a number typed is a whole number: "12" isn't "121-147"
  return query.every((t) => STOP.has(t) || words.some((w) => (/^\d+$/.test(t) ? w === t : w.startsWith(t))));
}

/** Words in the name beyond those typed: among equal matches, "University of South Carolina" before its campuses. */
const extraWords = (query: string[], name: string) => Math.max(0, streetWords(name).length - query.length);

/** A tie-break for words beyond those typed, small enough never to drop a match to a lower tier (ranks start at 50). */
const extraPenalty = (query: string[], name: string) => Math.min(49, 10 * extraWords(query, name));

/** How well the name itself (not its town) answers the query: 3 exact, 2 starts with it, 1 all words, 0 otherwise. */
function nameFit(query: string[], name: string): number {
  const words = streetWords(name);
  const q = query.filter((t) => !STOP.has(t));
  const n = words.filter((w) => !STOP.has(w));
  if (q.join(" ") === n.join(" ")) return 3;
  if (n.join(" ").startsWith(q.join(" "))) return 2;
  return matchesAll(q, words) ? 1 : 0;
}

/** The address-search half of a query: house number, street words and the rest (town, ZIP). */
export function splitAddress(text: string): { number: string; street: string[]; rest: string[] } | null {
  const parts = text.split(",").map((p) => p.trim()).filter(Boolean);
  const i = parts.findIndex((p) => HOUSE_NUMBER.test(p));
  if (i < 0) return null;
  const m = HOUSE_NUMBER.exec(parts[i])!;
  const street = streetWords(m[2]);
  if (!street.some((w) => /[a-z]/.test(w))) return null;
  // parts before the number are a flat or a building's name ("Flat 1, Regatta House, 21 …")
  const rest = parts.filter((p, j) => j > i && !UNIT_PART.test(p));
  return { number: m[1].replace(/\s+/g, "").toLowerCase(), street, rest: rest.flatMap(streetWords) };
}

/** Endings typed without a comma that only say which state or country: "… columbia sc 29203 usa". */
const TAIL = [
  /[\s,]+\d{5}(?:-\d{4})?$/, // a ZIP code
  /[\s,]+(?:usa?|u\.s\.a?\.?|united states(?: of america)?|uk|u\.k\.|united kingdom)$/i,
  /(?<!\bof)[\s,]+s\.?\s?c\.?$/i, // "SC", but not "University of SC"
];
/** "South Carolina" at the end is part of many names; dropped only after an address. */
const TAIL_STATE = /[\s,]+south carolina$/i;

function stripTail(part: string): string {
  let out = part;
  for (let changed = true; changed; ) {
    changed = false;
    for (const re of [...TAIL, ...(HOUSE_NUMBER.test(out) ? [TAIL_STATE] : [])]) {
      const next = out.replace(re, "");
      if (next !== out && next.trim()) {
        out = next;
        changed = true;
      }
    }
  }
  return out;
}

/** The text worth searching: country and state parts dropped ("…, Columbia, SC 29208, USA"). */
export function cleanQuery(text: string): string {
  // runs of spaces collapsed first: the end-anchored patterns below are slow on long runs
  const parts = text.split(",").map((p) => p.trim().replace(/\s+/g, " ")).filter(Boolean);
  const kept = parts.filter((p, i) => i === 0 || !COUNTRY_PART.test(normalise(p)));
  if (kept.length) kept[kept.length - 1] = stripTail(kept[kept.length - 1]);
  return kept.join(", ");
}

/** A US ZIP code in an address ("…, SC 29108"): the last five digits that aren't its house number. */
export function zipInAddress(text: string): string | null {
  // not a five-digit house number starting any part ("Welsh Building, 29201 Broad River Rd")
  const starts = new Set<number>();
  let at = 0;
  for (const part of text.split(",")) {
    const lead = part.length - part.trimStart().length;
    if (HOUSE_NUMBER.test(part.trim())) starts.add(at + lead);
    at += part.length + 1;
  }
  const all = [...text.matchAll(/\b(\d{5})(?:-\d{4})?\b/g)].filter((m) => !starts.has(m.index!));
  return all.length ? all[all.length - 1][1] : null;
}

/** Kinds of gazetteer entry that a town part of an address can name. */
const PLACE_KINDS = new Set(["city", "town", "village", "suburb", "quarter", "neighbourhood", "hamlet", "locality", "isolated_dwelling"]);
/**
 * Edits (insert, delete, change, swap two neighbours) from `a` to `b`, or `most + 1` as soon as
 * it's clear there are more than `most`.
 */
export function editDistance(a: string, b: string, most: number): number {
  if (Math.abs(a.length - b.length) > most) return most + 1;
  let prev2: number[] = [];
  let prev = Array.from({ length: b.length + 1 }, (_, j) => j);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    let best = i;
    for (let j = 1; j <= b.length; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      let v = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, prev2[j - 2] + 1);
      cur.push(v);
      best = Math.min(best, v);
    }
    if (best > most) return most + 1;
    prev2 = prev;
    prev = cur;
  }
  return prev[b.length];
}

/** Do `words` begin with `typed`, word for word ("of" and "the" aside)? */
function startsWithWords(words: string[], typed: string[]): boolean {
  const w = words.filter((x) => !STOP.has(x));
  const t = typed.filter((x) => !STOP.has(x));
  return t.length > 0 && t.every((x, i) => w[i] === x);
}

/** How far from a named place a street can be and still be "in" it, km. */
const TOWN_KM: Record<string, number> = table({ city: 20, town: 10 });

/** Kilometres between two points, near enough for ranking. */
function km(a: LngLat, b: LngLat): number {
  const dx = (a[0] - b[0]) * 111.32 * Math.cos(((a[1] + b[1]) / 2) * (Math.PI / 180));
  const dy = (a[1] - b[1]) * 110.57;
  return Math.hypot(dx, dy);
}

const near = (a: LngLat, b: LngLat) => Math.abs(a[0] - b[0]) < 0.004 && Math.abs(a[1] - b[1]) < 0.003;

export class Geocoder {
  private cache = new Map<string, Promise<unknown>>();
  private readonly zip: boolean;
  private readonly kindLabel: Record<string, string>;
  constructor(
    private readonly base: string,
    private readonly fetchFn: typeof fetch = (...a) => fetch(...a),
    private readonly opts: GeocoderOptions = {},
  ) {
    this.zip = opts.postcode === "us-zip";
    this.kindLabel = opts.locale === "en-US" ? table({ ...KIND_LABEL, neighbourhood: "Neighborhood" }) : KIND_LABEL;
  }

  private getJSON<T>(path: string): Promise<T | null> {
    let p = this.cache.get(path) as Promise<T | null> | undefined;
    if (!p) {
      p = this.fetchFn(`${this.base}/${path}`).then((r) => {
        if (r.ok) return r.json() as Promise<T>;
        if (r.status === 404) return null; // no such shard: a real "no results"
        throw new Error(`HTTP ${r.status}`);
      });
      p.catch(() => this.cache.delete(path)); // transient failures can be retried
      this.cache.set(path, p);
    }
    return p;
  }

  async postcode(full: string): Promise<LngLat | null> {
    const outward = full.slice(0, -3);
    const shard = await this.getJSON<Record<string, LngLat>>(`geocode/pc/${outward}.json`).catch(() => null);
    return shard?.[full] ?? null;
  }

  /** A US ZIP code's point, from the shard named by its first three digits. */
  async zipCode(zip: string): Promise<LngLat | null> {
    const shard = await this.getJSON<Record<string, LngLat>>(`geocode/pc/${zip.slice(0, 3)}.json`).catch(() => null);
    return shard?.[zip] ?? null;
  }

  async outwardCentre(outward: string): Promise<LngLat | null> {
    const shard = await this.getJSON<Record<string, LngLat>>(`geocode/pc/${outward.toUpperCase()}.json`).catch(() => null);
    if (!shard) return null;
    const pts = Object.values(shard);
    if (!pts.length) return null;
    return [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length];
  }

  /** Up to 2,000 rank points for being close to where the person is searching (none beyond ~100 km). */
  private closeness(at: LngLat, around?: LngLat): number {
    return around ? 2000 * Math.exp(-km(at, around) / 15) : 0;
  }

  private nameResult(e: NameEntry): PlaceResult {
    return {
      label: e[0],
      detail: [this.kindLabel[e[1]] ?? e[1], e[5] ? `near ${e[5]}` : ""].filter(Boolean).join(", "),
      kind: e[1],
      at: [e[2], e[3]],
    };
  }

  /** Towns, stations, universities and hospitals (the gazetteer), best first. */
  async names(query: string, limit = 8): Promise<PlaceResult[]> {
    return (await this.scoredNames(query)).slice(0, limit).map((s) => s.result);
  }

  /** Each names shard's words, and its names without spaces for the typo check: worked out once. */
  private shardWords = new WeakMap<NameEntry[], { words: string[]; compact: string[] }[]>();
  private wordsOf(shard: NameEntry[]) {
    let w = this.shardWords.get(shard);
    if (!w) {
      w = shard.map((e) => ({
        words: normalise(`${e[0]} ${e[5] ?? ""} ${e[6] ?? ""}`).split(" "),
        compact: [e[0], ...(e[6] ? e[6].split("; ") : [])].map((n) => normalise(n).replace(/ /g, "")),
      }));
      this.shardWords.set(shard, w);
    }
    return w;
  }

  /** `fuzzy`: when nothing matches, look for a typo (not when only checking a town's name). */
  private async scoredNames(query: string, around?: LngLat, fuzzy = true): Promise<{ result: PlaceResult; score: number }[]> {
    const all = normalise(query).split(" ").filter(Boolean);
    const hinted = all.map((t) => KIND_HINTS[t]).find(Boolean);
    // hint words only count when they aren't the whole query ("station" alone still searches)
    const tokens = all.filter((t) => !(KIND_HINTS[t] && all.length > 1));
    const keyTok = tokens.find((t) => t.length >= 2 && !STOP.has(t)) ?? tokens.find((t) => t.length >= 2);
    // "the of": nothing to look for
    if (!keyTok || tokens.every((t) => STOP.has(t))) return [];
    const shard = (await this.getJSON<NameEntry[]>(`geocode/names/${keyTok.slice(0, 2)}.json`).catch(() => null)) ?? [];
    const out: { result: PlaceResult; score: number }[] = [];
    const prepared = this.wordsOf(shard);
    for (const [i, e] of shard.entries()) {
      const words = prepared[i].words;
      if (!tokens.every((t) => (STOP.has(t) && all.length > 1) || words.some((w) => w.startsWith(t)))) continue;
      // "university of south carolina" is that university before its branch campuses; a hint
      // word ("station") puts that kind first among equally good names
      const fit = bestFit(all.map((t) => STREET_WORDS[t] ?? t), e) || bestFit(tokens.map((t) => STREET_WORDS[t] ?? t), e);
      out.push({ result: this.nameResult(e), score: fit * 1e9 + (hinted && e[1] === hinted ? 5e8 : 0) + e[4] + this.closeness([e[2], e[3]], around) - extraPenalty(all, e[0]) });
    }
    // nothing at all: a typo? ("Charelston", "Middlesborough", "StokeonTrent"). Names with the
    // same first two letters (this shard) within an edit or two, spaces ignored; never strong.
    // Only for a name typed on its own: not addresses ("main st columbia") or long phrases.
    if (!out.length && fuzzy && tokens.length <= 3 && !tokens.some((t) => /\d/.test(t))) {
      const want = tokens.join("");
      const most = want.length >= 9 ? 2 : want.length >= 5 ? 1 : 0;
      if (most)
        for (const [i, e] of shard.entries()) {
          let d = most + 1;
          for (const n of prepared[i].compact) if (Math.abs(n.length - want.length) <= most) d = Math.min(d, editDistance(want, n, most));
          if (d <= most) out.push({ result: this.nameResult(e), score: 1e9 - d * 1e8 + e[4] + this.closeness([e[2], e[3]], around) });
        }
    }
    return out.sort((a, b) => b.score - a.score);
  }

  /**
   * Which shards hold the rows for a word (see pipeline/hah/find.py), and how many rows that is.
   * A word that stops at a split key ("sta") means every longer key under it as well as the
   * exact-word shard; when there are too many of those, only the exact word is searched.
   */
  private async leaves(keysPath: string, word: string): Promise<{ keys: string[]; count: number } | null> {
    const keys = await this.getJSON<Record<string, number>>(keysPath.replace("{c}", word[0])).catch(() => null);
    if (!keys) return null;
    let key = word.slice(0, 3);
    while (keys[key] === -1 && word.length > key.length) key = word.slice(0, key.length + 1);
    if (keys[key] !== -1) return keys[key] ? { keys: [key], count: keys[key] } : null;
    const under = Object.keys(keys).filter((k) => k.startsWith(key) && keys[k] > 0);
    const exact = keys[`${key}_`] ? [`${key}_`] : [];
    const chosen = under.length <= 6 ? under : exact;
    return chosen.length ? { keys: chosen, count: chosen.reduce((n, k) => n + keys[k], 0) } : null;
  }

  /**
   * The rows filed under the rarest of `words`, and the next rarest (a row isn't filed under its
   * town, so when the rarest word is a town the next one holds the match). Rows from both are
   * returned together, once each.
   */
  private async rows<T extends unknown[]>(keysPath: string, rowsPath: string, words: string[], tries = 2): Promise<T[]> {
    const found = (await Promise.all([...new Set(words)].map((w) => this.leaves(keysPath, w))))
      .filter((l): l is { keys: string[]; count: number } => !!l)
      .sort((a, b) => a.count - b.count)
      .slice(0, tries);
    const shards = await Promise.all(found.flatMap((l) => l.keys).map((k) => this.getJSON<T[]>(rowsPath.replace("{key}", k)).catch(() => null)));
    const seen = new Set<string>();
    const out: T[] = [];
    for (const row of shards.flatMap((r) => r ?? [])) {
      // name, context and where (street rows' number lists are long: only their first entry)
      const id = row.slice(0, 4).map((v) => (Array.isArray(v) ? `${v.length}:${JSON.stringify(v[0])}` : String(v))).join("|");
      if (seen.has(id)) continue;
      seen.add(id);
      out.push(row);
    }
    return out;
  }

  /** Every other named thing: shops, offices, schools, parks, campus buildings... */
  private async scoredFind(query: string, around?: LngLat): Promise<{ result: PlaceResult; score: number }[]> {
    const meta = this.opts.find;
    if (!meta) return [];
    const tokens = streetWords(query);
    const keyWords = tokens.filter((t) => t.length >= 3 && !STOP.has(t));
    if (!keyWords.length) return [];
    const [first, ...after] = query.split(",");
    const head = streetWords(first);
    const town = streetWords(after.join(" "));
    const out: { result: PlaceResult; score: number }[] = [];
    for (const e of await this.rows<NameEntry>(meta.findKeys, meta.find, keyWords)) {
      if (!matchesAll(tokens, streetWords(`${e[0]} ${e[5]} ${e[6] ?? ""}`))) {
        // "Riverbanks Zoo, Columbia": the parts after the first comma may name a place near it
        // that its own context (a street, another town) doesn't mention. The name must answer
        // the first part ("Fleet, Hampshire" is not Hampshire Health Consulting near Fleet).
        if (!town.length || !matchesAll(head, streetWords(`${e[0]} ${e[6] ?? ""}`))) continue;
        const left = town.filter((t) => !STOP.has(t) && !matchesAll([t], streetWords(`${e[0]} ${e[5]} ${e[6] ?? ""}`)));
        if (!left.length || left.some((t) => /\d/.test(t))) continue;
        const near = await this.placesNamed(left);
        if (!near.some((p) => km(p.at, [e[2], e[3]]) <= p.km)) continue;
      }
      out.push({
        result: { label: e[0], detail: [e[1], e[5]].filter(Boolean).join(", "), kind: "poi", at: [e[2], e[3]] },
        // words its context accounts for ("…, 1620 College St, Columbia") don't count against the name
        score: contextFit(tokens, e) * 1e9 + e[4] + this.closeness([e[2], e[3]], around) - extraPenalty(tokens, e[0]),
      });
    }
    return out.sort((a, b) => b.score - a.score);
  }

  /**
   * "1620 College St", "40 Iden Crescent, Staplehurst", or a street on its own ("college
   * street"). Each street's name must account for the street words typed; any other words
   * should name its town. A street is `inTown` when they do: its own town matches, or they name
   * a place close to it (people write the post town or village, which often isn't the town the
   * map files the street under). Streets elsewhere still come back, after those.
   */
  private async addresses(query: string, around?: LngLat): Promise<{ result: PlaceResult; inTown: boolean; townNamed: boolean; town: number }[]> {
    const meta = this.opts.find;
    if (!meta) return [];
    const parsed = splitAddress(query);
    const typed = parsed?.street ?? streetWords(query);
    // ZIP codes are a hint about where (handled by the caller), not words to match
    const street = typed.filter((w) => !/^\d{5}$/.test(w) || (!parsed && typed.indexOf(w) === 0));
    const rest = (parsed?.rest ?? []).filter((w) => !/^\d{5}$/.test(w));
    // kinds of street typed after a name: a first "St" is Saint ("St Mary's Menston")
    const types = street.filter((w, i) => i > 0 && STREET_TYPES.has(w));
    const firstType = street.findIndex((w, i) => i > 0 && STREET_TYPES.has(w));
    // a street on its own is only looked for when the words say it's a street ("south" doesn't)
    if (!parsed && !types.length && !street.some((w, i) => i > 0 && STREETISH.has(w))) return [];
    // "Bank Foot station", "Gipsy Hill station": a kind of place, not a street, unless one is named
    if (!parsed && street.some((w) => KIND_HINTS[w]) && !types.length) return [];
    const usable = street.filter((w) => (w.length >= 3 || /^\d+$/.test(w)) && !STOP.has(w));
    const core = usable.filter((w) => !GENERIC_STREET.has(w));
    // "185 park cir branchville": with commas missing, the only core word may be the town, so
    // words like "park" and "hill" are looked up too (never kinds of street or directions)
    const keyWords = core.length ? [...core, ...usable.filter((w) => STREETISH.has(w) && core.length < 3)] : usable;
    if (!keyWords.length) return [];
    // the rarest words may be the town ("main st columbia", "3 sweet hill drive bury st edmunds"):
    // the street is in one of the next shards
    const rows = await this.rows<StreetRow>(meta.addrKeys, meta.addr, keyWords, 3);
    const towns = (words: string[]) => this.placesNamed(words);
    const scored = await Promise.all(
      rows.map(async (r) => {
        const nameWords = streetWords(r[0]);
        // whole words, except the last word typed, which may be unfinished ("sweet" isn't Sweetbank)
        const last = street.length - 1;
        const inName = street.filter((t, i) => nameWords.some((w) => (i === last && !parsed?.rest.length ? w.startsWith(t) : w === t)));
        // matched on a real word of its name, not only "station" or "university"
        if (!inName.some((t) => keyWords.includes(t) && !KIND_HINTS[t])) return null;
        // a kind of street typed must be the street's kind ("main st" isn't Main Avenue). With
        // commas, every one typed; without, the first, which ends the street's part ("3 sweet
        // hill drive bury st edmunds": "St" there is the town's)
        if (parsed?.rest.length ? types.some((t) => !nameWords.includes(t)) : firstType > 0 && !nameWords.includes(street[firstType])) return null;
        // without commas, a town comes after the street ("main st columbia"), never before it
        // ("Holland Park School" is not School Field in a hamlet called Holland)
        const lastInName = Math.max(...inName.map((t) => street.lastIndexOf(t)));
        const before = parsed?.rest.length ? [] : street.filter((t, i) => i < lastInName && !inName.includes(t) && !STOP.has(t) && !GENERIC_STREET.has(t) && !KIND_HINTS[t]);
        if (before.length) return null;
        const left = [...street.filter((t) => !inName.includes(t)), ...rest].filter((t) => !STOP.has(t) && !GENERIC_STREET.has(t) && !KIND_HINTS[t]);
        const at = this.streetPoint(r);
        if (!at) return null;
        // 2: no town given, or its own town; 1: a place of that name nearby; 0: neither
        let town = 2;
        let fromTown = 0;
        if (left.length && !matchesAll(left, streetWords(r[1]))) {
          const near = (await towns(left)).map((p) => ({ d: km(p.at, at), max: p.km })).filter((p) => p.d <= p.max);
          town = near.length ? 1 : 0;
          fromTown = near.length ? Math.min(...near.map((p) => p.d)) : Infinity;
        }
        const number = parsed ? this.numberOn(r, parsed.number) : null;
        // a direction typed but missing from the name counts against it
        const named = street.filter((t) => inName.includes(t) || DIRECTIONS.has(t));
        // with commas, words in the street's part that its name lacks count against it
        const missing = parsed?.rest.length ? street.filter((t) => !inName.includes(t) && !STOP.has(t) && !DIRECTIONS.has(t)).length : 0;
        return { r, at, fit: nameFit(named, r[0]) * 100 - extraWords(named, r[0]) - 150 * missing, town, fromTown, number, named: left.length > 0 };
      }),
    );
    const streets = scored
      .filter((s): s is NonNullable<typeof s> => !!s)
      .sort(
        (a, b) =>
          Number(b.town > 0) - Number(a.town > 0) ||
          b.fit - a.fit ||
          b.town - a.town ||
          Number(!!b.number) - Number(!!a.number) ||
          a.fromTown - b.fromTown ||
          this.closeness(b.at, around) - this.closeness(a.at, around) ||
          b.r[2].length - a.r[2].length,
      );
    return streets.map(({ r, at, town, number, named }) => {
      const [name, ctx, nums] = r;
      // in the town that was asked for (when one was)
      const inTown = town > 0;
      const townNamed = inTown && named;
      if (parsed && number) {
        const approx = number.approx ? "Address (approximate position)" : "Address";
        return { result: { label: `${number.label} ${name}`, detail: [approx, ctx].filter(Boolean).join(", "), kind: "address", at: number.at }, inTown, townNamed, town };
      }
      // the street itself, at the address nearest the number asked for (or its middle one)
      let where = at;
      const want = parsed ? parseInt(parsed.number, 10) : NaN;
      const numbered = nums.filter((n) => n[0]);
      if (numbered.length && Number.isFinite(want)) {
        const mid = numbered.reduce((best, n) => (Math.abs(parseInt(n[0], 10) - want) < Math.abs(parseInt(best[0], 10) - want) ? n : best), numbered[0]);
        where = [mid[1], mid[2]];
      }
      const detail = parsed ? `Street (no number ${parsed.number} on our map)` : "Street";
      return { result: { label: name, detail: [detail, ctx].filter(Boolean).join(", "), kind: "street", at: where }, inTown, townNamed, town };
    });
  }

  private placeCache = new Map<string, Promise<{ at: LngLat; km: number }[]>>();
  /**
   * Places a town part of what was typed may name, each with how far from it still counts as in
   * it. Whole words only, and the best-fitting only: "manchester" is Manchester, not Manchester
   * Square; "gipsy" is not Gipsyville.
   */
  private placesNamed(words: string[]): Promise<{ at: LngLat; km: number }[]> {
    const key = words.join(" ");
    let p = this.placeCache.get(key);
    if (!p) {
      p = this.scoredNames(key, undefined, false).then((s) => {
        const places = s.filter((x) => PLACE_KINDS.has(x.result.kind) && startsWithWords(streetWords(x.result.label), words));
        const best = Math.floor((places[0]?.score ?? 0) / 1e9);
        return places.filter((x) => Math.floor(x.score / 1e9) === best).slice(0, 12).map((x) => ({ at: x.result.at, km: TOWN_KM[x.result.kind] ?? 6 }));
      });
      // an empty answer may be a shard that failed to load: asked again next time
      p.then((r) => r.length || this.placeCache.delete(key)).catch(() => this.placeCache.delete(key));
      this.placeCache.set(key, p);
    }
    return p;
  }

  /** A house number on a street: mapped, or placed along its block from the Census ranges. */
  private numberOn(r: StreetRow, number: string): { label: string; at: LngLat; approx: boolean } | null {
    const hit = r[2].find((n) => n[0] && n[0].toLowerCase().replace(/\s+/g, "") === number);
    if (hit) return { label: hit[0], at: [hit[1], hit[2]], approx: false };
    const at = /^\d+$/.test(number) && r[3] ? placeInRanges(parseInt(number, 10), r[3]) : null;
    return at ? { label: number, at, approx: true } : null;
  }

  /** Where a street is: its middle mapped address, else its marker, else its middle block. */
  private streetPoint(r: StreetRow): LngLat | null {
    const numbered = r[2].filter((n) => n[0]);
    const n = numbered[Math.floor(numbered.length / 2)] ?? r[2][0];
    if (n) return [n[1], n[2]];
    const b = r[3]?.[Math.floor(r[3].length / 2)];
    return b ? [(b[2] + b[4]) / 2, (b[3] + b[5]) / 2] : null;
  }

  /**
   * Places whose point falls in the map cells overlapping `bbox` [w, s, e, n], for naming
   * areas. Null when the region has no such data or the box spans too many cells to be worth it.
   */
  async near(meta: { path: string; cellLon: number; cellLat: number } | undefined, bbox: [number, number, number, number], maxCells = 48): Promise<NearEntry[] | null> {
    if (!meta) return null;
    const [w, s, e, n] = bbox;
    const keys: string[] = [];
    for (let ix = Math.floor(w / meta.cellLon); ix <= Math.floor(e / meta.cellLon); ix++)
      for (let iy = Math.floor(s / meta.cellLat); iy <= Math.floor(n / meta.cellLat); iy++) keys.push(`${ix}_${iy}`);
    if (!keys.length || keys.length > maxCells) return null;
    const cells = await Promise.all(keys.map((k) => this.getJSON<NearEntry[]>(meta.path.replace("{cell}", k)).catch(() => null)));
    return cells.flatMap((c) => c ?? []);
  }

  /** A point read from coordinates, a map link or a Plus Code; flagged when it's off this region's map. */
  private async point(text: string, around?: LngLat): Promise<PlaceResult[] | null> {
    const p = parsePlace(text);
    if (!p) return null;
    if (p.kind === "short-link")
      return [
        {
          label: "Short links can’t be opened here",
          detail: "Open it in your maps app, then copy the coordinates or the full link from the address bar.",
          kind: "note",
          at: [0, 0],
          note: true,
        },
      ];
    if (p.kind === "text") return this.search(p.text, around);
    let at: LngLat | null;
    let label: string | undefined;
    let detail: string | undefined;
    if (p.kind === "short-plus-code") {
      // "XX6C+W8 Columbia, South Carolina": the town, without its state (the longest run of
      // words from the start that names a place)
      let ref: PlaceResult | undefined;
      const words = cleanQuery(p.locality).split(/[\s,]+/).filter(Boolean);
      for (let n = words.length; n > 0 && !ref; n--) {
        const typed = words.slice(0, n).join(" ");
        ref = (await this.names(typed, 8)).find((r) => PLACE_KINDS.has(r.kind) && startsWithWords(streetWords(r.label), streetWords(typed)));
      }
      at = recoverPlusCode(p.code, ref?.at ?? this.opts.centre ?? [0, 0]);
      label = p.code;
      // the town it was completed from, so a wrong guess is visible
      detail = ref ? `Plus Code, near ${ref.label}` : "Plus Code";
    } else {
      const box = this.opts.bbox;
      at = box && p.alt && !inBBox(p.at, box) && inBBox(p.alt, box) ? p.alt : p.at;
      label = p.label;
    }
    if (!at) return null;
    const outside = !!this.opts.bbox && !inBBox(at, this.opts.bbox);
    detail ??= label ? `Pinned place, ${formatPoint(at)}` : "Coordinates";
    return [{ label: label ?? formatPoint(at), detail, kind: "point", at, ...(outside ? { outside } : {}) }];
  }

  /**
   * Suggestions for what the user has typed: a point, a postcode, an address, then names.
   * `around`: where the person is searching (another place in their search, the map they're
   * looking at), so the Starbucks nearby comes before one across the state.
   */
  async search(query: string, around?: LngLat): Promise<PlaceResult[]> {
    const raw = query.trim();
    if (raw.length < 2) return [];
    // `around` is passed down, not kept: two searches at once each rank around their own spot
    const pt = await this.point(raw, around);
    if (pt) return pt;
    const q = cleanQuery(raw);
    const results: PlaceResult[] = [];
    let nameQuery = q;
    if (this.zip) {
      const zip = ZIP.exec(q)?.[1];
      if (zip) {
        const at = await this.zipCode(zip);
        return at ? [{ label: zip, detail: "ZIP code", kind: "postcode", at }] : [];
      }
    } else {
      const pc = findPostcode(q);
      if (pc) {
        const at = await this.postcode(pc.full);
        if (at) results.push({ label: `${pc.outward} ${pc.full.slice(-3)}`, detail: "Postcode", kind: "postcode", at });
        nameQuery = q.replace(FULL_PC, "").replace(/[,\s]+$/, "");
      } else if (OUTWARD_PC.test(q)) {
        const at = await this.outwardCentre(q);
        if (at) results.push({ label: q.toUpperCase(), detail: "Postcode district", kind: "postcode", at });
      }
    }
    if (nameQuery.trim().length < 2) return results;
    // a ZIP code in an address says roughly where, when nothing else does
    if (this.zip && !around) {
      const zip = zipInAddress(raw);
      if (zip) around = (await this.zipCode(zip)) ?? undefined;
    }
    const [addresses, scored] = await Promise.all([this.addresses(nameQuery, around), this.scoredText(nameQuery, around)]);
    // exact addresses in the town asked for first; then streets, those in that town first
    // ("Thompson Close, Maltby" is that street before an access point in Ilford named after one)
    // (a street there without the number comes first only when no address there has it; and a
    // street filed under that town beats one in a town nearby: Leeds, not Huddersfield)
    const tier = Math.max(0, ...addresses.filter((a) => a.inTown).map((a) => a.town));
    const top = addresses.filter((a) => a.inTown && a.town === tier);
    const hasAddress = top.some((a) => a.result.kind === "address");
    const first = (a: (typeof addresses)[number]) => a.inTown && a.town === tier && (hasAddress ? a.result.kind === "address" : a.townNamed);
    const exact = addresses.filter(first).map((a) => a.result);
    const streets = addresses.filter((a) => !first(a)).sort((a, b) => Number(b.inTown) - Number(a.inTown)).map((a) => a.result);
    // a good name match ("Columbia" the city) beats a street named after it
    const strong = scored.filter((s) => s.score >= 2e9 && !s.partial).map((s) => s.result);
    // a name matched whole ("Hunting Island State Park"): before streets that only share a word
    const whole = scored.filter((s) => s.score >= 3e9 && !s.partial).map((s) => s.result);
    // matched by the first part only ("Thompson Close" of "Thompson Close, Maltby"): after the
    // street in that town, unless it's at the address given (a building, then its address)
    const partial = scored.filter((s) => s.score >= 2e9 && s.partial).map((s) => s.result);
    const weak = scored.filter((s) => s.score < 2e9).map((s) => s.result);
    // a named thing at the address or on the street given ("Prisma Health Richland Hospital, 5
    // Medical Park Rd, Columbia") leads: it's what was copied
    const reach = exact[0]?.kind === "address" ? 0.05 : 0.6;
    // (only a name typed in full, or Google's "Name, address": not a hotel that is merely on King Street)
    const building = exact[0] ? [...whole, ...partial].find((p) => p.kind !== "street" && km(p.at, exact[0].at) < reach) : undefined;
    const numbered = exact.filter((r) => r.kind === "address");
    const order = [...(building ? [building] : []), ...numbered, ...whole, ...exact, ...strong, ...partial];
    for (const r of [...order, ...streets.slice(0, 3), ...weak]) {
      if (results.length >= 8) break;
      if (results.some((x) => normalise(x.label) === normalise(r.label) && near(x.at, r.at))) continue;
      results.push(r);
    }
    return results;
  }

  /** Gazetteer and named things together, best first. Comma parts after the first narrow it down. */
  private async scoredText(text: string, around?: LngLat): Promise<{ result: PlaceResult; score: number; partial?: boolean }[]> {
    const words = text.replace(/,/g, " ");
    let [names, finds]: { result: PlaceResult; score: number; partial?: boolean }[][] = await Promise.all([this.scoredNames(words, around), this.scoredFind(text, around)]);
    // "Welsh Humanities Building, 1620 College St, Columbia": the whole may match nothing, the first part will
    if (!names.length && !finds.length && text.includes(",")) {
      const first = text.split(",")[0];
      [names, finds] = await Promise.all([this.scoredNames(first, around), this.scoredFind(first, around)]);
      // matched on part of what was typed: after a street in the town that was asked for
      const part = (s: { result: PlaceResult; score: number; partial?: boolean }) => ({ ...s, partial: true });
      names = names.map(part);
      finds = finds.map(part);
    }
    return [...names, ...finds].sort((a, b) => b.score - a.score);
  }

  /** Best single match for free text (used for imported 2019 searches). Postcodes win. */
  async resolve(text: string): Promise<PlaceResult | null> {
    const pt = parsePlace(text);
    if (pt?.kind === "point") return { label: text, detail: "Coordinates", kind: "point", at: pt.at };
    const zip = this.zip ? ZIP_IN_TEXT.exec(text)?.[1] : undefined;
    if (zip) {
      const at = await this.zipCode(zip);
      if (at) return { label: text, detail: "ZIP code", kind: "postcode", at };
    }
    const pc = this.zip ? null : findPostcode(text);
    if (pc) {
      const at = await this.postcode(pc.full);
      if (at) return { label: text, detail: "Postcode", kind: "postcode", at };
    }
    const parts = text.split(",").map((s) => s.trim()).filter(Boolean);
    for (const attempt of [text, ...parts]) {
      const r = await this.names(attempt, 1);
      if (r.length) return { ...r[0], label: text };
    }
    return null;
  }
}

/** The geocoder for a loaded region. */
export function geocoderFor(manifest: RegionManifest, base: string, fetchFn?: typeof fetch): Geocoder {
  return new Geocoder(base, fetchFn, {
    postcode: manifest.geocode.postcode,
    locale: manifest.locale,
    find: manifest.geocode.find,
    bbox: manifest.bbox,
    centre: manifest.defaultView?.center,
  });
}
