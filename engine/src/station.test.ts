import { describe, expect, test } from "vitest";
import { FIXTURE, FsDataSource } from "../test/fsdata";
import { haversineM, type LngLat } from "./geo";
import { computeStationReach, STATION_ACCESS } from "./station";
import { computeReach, DEFAULT_TUNING, type Reach, type RoadsMeta } from "./surface";
import { DEFAULT_TRANSIT_TUNING, type TransitReach } from "./transit";

const META: RoadsMeta = { walk: { z: 16, maxSpeedMs: 1.34 }, cycle: { z: 16, maxSpeedMs: 4.4 }, drive: { z: 16, maxSpeedMs: 31 } };
const STATION: LngLat = [-0.25, 52.572];
const ds = () => new FsDataSource(FIXTURE);

/** A journey already searched: from each station, this many seconds to a target far away. */
function trains(stations: [LngLat, number][], limitS = 3600): TransitReach {
  return {
    mode: "train", target: [-0.12, 51.53], limitS,
    need: new Float32Array(stations.length).fill(Infinity),
    stationNeed: Float32Array.from(stations.map(([, s]) => s)),
    stops: { n: stations.length, lon: Float64Array.from(stations.map(([p]) => p[0])), lat: Float64Array.from(stations.map(([p]) => p[1])) },
    tuning: DEFAULT_TRANSIT_TUNING, bbox: { minX: 0, minY: 0, maxX: 0, maxY: 0 }, scanned: 0, passes: 1, truncated: false,
  };
}

/** Every reached node's seconds, by position (two searches load their tiles in different orders). */
function byNode(r: Reach): Map<string, number> {
  const out = new Map<string, number>();
  r.graph.tiles.forEach((t, s) => {
    for (let i = 0; i < t.n; i++) if (r.seconds[s][i] < Infinity) out.set(`${t.lonE6[i]},${t.latE6[i]}`, r.seconds[s][i]);
  });
  return out;
}

describe("getting to the station", () => {
  test("the limit is the train's: a ride up to the cap comes on top, and the time is the train's", async () => {
    const mode = "drive"; // the fixture town has no cycle roads
    const capS = STATION_ACCESS[mode].capS;
    const ride = byNode(await computeReach(ds(), META, mode, STATION, capS, DEFAULT_TUNING[mode]));
    // 58 minutes of train out of an hour: the whole ride still counts
    const got = byNode(await computeStationReach(ds(), META, mode, trains([[STATION, 3480]]), 3600, DEFAULT_TUNING[mode]));
    expect(ride.size).toBeGreaterThan(3);
    for (const [at, s] of ride) {
      if (s > capS - 60) continue; // the station joins the roads a little apart from a pin
      const t = got.get(at);
      if (t === undefined) {
        // a pin joins roads up to 2 km away; a station only those within 500 m
        const [lon, lat] = at.split(",").map((v) => Number(v) / 1e6);
        expect(haversineM(STATION, [lon, lat])).toBeGreaterThan(500);
      } else expect(t).toBe(3480);
    }
  });

  test("a train over the limit is no use, however short the ride", async () => {
    expect(byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 3660]]), 3600, DEFAULT_TUNING.drive)).size).toBe(0);
  });

  test("the ride itself is capped", async () => {
    const capS = 40;
    const all = byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 600]]), 3600, DEFAULT_TUNING.drive));
    const some = byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 600]]), 3600, DEFAULT_TUNING.drive, { capS }));
    expect(some.size).toBeGreaterThan(0);
    expect(some.size).toBeLessThan(all.size);
  });

  test("the quicker of two trains within the ride is the one given", async () => {
    const NEAR: LngLat = [-0.25, 52.5705];
    const one = byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 2400]]), 3600, DEFAULT_TUNING.drive));
    const two = byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 2400], [NEAR, 1200]]), 3600, DEFAULT_TUNING.drive));
    expect([...two.values()].filter((s) => s === 1200).length).toBeGreaterThan(0);
    for (const [at, s] of one) expect(two.get(at)).toBeLessThanOrEqual(s);
  });

  test("no station in reach, or none near a road, is an empty answer and not an error", async () => {
    const none = await computeStationReach(ds(), META, "drive", trains([[STATION, Infinity]]), 3600, DEFAULT_TUNING.drive);
    const sea = await computeStationReach(ds(), META, "drive", trains([[[-30, 40], 600]]), 3600, DEFAULT_TUNING.drive);
    expect([byNode(none).size, byNode(sea).size]).toEqual([0, 0]);
  });
});
