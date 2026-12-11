import { describe, expect, test } from "vitest";
import {
  applyAccepted,
  blocking,
  busiestSpot,
  busiestSpots,
  stopsNear,
  markKnown,
  type Finding,
  peerFindings,
  peerRows,
  pickTowns,
  regionFindings,
  regionPlaces,
  sheet,
  type TownMeasure,
  type TownRow,
  townFindings,
} from "./checks";

// biggest first, as towns.json is
const rows: TownRow[] = ([
  ["Chicago", -87.65, 41.85, 2_700_000, "US", "IL"],
  ["Toronto", -79.4, 43.7, 2_794_356, "CA", "08"],
  ["Mississauga", -79.65, 43.58, 717_961, "CA", "08"], // 25 km from Toronto: its own city
  ["North York", -79.42, 43.77, 636_000, "CA", "08"], // 8 km: the same city
  ["Montréal", -73.59, 45.51, 1_762_949, "CA", "10"],
  ["Belfast", -5.93, 54.6, 348_005, "GB", "NIR"],
  ["Glasgow", -4.25, 55.86, 626_410, "GB", "SCT"],
] as TownRow[]).sort((a, b) => b[3] - a[3]);
const CANADA_BBOX: [number, number, number, number] = [-141.01, 41.68, -52.62, 83.11];

describe("targets", () => {
  test("a region's towns come from its country, inside its box, one per city, biggest first", () => {
    // Chicago is inside Canada's box: the country decides, not the box
    expect(pickTowns(rows, "ca", CANADA_BBOX, undefined, 5).map((t) => t.name)).toEqual(["Toronto", "Montréal", "Mississauga"]);
    expect(pickTowns(rows, "ca", CANADA_BBOX, undefined, 1).map((t) => t.name)).toEqual(["Toronto"]);
  });
  test("an area ring narrows the box", () => {
    const quebec: [number, number][] = [[-80, 45], [-60, 45], [-60, 50], [-80, 50], [-80, 45]];
    expect(pickTowns(rows, "ca", CANADA_BBOX, quebec, 5).map((t) => t.name)).toEqual(["Montréal"]);
  });
  test("regions name their places: states, Northern Ireland apart from Great Britain", () => {
    expect(regionPlaces("us-il")).toEqual({ cc: "US", admin1: ["IL"] });
    expect(regionPlaces("de")).toEqual({ cc: "DE" });
    expect(pickTowns(rows, "gb", [-8, 49, 2, 61], undefined, 5).map((t) => t.name)).toEqual(["Glasgow"]);
    expect(pickTowns(rows, "nir", [-8.2, 54, -5.4, 55.4], undefined, 5).map((t) => t.name)).toEqual(["Belfast"]);
    expect(regionPlaces("somewhere-new")).toBeNull();
  });
});

describe("centre for transit", () => {
  test("the cells with the most stops, most first: a short town is tried from the next ones too", () => {
    const at: [number, number] = [0, 0];
    // three stops at 0.0045° east (500 m-ish), two at 0.0145° east (1.6 km), one at the point
    const lon = [0.0045, 0.0046, 0.0047, 0.0145, 0.0146, 0.0001];
    const lat = [0.0001, 0.0001, 0.0001, 0.0001, 0.0001, 0.0001];
    const spots = busiestSpots(lon, lat, at, 5);
    expect(spots.length).toBe(3);
    expect(spots[0][0]).toBeCloseTo(0.0046, 4);
    expect(spots[1][0]).toBeCloseTo(0.01455, 4);
    expect(busiestSpot(lon, lat, at)).toEqual(spots[0]);
    expect(busiestSpots([], [], at, 3)).toEqual([at]);
  });

  test("the busiest 500 m of stops near the town's point, not a park GeoNames put it on", () => {
    const at: [number, number] = [-73.59, 45.51]; // Mount Royal
    const lon = [-73.567, -73.5672, -73.5668, -73.5671, -73.6, -73.7];
    const lat = [45.501, 45.5012, 45.5008, 45.5011, 45.52, 45.6]; // four downtown, one near, one 10 km off
    const c = busiestSpot(lon, lat, at);
    expect(c[0]).toBeCloseTo(-73.567, 3);
    expect(c[1]).toBeCloseTo(45.501, 3);
    expect(busiestSpot([], [], at)).toEqual(at);
  });
});

