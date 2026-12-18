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
  test("the ride, the time at the station and the train all count", async () => {
    const mode = "drive"; // the fixture town has no cycle roads
    const ride = byNode(await computeReach(ds(), META, mode, STATION, 600, DEFAULT_TUNING[mode]));
    const whole = byNode(await computeStationReach(ds(), META, mode, trains([[STATION, 1800]]), 3600, DEFAULT_TUNING[mode]));
    expect(ride.size).toBeGreaterThan(3);
    for (const [at, s] of ride) {
      const got = whole.get(at);
      if (got === undefined) {
        // a pin joins roads up to 2 km away; a station only those within 500 m
        const [lon, lat] = at.split(",").map((v) => Number(v) / 1e6);
        expect(haversineM(STATION, [lon, lat])).toBeGreaterThan(500);
      } else expect(got).toBeCloseTo(1800 + STATION_ACCESS[mode].overheadS + s, 0);
    }
  });

  test("nothing past the limit, however short the ride", async () => {
    // 50 minutes of train and 5 to park leave 5 minutes' drive out of an hour; 58 leave none
    const far = await computeStationReach(ds(), META, "drive", trains([[STATION, 3000]]), 3600, DEFAULT_TUNING.drive);
    for (const s of byNode(far).values()) expect(s).toBeLessThanOrEqual(3600);
    expect(byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 3480]]), 3600, DEFAULT_TUNING.drive)).size).toBe(0);
  });

  test("the ride itself is capped, though there is time left", async () => {
    const capS = 40;
    const all = byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 600]]), 3600, DEFAULT_TUNING.drive));
    const some = byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 600]]), 3600, DEFAULT_TUNING.drive, { capS, overheadS: 300 }));
    expect(some.size).toBeGreaterThan(0);
    expect(some.size).toBeLessThan(all.size);
    for (const s of some.values()) expect(s - 900).toBeLessThanOrEqual(capS);
  });

  test("the better of two stations is used", async () => {
    const one = byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 2400]]), 3600, DEFAULT_TUNING.drive));
    const two = byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 2400], [STATION, 1200]]), 3600, DEFAULT_TUNING.drive));
    for (const [at, s] of one) expect(two.get(at)).toBeCloseTo(s - 1200, 0);
  });

  test("a far, fast station never hides a near, slower one whose ride is within the cap", async () => {
    // every junction, every cap and every head start against the two stations searched alone
    const NEAR: LngLat = [-0.25, 52.5705];
    const alone = async (at: LngLat) => new Map([...byNode(await computeStationReach(ds(), META, "drive", trains([[at, 600]]), 3600, DEFAULT_TUNING.drive, { capS: 3000, overheadS: 0 }))].map(([k, s]) => [k, s - 600]));
    const [a, b] = [await alone(STATION), await alone(NEAR)];
    for (const capS of [30, 60, 90, 130, 170, 220, 280]) for (const later of [0, 20, 60, 150, 400]) {
      const got = byNode(await computeStationReach(ds(), META, "drive", trains([[STATION, 600], [NEAR, 600 + later]]), 3600, DEFAULT_TUNING.drive, { capS, overheadS: 0 }));
      for (const at of new Set([...a.keys(), ...b.keys()])) {
        const ra = a.get(at) ?? Infinity;
        const rb = b.get(at) ?? Infinity;
        const best = Math.min(ra <= capS ? 600 + ra : Infinity, rb <= capS ? 600 + later + rb : Infinity);
        const s = got.get(at) ?? Infinity;
        if (best === Infinity) expect(s).toBe(Infinity);
        else expect(Math.abs(s - best)).toBeLessThan(1);
      }
    }
  });

  test("no station in reach, or none near a road, is an empty answer and not an error", async () => {
    const none = await computeStationReach(ds(), META, "drive", trains([[STATION, Infinity]]), 3600, DEFAULT_TUNING.drive);
    const sea = await computeStationReach(ds(), META, "drive", trains([[[-30, 40], 600]]), 3600, DEFAULT_TUNING.drive);
    expect([byNode(none).size, byNode(sea).size]).toEqual([0, 0]);
  });
});
