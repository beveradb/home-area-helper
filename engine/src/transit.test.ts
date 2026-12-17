import { describe, expect, test } from "vitest";
import { MapDataSource } from "./data";
import { LocalProjection, type LngLat, lonLatToTile } from "./geo";
import { gridForBBox } from "./grid";
import { CAT, computeTransitReach, DEFAULT_TRANSIT_TUNING, gather, NO_ALIGHT, NO_BOARD, parseConnTile, parseStops, rasterizeTransit, TransitData, type TransitMeta, type TransitTuning, transitSecondsAt } from "./transit";

const TARGET: LngLat = [5.11, 52.09];
const proj = new LocalProjection(TARGET);
const at = (x: number, y: number) => proj.toLngLat(x, y);

// stops: 0 near the target, 1 ten km east, 2 three hundred metres from 1, 3 twenty km east, 4 far west (rail)
const STOPS: LngLat[] = [at(300, 0), at(10_000, 0), at(10_000, 300), at(20_000, 0), at(-40_000, 0)];
const W0 = 7 * 3600; // window start: 07:00; arrive by 09:00 = 7200
const hm = (h: number, m: number) => h * 3600 + m * 60 - W0;

type Conn = [dep: number, arr: number, depT: number, arrT: number, trip: number, cat: number];

function stopsBytes(stops: LngLat[]): Uint8Array {
  const b = new Uint8Array(12 + stops.length * 8);
  const dv = new DataView(b.buffer);
  b.set([72, 65, 72, 83, 1]);
  dv.setUint32(8, stops.length, true);
  stops.forEach(([lon, lat], i) => {
    dv.setInt32(12 + i * 4, Math.round(lon * 1e6), true);
    dv.setInt32(12 + stops.length * 4 + i * 4, Math.round(lat * 1e6), true);
  });
  return b;
}

function tileBytes(layer: number, z: number, x: number, y: number, conns: Conn[]): Uint8Array {
  const sorted = [...conns].sort((a, b) => b[3] - a[3] || b[2] - a[2]);
  const m = sorted.length;
  const b = new Uint8Array(20 + m * 17);
  const dv = new DataView(b.buffer);
  b.set([72, 65, 72, 84, 1, layer, z, 0]);
  dv.setUint32(8, x, true);
  dv.setUint32(12, y, true);
  dv.setUint32(16, m, true);
  sorted.forEach((c, i) => {
    dv.setUint32(20 + i * 4, c[0], true);
    dv.setUint32(20 + m * 4 + i * 4, c[1], true);
    dv.setUint32(20 + m * 8 + i * 4, c[4], true);
    dv.setUint16(20 + m * 12 + i * 2, c[2], true);
    dv.setUint16(20 + m * 14 + i * 2, c[3], true);
    b[20 + m * 16 + i] = c[5];
  });
  return b;
}

const LOCAL = { id: "local", z: 10, maxSpeedMs: 18, cats: [CAT.bus, CAT.metro, CAT.tram, CAT.other] as number[] };
const FAST = { id: "fast", z: 7, maxSpeedMs: 75, cats: [CAT.rail, CAT.coach, CAT.ferry] as number[] };

function region(conns: Conn[]): TransitData {
  const files = new Map<string, Uint8Array>();
  files.set("transit/stops.bin", stopsBytes(STOPS));
  for (const layer of [LOCAL, FAST]) {
    const byTile = new Map<string, Conn[]>();
    for (const c of conns.filter((c) => layer.cats.includes(c[5] & 0x3f))) {
      const [lon, lat] = STOPS[c[0]];
      const { x, y } = lonLatToTile(lon, lat, layer.z);
      const k = `${x}/${y}`;
      byTile.set(k, [...(byTile.get(k) ?? []), c]);
    }
    for (const [k, cs] of byTile) {
      const [x, y] = k.split("/").map(Number);
      files.set(`transit/${layer.id}/${layer.z}/${k}.bin`, tileBytes(layer.id === "local" ? 0 : 1, layer.z, x, y, cs));
    }
  }
  const meta: TransitMeta = {
    stops: "transit/stops.bin",
    date: "2027-02-09",
    windowStartS: W0,
    windowS: 7200,
    trips: 10,
    layers: [LOCAL, FAST],
    modes: { bus: [CAT.bus], train: [CAT.rail, CAT.metro, CAT.tram, CAT.other], transit: [1, 2, 3, 4, 5, 6, 7] },
  };
  return new TransitData(new MapDataSource(files), meta);
}