const town = (name: string, pop: number, areas: Record<string, number | null>, extra: Partial<TownMeasure> = {}): TownMeasure => ({
  town: { name, at: [0, 0], pop },
  areas,
  errors: {},
  ...extra,
});
// Vancouver's numbers, 2026-12-09: fixed and broken (the day past the feeds' end)
const roads = { walk30: 12.2, walk20: 5.7, walk10: 1.5, cycle20: 44.5, drive20: 408.7 };
const good = { ...roads, bus30: 26.2, train30: 34.5, transit30: 60.1 };
const broken = { ...roads, bus30: 3.3, train30: 3.3, transit30: 5.1 };
const ids = (fs: Finding[], level: string) => fs.filter((f) => f.level === level).map((f) => f.id);
const TRANSIT = ["bus", "train", "transit"];

describe("rules for a town", () => {
  test("believable answers pass", () => {
    expect(ids(townFindings(town("Vancouver", 600_000, good), TRANSIT), "FAIL")).toEqual([]);
    expect(ids(townFindings(town("Vancouver", 600_000, good), TRANSIT), "WARN")).toEqual([]);
  });
  test("transit that doesn't beat walking: a warning in a city, a failure in a city of a million", () => {
    expect(ids(townFindings(town("Vancouver", 600_000, broken), TRANSIT), "WARN")).toEqual(["transit-beats-walk@Vancouver"]);
    expect(ids(townFindings(town("Toronto", 2_794_356, broken), TRANSIT), "FAIL")).toEqual(["transit-beats-walk@Toronto"]);
    // a small town: said for the region as a whole (transit-towns), not town by town
    expect(ids(townFindings(town("Kamloops", 90_000, { ...roads, transit30: 4 }), ["transit"]), "WARN")).toEqual([]);
  });
  test("more time, a bike, a car, and 'any public transport' covering each kind", () => {
    const bad = { walk30: 5, walk20: 6, walk10: 1, cycle20: 7, drive20: 6, bus30: 30, train30: 10, transit30: 20 };
    expect(ids(townFindings(town("X", 50_000, bad), TRANSIT), "FAIL").sort()).toEqual(
      ["any-covers-bus@X", "cycle-beats-walk@X", "drive-beats-walk@X", "more-time@X"].sort(),
    );
  });
  test("a small island where the land runs out (Cheung Chau, car-free) isn't held to the bike and car rules", () => {
    const island = { walk30: 4.7, walk20: 3.4, walk10: 1.3, cycle20: 3.6, drive20: 3.0 };
    const fs = townFindings(town("Cheung Chau", 19_769, island), []);
    expect(ids(fs, "FAIL")).toEqual([]);
    expect(ids(fs, "WARN")).toEqual([]);
    expect(ids(fs, "PASS")).toContain("land-runs-out@Cheung Chau");
    // a city whose walk stops growing is a broken graph, not an island
    expect(ids(townFindings(town("Big", 500_000, island), []), "FAIL").sort()).toEqual(["cycle-beats-walk@Big", "drive-beats-walk@Big"]);
  });
  test("a car slower than a bike in a city centre at 9 am warns (central London), slower than walking fails", () => {
    const london = { walk30: 12, walk20: 5.7, walk10: 1.4, cycle20: 77.1, drive20: 21.6 };
    expect(ids(townFindings(town("London", 8_900_000, london), []), "WARN")).toEqual(["drive-beats-cycle@London"]);
    expect(ids(townFindings(town("London", 8_900_000, london), []), "FAIL")).toEqual([]);
  });
  test("a centre that is all very walkable is fine; none of it warns", () => {
    expect(ids(townFindings(town("London", 8_900_000, roads, { filterShares: { walkability: 0.99 } }), []), "WARN")).toEqual([]);
    expect(ids(townFindings(town("Jackson", 150_000, roads, { filterShares: { walkability: 0 } }), []), "WARN")).toEqual(["walkability-varies@Jackson"]);
  });
  test("a search that throws fails", () => {
    const m = town("Y", 50_000, { walk30: null }, { errors: { walk30: "No walkable roads within 2 km of this point" } });
    expect(ids(townFindings(m, []), "FAIL")).toEqual(["search-walk30@Y"]);
  });
  test("a neighbourhood filter that keeps all or nothing of a city warns: the measure looks flat", () => {
    const m = town("Berlin", 3_500_000, roads, { filterShares: { deprivation: 1, walkability: 0.4 } });
    expect(ids(townFindings(m, []), "WARN")).toEqual(["measure-varies@Berlin"]);
  });
});

