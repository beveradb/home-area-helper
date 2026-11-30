/**
 * Geocoding from static files on the data host (built by pipeline/hah/geocode.py):
 * postcodes (UK: full or outward-only; US: five-digit ZIP codes) and a gazetteer of places, stations, universities and
 * hospitals. No third-party service is involved.
 */

import type { LngLat } from "@homearea/engine";

export interface PlaceResult {
  label: string;
  detail: string;
  kind: string;
  at: LngLat;
}

export type NearEntry = [name: string, kind: string, lon: number, lat: number, rank: number];
type NameEntry = [name: string, kind: string, lon: number, lat: number, rank: number, ctx: string];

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
}

export class Geocoder {
  private cache = new Map<string, Promise<unknown>>();
  private readonly zip: boolean;
  private readonly kindLabel: Record<string, string>;
  constructor(
    private readonly base: string,
    private readonly fetchFn: typeof fetch = (...a) => fetch(...a),
    opts: GeocoderOptions = {},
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

  async names(query: string, limit = 8): Promise<PlaceResult[]> {
    const all = normalise(query).split(" ").filter(Boolean);
    const hinted = all.map((t) => KIND_HINTS[t]).find(Boolean);
    // hint words only count when they aren't the whole query ("station" alone still searches)
    const tokens = all.filter((t) => !(KIND_HINTS[t] && all.length > 1));
    const keyTok = tokens.find((t) => t.length >= 2);
    if (!keyTok) return [];
    const shard = (await this.getJSON<NameEntry[]>(`geocode/names/${keyTok.slice(0, 2)}.json`).catch(() => null)) ?? [];
    const ordered = hinted ? [...shard.filter((e) => e[1] === hinted), ...shard.filter((e) => e[1] !== hinted)] : shard;
    const out: PlaceResult[] = [];
    for (const e of ordered) {
      const words = normalise(`${e[0]} ${e[5] ?? ""}`).split(" ");
      if (!tokens.every((t) => words.some((w) => w.startsWith(t)))) continue;
      out.push({
        label: e[0],
        detail: [this.kindLabel[e[1]] ?? e[1], e[5] ? `near ${e[5]}` : ""].filter(Boolean).join(", "),
        kind: e[1],
        at: [e[2], e[3]],
      });
      if (out.length >= limit) break;
    }
    return out;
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

  /** Suggestions for what the user has typed (postcode first when it looks like one). */
  async search(query: string): Promise<PlaceResult[]> {
    const q = query.trim();
    if (q.length < 2) return [];
    if (this.zip) {
      const zip = ZIP.exec(q)?.[1];
      if (!zip) return this.names(q); // part of a ZIP, or a name: place matches only
      const at = await this.zipCode(zip);
      return at ? [{ label: zip, detail: "ZIP code", kind: "postcode", at }] : [];
    }
    const pc = findPostcode(q);
    const results: PlaceResult[] = [];
    if (pc) {
      const at = await this.postcode(pc.full);
      if (at) results.push({ label: `${pc.outward} ${pc.full.slice(-3)}`, detail: "Postcode", kind: "postcode", at });
    } else if (OUTWARD_PC.test(q)) {
      const at = await this.outwardCentre(q);
      if (at) results.push({ label: q.toUpperCase(), detail: "Postcode district", kind: "postcode", at });
    }
    const nameQuery = pc ? q.replace(FULL_PC, "").replace(/[,\s]+$/, "") : q;
    if (nameQuery.trim().length >= 2) results.push(...(await this.names(nameQuery)));
    return results;
  }

  /** Best single match for free text (used for imported 2019 searches). Postcodes win. */
  async resolve(text: string): Promise<PlaceResult | null> {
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
