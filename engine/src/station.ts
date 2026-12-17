/**
 * Cycling or driving to the station at the home end of a public transport journey.
 *
 * The timetable search gives, for every station, how long before the arrive-by time someone has to
 * be there (`TransitReach.stationNeed`). The road search then runs backwards from all of them at
 * once, each starting at that time plus a fixed time at the station (parking, reaching the
 * platform), so what comes out is door to door: the ride, the station and the train.
 */

import type { DataSource } from "./data";
import type { SourceNode } from "./dijkstra";
import { haversineM, lonLatToTile, tileKey } from "./geo";
import { cappedRides } from "./ride";
import { SLOT_SHIFT, TiledGraph } from "./roads";
import { type ModeTuning, reachFrom, type Reach, type RoadsMeta, SNAP_NEAREST, WALK_MS } from "./surface";
import type { TransitReach } from "./transit";

/** How someone gets from home to the stop they leave from. */
export type StationAccess = "walk" | "cycle" | "drive";
export type StationRide = Exclude<StationAccess, "walk">;

/** The longest ride to a station, so "by train" doesn't become driving most of the way, and the time to park and reach the platform. */
export const STATION_ACCESS: Record<StationRide, { capS: number; overheadS: number }> = {
  cycle: { capS: 1200, overheadS: 120 },
  drive: { capS: 1800, overheadS: 300 },
};

/** A station further than this from any road the mode can use is left out. */
const SNAP_M = 500;

export async function computeStationReach(
  ds: DataSource,
  meta: RoadsMeta,
  mode: StationRide,
  transit: TransitReach,
  limitS: number,
  tuning: ModeTuning,
  access: { capS: number; overheadS: number } = STATION_ACCESS[mode],
): Promise<Reach> {
  const g = new TiledGraph(ds, mode, meta[mode].z);
  const { stops, stationNeed } = transit;
  // a station is many stops, one a platform: the one that can be left latest stands for those within a few metres
  const best = new Map<string, { at: [number, number]; need: number }>();
  for (let s = 0; s < stops.n; s++) {
    const need = stationNeed[s] + access.overheadS;
    if (!(need < limitS)) continue;
    const key = `${stops.lon[s].toFixed(4)},${stops.lat[s].toFixed(4)}`;
    const known = best.get(key);
    if (!known || need < known.need) best.set(key, { at: [stops.lon[s], stops.lat[s]], need });
  }
  const byTile = new Map<number, { at: [number, number]; need: number; near: { id: number; m: number }[] }[]>();
  for (const st of best.values()) {
    // the tiles a road within SNAP_M could be in
    const dLat = SNAP_M / 110_574;
    const dLon = SNAP_M / (111_320 * Math.cos((st.at[1] * Math.PI) / 180));
    const entry = { ...st, near: [] };
    const nw = lonLatToTile(st.at[0] - dLon, st.at[1] + dLat, g.z);
    const se = lonLatToTile(st.at[0] + dLon, st.at[1] - dLat, g.z);
    for (let x = nw.x; x <= se.x; x++)
      for (let y = nw.y; y <= se.y; y++) {
        const k = tileKey(x, y);
        const list = byTile.get(k);
        if (list) list.push(entry);
        else byTile.set(k, [entry]);
      }
  }
  await g.ensureTiles(byTile.keys());
  const sources: SourceNode[] = [];
  for (const [key, stations] of byTile) {
    const slot = g.slotOf(key);
    if (slot === undefined) continue;
    const t = g.tiles[slot];
    for (const st of stations) {
      const lon = st.at[0] * 1e6;
      const lat = st.at[1] * 1e6;
      const dLatE6 = (SNAP_M / 110_574) * 1e6;
      const dLonE6 = (SNAP_M / (111_320 * Math.cos((st.at[1] * Math.PI) / 180))) * 1e6;
      for (let i = 0; i < t.n; i++) {
        if (!(t.flags[i] & 1) || Math.abs(t.latE6[i] - lat) > dLatE6 || Math.abs(t.lonE6[i] - lon) > dLonE6) continue;
        const m = haversineM(st.at, [t.lonE6[i] / 1e6, t.latE6[i] / 1e6]);
        if (m <= SNAP_M) st.near.push({ id: slot * SLOT_SHIFT + i, m });
      }
    }
  }
  for (const st of new Set([...byTile.values()].flat())) {
    st.near.sort((a, b) => a.m - b.m);
    st.near.forEach(({ id, m }, k) => {
      if (k < SNAP_NEAREST || m <= tuning.snapRadiusM) sources.push({ id, seconds: st.need + m / WALK_MS, baseS: st.need });
    });
  }
  const res = await cappedRides(g, sources, limitS, tuning.costs, access.capS);
  return { ...reachFrom(g, res, mode, transit.target, limitS, tuning), left: res.left };
}
