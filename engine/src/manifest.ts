/** The region manifest the pipeline publishes (pipeline/hah/manifest.py) and the app reads. */

import type { RoadMode } from "./roads";
import type { RoadsMeta } from "./surface";
import type { TransitMeta } from "./transit";

export type TransitMode = "bus" | "coach" | "train" | "transit";
export type Mode = RoadMode | TransitMode;
export const ROAD_MODES: RoadMode[] = ["walk", "cycle", "drive"];
export const ALL_MODES: Mode[] = ["walk", "cycle", "bus", "coach", "train", "transit", "drive"];

/** The words a region uses for one indicator, so the app holds no region's wording. */
export interface IndicatorWords {
  /** name used in chips: "Deprivation", "Hardship" */
  chip: string;
  help?: string;
  /** the offered thresholds, including value 0 ("Any") */
  levels: { value: number; label: string; short: string }[];
  /** captions for the two ends of the scale */
  ends: [string, string];
  /** what scores 1 and 10 mean, for the map key: ["Most hardship", "Least hardship"]. Default: ["Worst", "Best"]. */
  scale?: [string, string];
  /**
   * A short reminder shown beside the criterion while it is in use, where the publisher's single
   * score counts a protected characteristic (disability, family status, age, ethnicity, language...).
   */
  caution?: string;
}

export interface IndicatorMeta {
  id: string;
  label: string;
  /** nation code -> that nation's name for the domain; nations missing here lack it */
  nations: Record<string, string>;
  /** Shown up front. Older manifests lack it: then overall, crime and education are. */
  featured?: boolean;
  /** Older manifests lack it: the app falls back to the GB deprivation wording. */
  words?: IndicatorWords;
}

export interface WalkabilityMeta {
  file: string;
  layer: string;
  minzoom: number;
  maxzoom: number;
  /** band width; filters and shading use multiples of it */
  step: number;
  note: string;
}

export interface ModeMeta {
  label: string;
  enabled: boolean;
  note?: string;
}

