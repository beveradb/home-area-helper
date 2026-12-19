/** Getting to the station, through the whole engine: the fixture's roads with a made-up train. */
import { PMTiles } from "pmtiles";
import { describe, expect, test } from "vitest";
import { FilePMTilesSource, FIXTURE, FsDataSource } from "../test/fsdata";
import { connTileBytes, stopsBytes } from "../test/transitdata";
import type { DataSource } from "./data";
import { type LngLat, lonLatToTile } from "./geo";
import type { RegionManifest } from "./manifest";
import { PMTilesZoneSource } from "./pmtilesSource";
import { QueryEngine } from "./query";
import { CAT } from "./transit";

const WORK: LngLat = [-0.25, 52.572];
// the train leaves a stop on the fixture's streets for one beside WORK: 08:20 to 08:45
const HOME_STATION: LngLat = [-0.25, 52.5705];
const W0 = 7 * 3600;
const at = (h: number, m: number) => h * 3600 + m * 60 - W0;

function region(cat: number): DataSource {
  const roads = new FsDataSource(FIXTURE);
  const t = lonLatToTile(HOME_STATION[0], HOME_STATION[1], 10);
  const files: Record<string, Uint8Array> = {
    "transit/stops.bin": stopsBytes([WORK, HOME_STATION]),
    [`transit/local/10/${t.x}/${t.y}.bin`]: connTileBytes(0, 10, t.x, t.y, [[1, 0, at(8, 20), at(8, 45), 0, cat]]),
  };
  return { getBytes: async (p) => files[p] ?? (p.startsWith("transit/") ? null : roads.getBytes(p)) };
}

const mode = (enabled = true) => ({ label: "x", enabled });
const manifest = {
  id: "fixture",
  modes: { walk: mode(), cycle: mode(), drive: mode(), bus: mode(), coach: mode(false), train: mode(), transit: mode() },
  roads: { walk: { z: 16, maxSpeedMs: 1.34 }, cycle: { z: 16, maxSpeedMs: 4.4 }, drive: { z: 16, maxSpeedMs: 31 } },
  zones: { maxzoom: 12, indicators: [] },
  transit: {
    stops: "transit/stops.bin", date: "2027-02-09", windowStartS: W0, windowS: 7200, trips: 1,
    layers: [{ id: "local", z: 10, maxSpeedMs: 18, cats: [1, 2, 3, 4, 5, 6, 7] }],
    modes: { bus: [CAT.bus], train: [CAT.rail], transit: [1, 2, 3, 4, 5, 6, 7] },
    // only the train, and a short walk to it: the whole test town is a few minutes across
    tuning: { walkOnlyCapS: 0, accessCapS: 120 },
  },
} as unknown as RegionManifest;

async function area(cat: number, m: "bus" | "train", minutes: number, toStation?: "walk" | "cycle" | "drive"): Promise<number> {
  const e = new QueryEngine(region(cat), new PMTilesZoneSource(new PMTiles(new FilePMTilesSource(`${FIXTURE}/zones.pmtiles`))), manifest);
  const r = await e.run({ targets: [{ at: WORK, label: "Work", modes: { [m]: minutes }, fallbackRadiusM: 1000, toStation }], combine: "all", filters: { deprivation: {} } });
  return r.areaKm2;
}

describe("a search by train with a ride to the station", () => {
  test("a drive to the station comes on top of the limit, which is the train's", async () => {
    // left at 08:19, so 41 minutes of train: within 45 minutes, walking to the station leaves 4
    expect(await area(CAT.rail, "train", 45, "drive")).toBeGreaterThan(await area(CAT.rail, "train", 45) * 2);
  });

  test("driving to the station reaches homes that walking doesn't, in the same time", async () => {
    const walk = await area(CAT.rail, "train", 60);
    const drive = await area(CAT.rail, "train", 60, "drive");
    expect(walk).toBeGreaterThan(0);
    expect(drive).toBeGreaterThan(walk);
  });

  test("no choice, or walking, is the search it always was", async () => {
    expect(await area(CAT.rail, "train", 60, "walk")).toBe(await area(CAT.rail, "train", 60));
  });

  test("nobody drives to a bus stop", async () => {
    expect(await area(CAT.bus, "bus", 48, "drive")).toBe(await area(CAT.bus, "bus", 48));
  });
});