describe("rules for a region", () => {
  const five = (t: Record<string, number>) =>
    ["Toronto", "Montréal", "Calgary", "Ottawa", "Edmonton"].map((n, i) => town(n, 2_000_000 - i * 200_000, i < 2 ? t : good));
  test("Canada on 2027-01-12 fails: transit no better than walking in a third of its cities", () => {
    const fs = regionFindings(five(broken), TRANSIT);
    expect(ids(fs, "FAIL")).toContain("transit-region");
    expect(fs.find((f) => f.id === "transit-region")!.message).toMatch(/3 of the region.s 5 cities of 200,000\+/);
  });
  test("a region of small towns with no timetabled service warns (many publish none), not fails", () => {
    const towns = ["Cheyenne", "Casper", "Gillette"].map((n) => town(n, 60_000, { ...roads, transit30: 3.7 }));
    const fs = regionFindings(towns, ["transit"]);
    expect(ids(fs, "FAIL")).toEqual([]);
    expect(ids(fs, "WARN")).toContain("transit-towns");
  });
  test("a city no feed reaches (no stop within 5 km) warns, to accept with a reason; one with stops and no service still fails", () => {
    const mx = ["Mexico City", "Tijuana", "Puebla", "Ecatepec", "Querétaro"].map((n, i) =>
      town(n, 2_000_000 - i * 100_000, i === 0 || i === 4 ? good : broken, { stopsNear: i === 0 || i === 4 ? 900 : 0 }));
    const fs = regionFindings(mx, TRANSIT);
    expect(ids(fs, "FAIL")).toEqual([]);
    expect(ids(fs, "WARN")).toEqual(expect.arrayContaining(["no-timetable@Tijuana", "no-timetable@Puebla", "no-timetable@Ecatepec"]));
    const stopsButNoService = mx.map((t) => ({ ...t, stopsNear: 900 }));
    expect(ids(regionFindings(stopsButNoService, TRANSIT), "FAIL")).toContain("transit-region");
  });
  test("stops near a town are counted within 5 km", () => {
    expect(stopsNear([-99.13, -99.2, -100], [19.43, 19.43, 19.43], [-99.133, 19.433])).toBe(1);
  });
  test("Canada fixed passes", () => {
    expect(ids(regionFindings(five(good), TRANSIT), "FAIL")).toEqual([]);
  });
  test("a region with no towns in towns.json fails, so a new region gets its places named", () => {
    expect(ids(regionFindings([], []), "FAIL")).toEqual(["towns"]);
  });
});

describe("peers", () => {
  const others = ["A", "B", "C", "D", "E", "F"].map((n) => ({ region: `r${n}`, town: n, pop: 1e6, transitRatio: 5, cycleRatio: 8, driveRatio: 70 }));
  test("a city far below its peers in other regions stands out", () => {
    const mine = peerRows("ca", [town("Vancouver", 600_000, broken)]);
    expect(mine[0].transitRatio).toBeCloseTo(5.1 / 12.2);
    expect(ids(peerFindings("ca", mine, others), "WARN")).toEqual(["peer-transitRatio@Vancouver"]);
    expect(peerFindings("ca", peerRows("ca", [town("Vancouver", 600_000, good)]), others)).toEqual([]);
  });
  test("too few peers, or only its own region's, says nothing", () => {
    const mine = peerRows("ca", [town("Vancouver", 600_000, broken)]);
    expect(peerFindings("ca", mine, others.slice(0, 3))).toEqual([]);
    expect(peerFindings("ca", mine, others.map((o) => ({ ...o, region: "ca" })))).toEqual([]);
    expect(peerRows("ca", [town("Small", 100_000, good)])).toEqual([]);
  });
});

