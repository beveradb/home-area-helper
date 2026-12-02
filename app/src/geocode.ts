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

/** How well a row's name, or any of its other names, answers the query. */
function bestFit(query: string[], e: NameEntry): number {
  const names = [e[0], ...(e[6] ? e[6].split("; ") : [])];
  return Math.max(...names.map((n) => nameFit(query, n)));
}

const KIND_LABEL: Record<string, string> = {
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
};

/** Words that describe a kind of place rather than name it: used to rank, not to match. */
const KIND_HINTS: Record<string, string> = {
  station: "station", railway: "station", rail: "station", train: "station",
  hospital: "hospital", university: "university", uni: "university",
};

const FULL_PC = /\b([A-Z]{1,2}\d[A-Z\d]?)\s*(\d[A-Z]{2})\b/i;
/** A whole US ZIP code as typed, with or without the +4. */
const ZIP = /^(\d{5})(?:-\d{4})?$/;
/** A ZIP code somewhere in free text ("…, Charleston, SC 29401"). */
const ZIP_IN_TEXT = /\b(\d{5})(?:-\d{4})?\b/;
const OUTWARD_PC = /^([A-Z]{1,2}\d[A-Z\d]?)$/i;

export function normalise(text: string): string {
  return text
    .replace(/['’`]/g, "") // "McDonald's" is "mcdonalds": an apostrophe joins, it doesn't split
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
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
export const STREET_WORDS: Record<string, string> = {
  st: "street", rd: "road", ave: "avenue", av: "avenue", blvd: "boulevard", dr: "drive", ln: "lane", ct: "court",
  pl: "place", hwy: "highway", pkwy: "parkway", cir: "circle", ter: "terrace", sq: "square", cres: "crescent",
  gdns: "gardens", gr: "grove", cl: "close", mt: "mount", trl: "trail", xing: "crossing", expy: "expressway",
  fwy: "freeway", n: "north", s: "south", e: "east", w: "west", ne: "northeast", nw: "northwest", se: "southeast",
  sw: "southwest",
};
/** Kinds of street and directions: never the word to look a street up by when it has another. */
const GENERIC_STREET = new Set(
  ("street road avenue boulevard drive lane court place highway parkway circle terrace square crescent gardens " +
    "grove close way trail crossing expressway freeway walk row hill park view mews rise green loop run path pike " +
    "alley north south east west northeast northwest southeast southwest old new the upper lower great little us sc " +
    "state route county of").split(" "),
);
/** Words that are in names but that nobody needs to type. */
const STOP = new Set(["the", "of", "and", "at", "in", "on", "for", "a", "an", "de", "la", "le", "by"]);
/** Parts after a comma that only say which country or state: dropped before searching. */
const COUNTRY_PART =
  /^(?:usa?|united states(?: of america)?|south carolina|sc|s c|uk|united kingdom|great britain|gb|england|scotland|wales|cymru)(?: \d{5}(?: \d{4})?)?$/;
/** A part that names a flat or unit ("Flat 2", "Apt 3B", "Suite 100", "#4"): not a place to match. */
const UNIT_PART = /^(?:flat|apt|apartment|unit|suite|ste|room|floor|#)\s*\S*$/i;
/** A house number at the start of an address: "1620", "12a", "10-12", "4/2". */
const HOUSE_NUMBER = /^(\d+[a-z]?(?:\s*[-/]\s*\d+[a-z]?)?)\s+(.+)$/i;

export const streetWords = (text: string): string[] =>
  normalise(text)
    .split(" ")
    .filter(Boolean)
    .map((w) => STREET_WORDS[w] ?? w);

/** Every query word must start a word of the row; "of" and "the" may be left out. */
function matchesAll(query: string[], words: string[]): boolean {
  return query.every((t) => STOP.has(t) || words.some((w) => w.startsWith(t)));
}

/** Words in the name beyond those typed: among equal matches, "University of South Carolina" before its campuses. */
const extraWords = (query: string[], name: string) => Math.max(0, streetWords(name).length - query.length);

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
  const rest = parts.filter((p, j) => j !== i && !UNIT_PART.test(p));
  return { number: m[1].replace(/\s+/g, "").toLowerCase(), street, rest: rest.flatMap(streetWords) };
}

/** The text worth searching: country and state parts dropped ("…, Columbia, SC 29208, USA"). */
export function cleanQuery(text: string): string {
  const parts = text.split(",").map((p) => p.trim()).filter(Boolean);
  const kept = parts.filter((p, i) => i === 0 || !COUNTRY_PART.test(normalise(p)));
  return kept.join(", ");
}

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
    this.kindLabel = opts.locale === "en-US" ? { ...KIND_LABEL, neighbourhood: "Neighborhood" } : KIND_LABEL;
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

  private async scoredNames(query: string, around?: LngLat): Promise<{ result: PlaceResult; score: number }[]> {
    const all = normalise(query).split(" ").filter(Boolean);
    const hinted = all.map((t) => KIND_HINTS[t]).find(Boolean);
    // hint words only count when they aren't the whole query ("station" alone still searches)
    const tokens = all.filter((t) => !(KIND_HINTS[t] && all.length > 1));
    const keyTok = tokens.find((t) => t.length >= 2 && !STOP.has(t)) ?? tokens.find((t) => t.length >= 2);
    if (!keyTok) return [];
    const shard = (await this.getJSON<NameEntry[]>(`geocode/names/${keyTok.slice(0, 2)}.json`).catch(() => null)) ?? [];
    const out: { result: PlaceResult; score: number }[] = [];
    for (const e of shard) {
      const words = normalise(`${e[0]} ${e[5] ?? ""} ${e[6] ?? ""}`).split(" ");
      if (!tokens.every((t) => (STOP.has(t) && all.length > 1) || words.some((w) => w.startsWith(t)))) continue;
      // "university of south carolina" is that university before its branch campuses; a hint
      // word ("station") puts that kind first among equally good names
      const fit = bestFit(all.map((t) => STREET_WORDS[t] ?? t), e) || bestFit(tokens.map((t) => STREET_WORDS[t] ?? t), e);
      out.push({ result: this.nameResult(e), score: fit * 1e9 + (hinted && e[1] === hinted ? 5e8 : 0) + e[4] + this.closeness([e[2], e[3]], around) - 50 * extraWords(all, e[0]) });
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
      const id = JSON.stringify(row.slice(0, 4));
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
    const out: { result: PlaceResult; score: number }[] = [];
    for (const e of await this.rows<NameEntry>(meta.findKeys, meta.find, keyWords)) {
      if (!matchesAll(tokens, streetWords(`${e[0]} ${e[5]} ${e[6] ?? ""}`))) continue;
      out.push({
        result: { label: e[0], detail: [e[1], e[5]].filter(Boolean).join(", "), kind: "poi", at: [e[2], e[3]] },
        score: bestFit(tokens, e) * 1e9 + e[4] + this.closeness([e[2], e[3]], around) - 50 * extraWords(tokens, e[0]),
      });
    }
    return out.sort((a, b) => b.score - a.score);
  }

  /** "1620 College St", or a street on its own ("college street"). */
  private async addresses(query: string, around?: LngLat): Promise<PlaceResult[]> {
    const meta = this.opts.find;
    if (!meta) return [];
    const parsed = splitAddress(query);
    const street = parsed?.street ?? streetWords(query);
    const rest = parsed?.rest ?? [];
    // a street on its own is only looked for when the words say it's a street
    if (!parsed && !street.some((w) => GENERIC_STREET.has(w) && !STOP.has(w) && w.length > 2)) return [];
    const usable = street.filter((w) => (w.length >= 3 || /^\d+$/.test(w)) && !STOP.has(w));
    const core = usable.filter((w) => !GENERIC_STREET.has(w));
    const keyWords = core.length ? core : usable;
    if (!keyWords.length) return [];
    // the rarest word may be the town ("main st columbia"): the next shard has the street
    const rows = await this.rows<StreetRow>(meta.addrKeys, meta.addr, keyWords, 2);
    const streets = rows
      .filter((r) => matchesAll(street, streetWords(`${r[0]} ${r[1]}`)) && matchesAll(rest, streetWords(r[1])))
      .map((r) => ({ r, fit: nameFit(street, r[0]) }))
      .sort((a, b) => b.fit - a.fit || this.streetCloseness(b.r, around) - this.streetCloseness(a.r, around) || b.r[2].length - a.r[2].length);
    const out: PlaceResult[] = [];
    for (const { r } of streets) {
      const [name, ctx, nums, ranges] = r;
      if (parsed) {
        const hit = nums.find((n) => n[0] && n[0].toLowerCase().replace(/\s+/g, "") === parsed.number);
        if (hit) {
          out.push({ label: `${hit[0]} ${name}`, detail: ["Address", ctx].filter(Boolean).join(", "), kind: "address", at: [hit[1], hit[2]] });
          continue;
        }
        // not mapped itself: placed along its block from the street's number ranges
        const at = /^\d+$/.test(parsed.number) && ranges ? placeInRanges(parseInt(parsed.number, 10), ranges) : null;
        if (at) {
          out.push({ label: `${parsed.number} ${name}`, detail: ["Address (approximate position)", ctx].filter(Boolean).join(", "), kind: "address", at });
          continue;
        }
      }
      // the street itself, at the address nearest the number asked for (or its middle one)
      const want = parsed ? parseInt(parsed.number, 10) : NaN;
      const numbered = nums.filter((n) => n[0]);
      let where: LngLat | null = null;
      if (numbered.length) {
        const mid = Number.isFinite(want)
          ? numbered.reduce((best, n) => (Math.abs(parseInt(n[0], 10) - want) < Math.abs(parseInt(best[0], 10) - want) ? n : best), numbered[0])
          : numbered[Math.floor(numbered.length / 2)];
        where = [mid[1], mid[2]];
      } else if (nums.length) where = [nums[0][1], nums[0][2]];
      else if (ranges?.length) {
        const b = ranges[Math.floor(ranges.length / 2)];
        where = [(b[2] + b[4]) / 2, (b[3] + b[5]) / 2];
      }
      if (!where) continue;
      const detail = parsed ? `Street (no number ${parsed.number} on our map)` : "Street";
      out.push({ label: name, detail: [detail, ctx].filter(Boolean).join(", "), kind: "street", at: where });
    }
    // exact addresses first; then streets (the sort is stable, so each keeps its order)
    return out.sort((a, b) => Number(b.kind === "address") - Number(a.kind === "address"));
  }

  private streetCloseness(r: StreetRow, around?: LngLat): number {
    const n = r[2][Math.floor(r[2].length / 2)];
    if (n) return this.closeness([n[1], n[2]], around);
    const b = r[3]?.[0];
    return b ? this.closeness([b[2], b[3]], around) : 0;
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
      const ref = p.locality ? (await this.names(p.locality, 1))[0] : undefined;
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
    const [addresses, scored] = await Promise.all([this.addresses(nameQuery, around), this.scoredText(nameQuery, around)]);
    const exact = addresses.filter((a) => a.kind === "address");
    const streets = addresses.filter((a) => a.kind !== "address");
    // a good name match ("Columbia" the city) beats a street named after it
    const strong = scored.filter((s) => s.score >= 2e9).map((s) => s.result);
    const weak = scored.filter((s) => s.score < 2e9).map((s) => s.result);
    for (const r of [...exact, ...strong, ...streets.slice(0, 3), ...weak]) {
      if (results.length >= 8) break;
      if (results.some((x) => normalise(x.label) === normalise(r.label) && near(x.at, r.at))) continue;
      results.push(r);
    }
    return results;
  }

  /** Gazetteer and named things together, best first. Comma parts after the first narrow it down. */
  private async scoredText(text: string, around?: LngLat): Promise<{ result: PlaceResult; score: number }[]> {
    const words = text.replace(/,/g, " ");
    let [names, finds] = await Promise.all([this.scoredNames(words, around), this.scoredFind(words, around)]);
    // "Welsh Humanities Building, 1620 College St, Columbia": the whole may match nothing, the first part will
    if (!names.length && !finds.length && text.includes(",")) {
      const first = text.split(",")[0];
      [names, finds] = await Promise.all([this.scoredNames(first, around), this.scoredFind(first, around)]);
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