// the walk to the target from stop 0 takes 4 minutes; every other stop is too far to walk
const egress = (lon: number, lat: number) => (Math.abs(lon - STOPS[0][0]) < 1e-6 && Math.abs(lat - STOPS[0][1]) < 1e-6 ? 240 : Infinity);
const min = (s: number) => s / 60;

describe("transit files", () => {
  test("stops and tiles round-trip", () => {
    const s = parseStops(stopsBytes(STOPS));
    expect(s.n).toBe(5);
    expect(s.lon[1]).toBeCloseTo(STOPS[1][0], 5);
    const t = parseConnTile(tileBytes(0, 10, 3, 4, [[1, 0, 100, 200, 0, CAT.bus], [2, 1, 50, 90, 1, CAT.bus]]));
    expect(t.m).toBe(2);
    expect([...t.arr]).toEqual([200, 90]); // latest arrival first
    expect([...t.trip]).toEqual([0, 1]);
    expect(() => parseConnTile(new Uint8Array(24))).toThrow();
  });

  test("gather orders connections by arrival, then departure", () => {
    const t = parseConnTile(tileBytes(0, 10, 0, 0, [[0, 1, 10, 50, 0, 1], [0, 1, 30, 50, 1, 1], [0, 1, 5, 20, 2, 1], [0, 1, 5, 20, 3, 2]]));
    const g = gather([t], new Set([1]), 0);
    expect(g.n).toBe(3); // the coach is not ridden by bus
    expect([...g.order].map((i) => [g.dep[i], g.arr[i]])).toEqual([[5, 20], [10, 50], [30, 50]]);
  });
});

/** One arrival time, 09:00: what the scan itself is tested with. */
const ON_THE_HOUR: TransitTuning = { ...DEFAULT_TRANSIT_TUNING, arriveSpanS: 0 };

describe("the journey, not the wait after it", () => {
  // stop 1 at 08:10 -> stop 0 at 08:36, then a 4 minute walk: there at 08:40
  const early: Conn[] = [[1, 0, hm(8, 10), hm(8, 36), 0, CAT.rail]];

  test("a train that gets in at 08:40 is a 31 minute journey, not 51 until nine", async () => {
    const r = await computeTransitReach(region(early), "train", TARGET, 7200, egress);
    expect(min(r.need[1])).toBe(31); // 08:09 to 08:40
    const wait = await computeTransitReach(region(early), "train", TARGET, 7200, egress, ON_THE_HOUR);
    expect(min(wait.need[1])).toBe(51);
  });

  test("so it is within half an hour or so, where the wait put it out of reach", async () => {
    expect((await computeTransitReach(region(early), "train", TARGET, 35 * 60, egress)).need[1]).toBe(31 * 60);
    expect((await computeTransitReach(region(early), "train", TARGET, 35 * 60, egress, ON_THE_HOUR)).need[1]).toBe(Infinity);
  });

  test("a quicker train that gets in before half past eight doesn't count", async () => {
    const r = await computeTransitReach(region([[1, 0, hm(8, 10), hm(8, 20), 0, CAT.rail]]), "train", TARGET, 7200, egress);
    expect(min(r.need[1])).toBe(21); // 08:09 to 08:30: it waits until half past, the earliest arrival that counts
  });

  test("the best of several trains, whichever gets in when", async () => {
    const r = await computeTransitReach(region([...early, [1, 0, hm(7, 40), hm(8, 50), 1, CAT.rail]]), "train", TARGET, 7200, egress);
    expect(min(r.need[1])).toBe(31);
  });

  test("never longer than it was: a train that gets in on the hour is timed as before", async () => {
    const onTime: Conn[] = [[1, 0, hm(8, 20), hm(8, 56), 0, CAT.rail]];
    for (const t of [undefined, ON_THE_HOUR]) expect(min((await computeTransitReach(region(onTime), "train", TARGET, 7200, egress, t)).need[1])).toBe(41);
  });
});