describe("accepting warnings", () => {
  const fs: Finding[] = [
    { id: "measure-varies@Berlin", level: "WARN", message: "flat" },
    { id: "measure-varies@Hamburg", level: "WARN", message: "flat" },
    { id: "transit-beats-walk@Lyon", level: "WARN", message: "w" },
    { id: "more-time@Lyon", level: "FAIL", message: "f" },
  ];
  test("a rule or one town's, with a reason; a FAIL can't be accepted", () => {
    const out = applyAccepted(fs, { "measure-varies": "GISD is one value per municipality", "more-time@Lyon": "no" });
    expect(out.filter((f) => f.accepted).map((f) => f.id)).toEqual(["measure-varies@Berlin", "measure-varies@Hamburg"]);
    expect(blocking(out).map((f) => f.id)).toEqual(["transit-beats-walk@Lyon", "more-time@Lyon"]);
    expect(blocking(applyAccepted(fs, { "transit-beats-walk@Lyon": "metro closed for works" })).map((f) => f.id)).toEqual(
      ["measure-varies@Berlin", "measure-varies@Hamburg", "more-time@Lyon"],
    );
  });
  test("transit-region is accepted only when every city it names short is", () => {
    const region: Finding[] = [
      { id: "transit-region", level: "FAIL", message: "1 of 2", short: ["Fort Wayne"] },
      { id: "transit-beats-walk@Fort Wayne", level: "WARN", message: "0.5x" },
    ];
    expect(blocking(applyAccepted(region, {})).map((f) => f.id)).toEqual(["transit-region", "transit-beats-walk@Fort Wayne"]);
    const ok = applyAccepted(region, { "transit-beats-walk@Fort Wayne": "Citilink's feed is current; little service" });
    expect(blocking(ok)).toEqual([]);
    expect(ok[0].accepted).toContain("Fort Wayne (Citilink's feed is current; little service)");
    // naming the FAIL itself isn't enough, nor accepting another city
    expect(blocking(applyAccepted(region, { "transit-region": "fine", "transit-beats-walk@Gary": "x" })).map((f) => f.id)).toContain("transit-region");
    // nor the rule for every town: each city is looked at
    expect(blocking(applyAccepted(region, { "transit-beats-walk": "all thin" })).map((f) => f.id)).toEqual(["transit-region"]);
  });

  test("an engine PR is blocked only by what's new: findings in the baseline are known", () => {
    const out = markKnown(fs, ["more-time@Lyon", "transit-beats-walk@Lyon"]);
    expect(blocking(out).map((f) => f.id)).toEqual(["measure-varies@Berlin", "measure-varies@Hamburg"]);
    expect(out.find((f) => f.id === "more-time@Lyon")!.known).toBe(true);
  });
  test("the sheet leads with what to fix and says what was accepted", () => {
    const r = {
      region: "de", version: "2026-12-09", measuredAt: "2026-12-09T00:00:00Z", modes: ["walk"], peers: [],
      towns: [town("Berlin", 3_500_000, { walk30: 12 })],
      findings: applyAccepted([...fs, { id: "x", level: "PASS" as const, message: "ok" }], { "measure-varies": "GISD is per municipality" }),
    };
    const md = sheet(r);
    expect(md).toMatch(/^# de 2026-12-09: 2 to fix/);
    expect(md.indexOf("FAIL")).toBeLessThan(md.indexOf("PASS"));
    expect(md).toContain("accepted: GISD is per municipality");
    expect(md).toContain("| Berlin | 3,500,000 | 12.0 |");
  });
});