export interface RegionManifest {
  id: string;
  name: string;
  version: string;
  builtAt: string;
  bbox: [number, number, number, number];
  /**
   * Where the region has data, when that is less than its `bbox`: one closed ring of [lon, lat]
   * (the pipeline's clip ring, pipeline/hah/area.py). Without it the data fills the box.
   */
  area?: [number, number][];
  defaultView: { center: [number, number]; zoom: number };
  units: "imperial" | "metric";
  /** Spelling and terms. Older manifests lack it: "en-GB". */
  locale?: "en-GB" | "en-US";
  arriveBy: string;
  modes: Record<Mode, ModeMeta>;
  roads: RoadsMeta;
  /** Public transport timetables (pipeline/hah/transit.py). Without it, no transit mode is offered. */
  transit?: TransitMeta;
  /** Per-mode tuning overrides (class factors etc.); engine defaults otherwise. */
  tuning?: Partial<Record<RoadMode, { classFactor?: number[]; urbanFactor?: number; offNetworkCapS?: number; closeRadiusM?: number; fillHolesM2?: number; overheadS?: number }>>;
  zones: {
    file: string;
    layer: string;
    minzoom: number;
    maxzoom: number;
    indicators: IndicatorMeta[];
    nations: Record<string, { name: string; zones: number }>;
    decileNote: string;
    /** Where the zone data stops at a border: said beside a criterion that is in use. */
    coverageNote?: string;
  };
  /** Optional: regions without it can't filter or shade by walkability. */
  walkability?: WalkabilityMeta;
  /** Optional: City Finder's towns. Versions made before it had a key may still have the file, "towns.json". */
  cities?: { file: string; count: number };
  /** `near`: places by map cell, for naming result areas (optional; older data lacks it) */
  geocode: {
    postcodes: string;
    names: string;
    /** Two-letter name keys too big for one shard: a word starting with one is looked up by its
     * first three letters ("cas"), a two-letter word by the key and "_" ("ca_"). */
    namesSplit?: string[];
    /** How postcode-like input is read and sharded. Older manifests lack it: "uk". */
    postcode?: "uk" | "us-zip" | "nl" | "pattern" | "none";
    /**
     * With `postcode: "pattern"`: how the country writes its codes. `pattern` is a regular
     * expression for a whole code or a searchable area of one; a code is looked up, letters and
     * digits only, in the shard named by its first `shard` characters. `position`: where it goes
     * in an address ("Sydney NSW 2000", or "75001 Paris").
     */
    postcodeFormat?: { pattern: string; shard: number; areas?: number[]; position: "end" | "before-town"; label: string; areaLabel?: string };
    /** What people write for the country at the end of an address ("Ireland", "Éire"). */
    countryNames?: string[];
    /** The language addresses are written in, where it isn't English: Dutch puts the number after the street. */
    language?: string;
    near?: { path: string; cellLon: number; cellLat: number };
    /** Every other named thing and street addresses, from OSM (pipeline/hah/find.py). Optional. */
    find?: { find: string; findKeys: string; addr: string; addrKeys: string };
    /** Which county, district or state each indexed place is in (pipeline/hah/admin.py). Optional. */
    admin?: string;
    /** A US region's home state: its name and abbreviation are dropped from the end of what's typed. */
    state?: { name: string; abbr: string };
  };
  /**
   * `more`: further files of the basemap, each a band of zooms above `file`'s own (a large
   * country's is over the 500 MB one file may be); the app reads each tile from the file whose
   * band holds its zoom. A band too big for one file is split by area into stripes, one entry
   * each with the band's zooms and `x`: tile columns x[0] <= x < x[1] at `minzoom` (a tile at
   * zoom z is in the stripe holding x >> (z - minzoom)); a band's stripes are contiguous.
   */
  basemap: {
    file: string;
    glyphs: string;
    sprite: string;
    maxzoom: number;
    more?: { file: string; minzoom: number; maxzoom: number; x?: [number, number] }[];
  };
  /** Portal ids with a link builder in portals.ts; may be empty (a region with in-site listings only). */
  portals: string[];
  /**
   * Rough links for finding homes where no site takes an area's shape (a circle or box around it;
   * `roughLink` in portals.ts fills the template). Shown with the "no homes source" apology and when
   * the listings service fails. Only templates tested against the site. Optional.
   */
  homeLinks?: { name: string; url: string; shape: "circle" | "box" }[];
  /** The in-site listings service, where the region has one. */
  listings?: { url: string; channels: ("buy" | "rent")[]; source?: string };
  attribution: { text: string; url?: string }[];
}

/** City Finder's file (pipeline/hah/cities/build.py): a region's towns and what they can be filtered by. */
export interface CitiesFile {
  version: 1;
  built: string;
  criteria: CityCriterion[];
  /** criteria other regions have and this one doesn't */
  missing: { id: string; label: string }[];
  attribution: { text: string; url?: string }[];
  towns: CityTown[];
}
/**
 * Beside towns.json where the towns have a price (pipeline/hah/cities/build.py, `Side`): each town's
 * typical price by type of home, for the criterion `of`. A town has a type only where enough sold.
 */
export interface PricesFile {
  version: 1;
  built: string;
  of: string;
  how: string;
  /** `price`: the criterion's name for that type, "Typical flat price" */
  types: { id: string; label: string; price: string }[];
  towns: Record<string, Record<string, number>>;
}
export interface CityCriterion {
  id: string;
  label: string;
  /** a number of things, a share of people from 0 to 1, or money in `unit` (a currency code) */
  kind: "count" | "share" | "money";
  unit?: string;
  /** one or two sentences on how it is counted */
  how: string;
  source: { text: string; url?: string };
  /** the choices its filter offers: the least a town may have (money: the most) */
  levels: number[];
  /** the file beside this one with its figures by type (`PricesFile`), where there is one */
  byType?: string;
}
export interface CityTown {
  id: string;
  name: string;
  point: [number, number];
  people: number;
  /** outer rings of [lon, lat] */
  outline: [number, number][][];
  /** by criterion id; a town with no figure for one has no entry */
  values: Record<string, number>;
}

/** Top-level catalogue at the data root: which version of each region is live. */
export interface RegionsIndex {
  regions: {
    id: string;
    name: string;
    version: string;
    path: string;
    bbox: [number, number, number, number];
    /** the manifest's `area`, where it has one (entries published before 2026-12-04 lack it) */
    area?: [number, number][];
  }[];
}
