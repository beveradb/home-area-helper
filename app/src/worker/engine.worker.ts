/// <reference lib="webworker" />
import { HttpDataSource, type LngLat, NoNetworkNearby, PMTilesZoneSource, type PointFacts, type Query, QueryEngine, type RegionManifest } from "@homearea/engine";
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
