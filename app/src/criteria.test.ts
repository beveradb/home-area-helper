import type { RegionManifest } from "@homearea/engine";
import { describe, expect, test } from "vitest";
import { type AreaInfo } from "@homearea/engine";
import { inPolygon, nameAreas, relativeName, type NearPlace } from "./areaNames";
import { activeCriteria, buildCriteria, chipText, getLevel, levelLabel, levelsFor, relaxed, withLevel } from "./criteria";
import { noFilters, newTarget } from "./state/types";
import { areaChip, areaSize, homesIn, journeyText, neighbourhoodChip, targetChip } from "./words";

const manifest = {
  zones: {
    nations: { eng: { name: "England", zones: 1 }, wal: { name: "Wales", zones: 1 } },
    indicators: [
      { id: "overall", label: "Overall deprivation", nations: { eng: "IMD", wal: "WIMD" } },
      { id: "crime", label: "Crime", nations: { eng: "Crime" } },
      { id: "flood", label: "Flood risk", nations: { eng: "x", wal: "y" } },
    ],
  },
  walkability: { step: 10 },
} as unknown as RegionManifest;

describe("criteria registry", () => {
  const criteria = buildCriteria(manifest);
  const by = (id: string) => criteria.find((c) => c.id === id)!;

  test("is built from the manifest: an indicator the app has never heard of just appears", () => {
    expect(criteria.map((c) => c.id)).toEqual(["walkability", "overall", "crime", "flood"]);
    expect(criteria.filter((c) => c.featured).map((c) => c.id)).toEqual(["walkability", "overall", "crime"]);
    expect(by("crime").missingIn).toEqual(["Wales"]);
    expect(buildCriteria({ ...manifest, walkability: undefined } as RegionManifest)[0].id).toBe("overall");
  });

  test("levels read and write the stored filters; decile 1 means off", () => {
    let f = withLevel(noFilters(), by("walkability"), 70);
    f = withLevel(f, by("flood"), 8);
    expect(f).toEqual({ walkability: 70, deprivation: { flood: 8 } });
    expect(getLevel(f, by("flood"))).toBe(8);
    expect(getLevel({ walkability: 0, deprivation: { crime: 1 } }, by("crime"))).toBe(0);
    expect(activeCriteria(f, criteria).map((x) => x.criterion.id)).toEqual(["walkability", "flood"]);
  });

  test("words for offered and off-scale values", () => {
    expect(levelLabel(by("overall"), 6)).toBe("Better half");
    expect(levelLabel(by("overall"), 7)).toBe("Best 40%");
    expect(levelLabel(by("overall"), 3)).toBe("Avoid the worst 20%");
    expect(levelLabel(by("walkability"), 80)).toBe("Walkability 80+");
    expect(levelsFor(by("walkability"), 80).map((l) => l.value)).toEqual([0, 50, 70, 80, 90]);
    expect(levelsFor(by("walkability"), 70)).toHaveLength(4);
    expect(levelsFor(by("overall"), 7).find((l) => l.value === 7)).toMatchObject({ label: "Best 40%", short: "Top 40%" });
    expect(chipText(by("overall"), 6)).toBe("Deprivation: better half");
    expect(chipText(by("crime"), 10)).toBe("Crime: best 10%");
  });

  test("relaxing steps down the offered levels to off", () => {
    expect(relaxed(by("crime"), 10)).toBe(8);
    expect(relaxed(by("crime"), 7)).toBe(6);
    expect(relaxed(by("crime"), 4)).toBe(0);
    expect(relaxed(by("walkability"), 50)).toBe(0);
  });

  test("chips and card phrases", () => {
    expect(neighbourhoodChip(noFilters(), criteria)).toBe("Any neighbourhood");
    expect(targetChip(newTarget({ label: "Leeds station", modes: { cycle: 30, walk: 0, drive: 45 } }))).toBe("30 min cycle or 45 min drive to Leeds station");
    expect(targetChip(newTarget({ label: "Dropped pin" }))).toBe("Dropped pin");
    const noBus = { modes: { walk: { enabled: true }, bus: { enabled: false } } } as unknown as RegionManifest;
    expect(targetChip(newTarget({ label: "Work", modes: { walk: 20, bus: 20 } }), noBus)).toBe("20 min walk to Work");
    expect(areaChip({ kind: "bbox", label: "the map view", bbox: [0, 0, 1, 1] }, true)).toBe("In the map area");
    expect(areaSize(2.59, true)).toBe("1.0 sq miles");
    expect(areaSize(40, false)).toBe("40 km²");
    expect(homesIn("Headingley")).toBe("Homes in Headingley");
    expect(homesIn("2 miles north of Leeds")).toBe("Homes 2 miles north of Leeds");
    expect(homesIn("Around Leeds")).toBe("Homes around Leeds");
    const a: AreaInfo = { index: 0, areaKm2: 1, centre: [0, 0], minutes: [{ target: 0, mode: "walk", minutes: 9 }, { target: 1, mode: "drive", minutes: 20 }] };
    expect(journeyText(a, [{ label: "Work" }, { label: "School" }])).toBe("9 min on foot to Work, 20 min by car to School");
    expect(journeyText({ ...a, minutes: a.minutes.slice(0, 1) }, [{ label: "Work" }])).toBe("from 9 min on foot");
    expect(journeyText({ ...a, minutes: [] }, [])).toBe("");
  });
});