describe("reverse connection scan", () => {
  test("a direct bus: leave the stop a minute before it does", async () => {
    // bus trip 0: stop 1 at 08:20 -> stop 0 at 08:40; then a 4 minute walk
    const d = region([[1, 0, hm(8, 20), hm(8, 40), 0, CAT.bus]]);
    const r = await computeTransitReach(d, "bus", TARGET, 3600, egress, ON_THE_HOUR);
    expect(min(r.need[1])).toBe(41); // 08:19 to 09:00
    // areas are drawn from where someone boards: not the stop by the target (that's walking), nor
    // stop 2, 300 m from stop 1 (the walk from a home to stop 1 keeps to the access cap)
    expect(r.need[0]).toBe(Infinity);
    expect(r.need[2]).toBe(Infinity);
    expect(r.need[3]).toBe(Infinity);
    // a home beside stop 2 walks the 300 m (x 1.3, at 1.34 m/s) to stop 1
    expect(transitSecondsAt(r, STOPS[2]) / 60).toBeCloseTo(41 + (300 * 1.3) / 1.34 / 60, 0);
  });

  test("a bus that arrives too late for the walk can't be used", async () => {
    const d = region([[1, 0, hm(8, 40), hm(8, 57), 0, CAT.bus]]);
    const r = await computeTransitReach(d, "bus", TARGET, 3600, egress, ON_THE_HOUR);
    expect(r.need[1]).toBe(Infinity);
  });

  test("staying on board, and changing buses", async () => {
    // trip 1: stop 3 08:00 -> stop 1 08:15 -> stop 0 08:30; trip 2: stop 4 07:50 -> stop 3 07:59;
    // trip 3: stop 4 07:30 -> stop 2 07:55
    const d = region([
      [3, 1, hm(8, 0), hm(8, 15), 1, CAT.bus],
      [1, 0, hm(8, 15), hm(8, 30), 1, CAT.bus],
      [4, 3, hm(7, 50), hm(7, 59), 2, CAT.bus],
      [4, 2, hm(7, 30), hm(7, 55), 3, CAT.bus],
    ]);
    const r = await computeTransitReach(d, "bus", TARGET, 7200, egress, ON_THE_HOUR);
    expect(min(r.need[3])).toBe(61); // 07:59 -> 09:00, through trip 1
    expect(min(r.need[1])).toBe(46);
    // from stop 4: trip 2 reaches stop 3 at 07:59, just in time to board trip 1 there (07:59),
    // so leave stop 4 at 07:49 (71 min); trip 3 (via stop 2, a walk to stop 1) would mean 07:29
    expect(min(r.need[4])).toBe(71);
  });

  test("a mode rides only its own vehicles, and the limit is kept", async () => {
    const conns: Conn[] = [[4, 0, hm(8, 10), hm(8, 40), 5, CAT.rail]];
    const bus = await computeTransitReach(region(conns), "bus", TARGET, 3600, egress, ON_THE_HOUR);
    expect(bus.need[4]).toBe(Infinity);
    const train = await computeTransitReach(region(conns), "train", TARGET, 3600, egress, ON_THE_HOUR);
    expect(min(train.need[4])).toBe(51);
    const short = await computeTransitReach(region(conns), "train", TARGET, 1800, egress, ON_THE_HOUR);
    expect(short.need[4]).toBe(Infinity); // leaving at 08:09 is more than 30 minutes before 09:00
  });

  test("tiles far away are loaded once the trains reach them", async () => {
    // a train from 40 km west, then from there a bus from a stop 300 m away is only in a far tile
    const far: LngLat = [STOPS[4][0], STOPS[4][1]];
    const d = region([[4, 0, hm(8, 10), hm(8, 40), 5, CAT.rail]]);
    const r = await computeTransitReach(d, "transit", TARGET, 1800 * 2, egress, ON_THE_HOUR);
    expect(r.passes).toBeGreaterThanOrEqual(1);
    expect(r.bbox.minX).toBeLessThan(proj.toXY(far)[0]);
  });

  test("rasterised: walk from the stop, capped", async () => {
    const d = region([[1, 0, hm(8, 20), hm(8, 40), 0, CAT.bus]]);
    const r = await computeTransitReach(d, "bus", TARGET, 3600, egress, ON_THE_HOUR);
    const grid = gridForBBox(proj, r.bbox, { minCellM: 50, maxCells: 100_000 });
    const secs = rasterizeTransit(r, grid, 3600);
    const c1 = grid.cellAt(...proj.toXY(STOPS[1]));
    expect(secs[c1]).toBeCloseTo(41 * 60, -1);
    const away = grid.cellAt(...proj.toXY(at(10_000 + 500, -500)));
    expect(secs[away]).toBeGreaterThan(41 * 60);
    expect(secs[away]).toBeLessThanOrEqual(3600);
    expect(() => rasterizeTransit(r, grid, 7200)).toThrow();
  });

  test("default tuning is sensible", () => {
    expect(DEFAULT_TRANSIT_TUNING.accessCapS).toBeGreaterThanOrEqual(600);
  });
});


