/// <reference lib="webworker" />
import { HttpDataSource, type LngLat, NoNetworkNearby, PMTilesZoneSource, type PointFacts, type Query, QueryEngine, type RegionManifest, type TargetQuery } from "@homearea/engine";
import { expose } from "comlink";
import { PMTiles } from "pmtiles";

let engine: QueryEngine | null = null;

export interface RunOutcome {
  ok: boolean;
  result?: Awaited<ReturnType<QueryEngine["run"]>>;
  error?: string;
}

const api = {
  init(base: string, manifest: RegionManifest): void {
    const ds = new HttpDataSource(base);
    const zones = new PMTilesZoneSource(new PMTiles(`${base}/${manifest.zones.file}`));
    const walk = manifest.walkability ? new PMTilesZoneSource(new PMTiles(`${base}/${manifest.walkability.file}`)) : null;
    engine = new QueryEngine(ds, zones, manifest, walk);
  },
  async run(q: Query): Promise<RunOutcome> {
    if (!engine) return { ok: false, error: "The search engine hasn't loaded yet." };
    try {
      return { ok: true, result: await engine.run(q) };
    } catch (e) {
      if (e instanceof NoNetworkNearby) return { ok: false, error: `${e.message}. Move the pin closer to a road or path.` };
      console.error(e);
      return { ok: false, error: e instanceof Error ? e.message : String(e) };
    }
  },
  /** Minutes from each point to a place, for comparing towns; the last search's answer stays as it is. */
  async minutesAt(t: TargetQuery, points: LngLat[]): Promise<{ ok: true; minutes: (number | null)[] } | { ok: false; error: string }> {
    if (!engine) return { ok: false, error: "The search engine hasn’t loaded yet." };
    try {
      return { ok: true, minutes: await engine.minutesAt(t, points) };
    } catch (e) {
      if (e instanceof NoNetworkNearby) return { ok: false, error: `${e.message}. Choose a place closer to a road.` };
      console.error(e);
      return { ok: false, error: "The journey times couldn’t be worked out. Try again." };
    }
  },
  /** How one point measures up against the last search ("why not here?"); null before any search. */
  async explain(at: LngLat): Promise<PointFacts | null> {
    return (await engine?.explain(at)) ?? null;
  },
  /** Mean walkability per area of the last result (null when the region has none). */
  async areaWalkability(): Promise<(number | null)[] | null> {
    try {
      return (await engine?.areaWalkability()) ?? null;
    } catch {
      return null; // a nicety: the result stands without it
    }
  },
};

export type EngineApi = typeof api;
expose(api);