describe("area names", () => {
  const sq = (x: number, y: number, d = 0.02) => [[[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]];
  const area = (index: number, centre: [number, number], areaKm2 = 1): AreaInfo => ({ index, areaKm2, centre, minutes: [] });
  const places: NearPlace[] = [
    ["Peterborough", "city", -0.2427, 52.5726, 183600],
    ["Woodston", "suburb", -0.2571, 52.5635, 5000],
    ["New Fletton", "suburb", -0.2456, 52.5638, 5000],
    ["Yaxley", "village", -0.26, 52.51, 1000],
  ];

  test("a town inside names the area alone; otherwise the two leading places do", () => {
    const polys = [sq(-0.25, 52.565), sq(-0.262, 52.55)];
    const names = nameAreas([area(0, [-0.24, 52.575]), area(1, [-0.252, 52.56])], polys, places, null);
    expect(names[0]).toBe("Peterborough");
    expect(names[1]).toBe("Woodston & New Fletton");
  });

  test("nothing inside: the nearest place within reach, else its position, else a number", () => {
    const polys = [sq(-0.27, 52.515, 0.005), sq(0.5, 53, 0.005)];
    const origin = { label: "Peterborough station", at: [-0.25, 52.575] as [number, number] };
    expect(nameAreas([area(0, [-0.2675, 52.5175])], polys, places, origin)[0]).toBe("Near Yaxley");
    expect(nameAreas([area(1, [0.5025, 53.0025])], polys, places, origin)[1]).toMatch(/^\d+ miles north-east of Peterborough station$/);
    expect(nameAreas([area(1, [0.5025, 53.0025])], polys, places, null)[1]).toBe("Area 1");
    expect(nameAreas([area(0, [-0.2675, 52.5175])], polys, null, origin)[0]).toMatch(/miles south of Peterborough station/);
  });

  test("repeats are numbered, and holes don't count as inside", () => {
    const polys = [sq(-0.27, 52.515, 0.005), sq(-0.262, 52.512, 0.005)];
    const names = nameAreas([area(0, [-0.2675, 52.5175]), area(1, [-0.2595, 52.5145])], polys, places, null);
    expect(names).toEqual({ 0: "Near Yaxley", 1: "Near Yaxley (2)" });
    const holed = [...sq(0, 0, 1), [[0.4, 0.4], [0.6, 0.4], [0.6, 0.6], [0.4, 0.6], [0.4, 0.4]]];
    expect(inPolygon([0.5, 0.5], holed)).toBe(false);
    expect(inPolygon([0.2, 0.2], holed)).toBe(true);
  });

  test("positions read naturally, in miles or km", () => {
    const o = { label: "the pin", at: [0, 52] as [number, number] };
    expect(relativeName([0.001, 52.001], o, true)).toBe("Around the pin");
    expect(relativeName([0, 52.0145], o, true)).toBe("1 mile north of the pin");
    expect(relativeName([-0.3, 52], o, false)).toMatch(/^\d+ km west of the pin$/);
  });
});
