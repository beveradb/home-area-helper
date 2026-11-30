/** The region manifest the pipeline publishes (pipeline/hah/manifest.py) and the app reads. */

import type { RoadMode } from "./roads";
import type { RoadsMeta } from "./surface";

export type TransitMode = "bus" | "coach" | "train" | "transit";
export type Mode = RoadMode | TransitMode;
export const ROAD_MODES: RoadMode[] = ["walk", "cycle", "drive"];
export const ALL_MODES: Mode[] = ["walk", "cycle", "bus", "coach", "train", "transit", "drive"];

export interface IndicatorMeta {
  id: string;
  label: string;
  /** nation code -> that nation's name for the domain; nations missing here lack it */
  nations: Record<string, string>;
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
  defaultView: { center: [number, number]; zoom: number };
  units: "imperial" | "metric";
  arriveBy: string;
  modes: Record<Mode, ModeMeta>;
  roads: RoadsMeta;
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
  };
  /** Optional: regions without it can't filter or shade by walkability. */
  walkability?: WalkabilityMeta;
  /** `near`: places by map cell, for naming result areas (optional; older data lacks it) */
  geocode: { postcodes: string; names: string; near?: { path: string; cellLon: number; cellLat: number } };
  basemap: { file: string; glyphs: string; sprite: string; maxzoom: number };
  portals: ("zoopla" | "rightmove" | "onthemarket")[];
  attribution: { text: string; url?: string }[];
}

/** Top-level catalogue at the data root: which version of each region is live. */
export interface RegionsIndex {
  regions: { id: string; name: string; version: string; path: string; bbox: [number, number, number, number] }[];
}