describe("robustness", () => {
  test("walks between stops are found at any latitude in a tall region", async () => {
    // the first stop far south, a pair 390 m apart (east-west) far north
    const south: LngLat = [5, 40];
    const north: LngLat = [5, 52];
    const p = new LocalProjection(north);
    const stops = [south, north, p.toLngLat(390, 0)];
    const files = new Map([["transit/stops.bin", stopsBytes(stops)]]);
    const d = new TransitData(new MapDataSource(files), { stops: "transit/stops.bin", date: "2027-02-09", windowStartS: W0, windowS: 7200, trips: 1, layers: [], modes: {} });
    const s = await d.stops();
    const out: { stop: number; m: number }[] = [];
    d.near(s, 1, 400, out);
    expect(out.map((x) => x.stop)).toEqual([2]);
  });

  test("a failed stops download is tried again by the next search", async () => {
    let calls = 0;
    const ds = {
      async getBytes(path: string) {
        calls++;
        if (calls === 1) throw new Error("network");
        return path === "transit/stops.bin" ? stopsBytes(STOPS) : null;
      },
    };
    const d = new TransitData(ds, { stops: "transit/stops.bin", date: "2027-02-09", windowStartS: W0, windowS: 7200, trips: 1, layers: [LOCAL], modes: { bus: [CAT.bus] } });
    await expect(d.stops()).rejects.toThrow("network");
    await expect(d.stops()).resolves.toMatchObject({ n: STOPS.length });
  });

  test("a search that reaches every tile it needs isn't truncated", async () => {
    const r = await computeTransitReach(region([[1, 0, hm(8, 20), hm(8, 40), 0, CAT.bus]]), "bus", TARGET, 3600, egress, ON_THE_HOUR);
    expect(r.truncated).toBe(false);
  });
});


describe("boarding and alighting", () => {
  test("no one boards where the timetable says no pickup, but the vehicle runs through", async () => {
    // trip 7: stop 3 08:00 -> stop 1 08:15 (no pickup at stop 1) -> stop 0 08:30
    const d = region([
      [3, 1, hm(8, 0), hm(8, 15), 7, CAT.bus],
      [1, 0, hm(8, 15), hm(8, 30), 7, CAT.bus | NO_BOARD],
    ]);
    const r = await computeTransitReach(d, "bus", TARGET, 7200, egress, ON_THE_HOUR);
    expect(r.need[1]).toBe(Infinity);
    expect(min(r.need[3])).toBe(61); // boarded at stop 3, through stop 1
  });

  test("no one gets off where the timetable says no drop off", async () => {
    // trip 8 sets down only at stop 1, not at stop 0 by the target
    const d = region([[1, 0, hm(8, 20), hm(8, 40), 8, CAT.bus | NO_ALIGHT]]);
    const r = await computeTransitReach(d, "bus", TARGET, 3600, egress, ON_THE_HOUR);
    expect(r.need[1]).toBe(Infinity);
  });

  test("gather keeps the flags and reads the category under them", () => {
    const t = parseConnTile(tileBytes(0, 10, 0, 0, [[0, 1, 10, 50, 0, CAT.bus | NO_BOARD]]));
    const g = gather([t], new Set([CAT.bus]), 0);
    expect(g.n).toBe(1);
    expect(g.flags[0]).toBe(NO_BOARD);
  });
});
