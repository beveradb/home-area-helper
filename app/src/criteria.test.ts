import type { RegionManifest } from "@homearea/engine";
import { describe, expect, test } from "vitest";
import { type AreaInfo } from "@homearea/engine";
import { inPolygon, nameAreas, relativeName, townsIn, type NearPlace } from "./areaNames";
import { activeCriteria, buildCriteria, chipText, getLevel, levelLabel, levelsFor, relaxed, scaleWords, withLevel } from "./criteria";
import { zonesCredit } from "./map/style";
import { noFilters, newTarget } from "./state/types";
import { areaChip, areaSize, clock, modesNotHere, homesIn, journeyText, listWords, modeLabel, neighbourhoodChip, t, targetChip, timetableNote } from "./words";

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
    expect(journeyText(a, [{ label: "Work" }, { label: "School" }])).toBe("from 9 min on foot to Work, from 20 min by car to School");
    expect(journeyText({ ...a, minutes: a.minutes.slice(0, 1) }, [{ label: "Work" }])).toBe("from 9 min on foot");
    expect(journeyText({ ...a, minutes: [] }, [])).toBe("");
  });
});

/** The wording the pipeline publishes for GB (pipeline/hah/zones/build.py): today's constants. */
const GB_LEVELS = [
  { value: 0, label: "Any", short: "Any" },
  { value: 4, label: "Avoid the worst 30%", short: "Top 70%" },
  { value: 6, label: "Better half", short: "Top half" },
  { value: 8, label: "Best 30%", short: "Top 30%" },
  { value: 10, label: "Best 10%", short: "Top 10%" },
];
const gbWords = (chip: string) => ({ chip, levels: GB_LEVELS, ends: ["Anywhere", "Only the best areas"] });

const US_HELP = "Ten Census survey measures of an area's economic circumstances, weighted equally.";
const us = {
  locale: "en-US",
  modes: { walk: { label: "Walk", enabled: true }, cycle: { label: "Cycle", enabled: true }, bus: { label: "Bus", enabled: false } },
  zones: {
    nations: { sc: { name: "South Carolina", zones: 3371 } },
    coverageNote: "Economic hardship is only measured inside South Carolina. Places over the state line are left out when you use it.",
    indicators: [
      {
        id: "overall",
        label: "Economic hardship",
        featured: true,
        nations: { sc: "homearea.info index" },
        words: {
          chip: "Hardship",
          help: US_HELP,
          levels: [
            { value: 0, label: "Any", short: "Any" },
            { value: 4, label: "Avoid the highest 30%", short: "Not top 30%" },
            { value: 6, label: "Lower half", short: "Lower half" },
            { value: 8, label: "Lowest 30%", short: "Lowest 30%" },
            { value: 10, label: "Lowest 10%", short: "Lowest 10%" },
          ],
          ends: ["Anywhere", "Only the lowest-hardship areas"],
          scale: ["Most hardship", "Least hardship"],
        },
      },
    ],
  },
  walkability: { step: 10 },
} as unknown as RegionManifest;

describe("criteria wording comes from the manifest", () => {
  test("a manifest without the new fields, and GB's published wording, both give today's criteria", () => {
    const old = buildCriteria(manifest);
    const published = buildCriteria({
      ...manifest,
      locale: "en-GB",
      zones: {
        ...manifest.zones,
        indicators: manifest.zones.indicators.map((i) => ({ ...i, featured: ["overall", "crime"].includes(i.id), words: gbWords(i.id === "overall" ? "Deprivation" : i.label) })),
      },
    } as RegionManifest);
    expect(published).toEqual(old);
    expect(old.find((c) => c.id === "overall")).toMatchObject({ chip: "Deprivation", ends: ["Anywhere", "Only the best areas"], levels: GB_LEVELS, scale: ["Worst", "Best"] });
    expect(old.find((c) => c.id === "overall")!.help).toBeUndefined();
    expect(scaleWords(manifest, "crime")).toEqual(["Worst", "Best"]);
  });

  test("a region's own indicator: label, levels, captions, help, chip name and coverage note", () => {
    const criteria = buildCriteria(us);
    expect(criteria.map((c) => [c.id, c.featured])).toEqual([["walkability", true], ["overall", true]]);
    const h = criteria[1];
    expect(h).toMatchObject({ label: "Economic hardship", chip: "Hardship", help: US_HELP, ends: ["Anywhere", "Only the lowest-hardship areas"], missingIn: [] });
    expect(h.coverageNote).toMatch(/only measured inside South Carolina/);
    expect(criteria[0].coverageNote).toBeUndefined(); // walkability has no border
    expect(h.levels.map((l) => l.label)).toEqual(["Any", "Avoid the highest 30%", "Lower half", "Lowest 30%", "Lowest 10%"]);
    expect(chipText(h, 6)).toBe("Hardship: lower half");
    expect(neighbourhoodChip({ walkability: 70, deprivation: { overall: 6 } }, criteria, "en-US")).toBe("Very walkable, Hardship: lower half");
    expect(zonesCredit(us)).toBe("homearea.info index"); // the map's corner credits this region's data
    expect(zonesCredit(manifest)).toBe("IoD2025 · WIMD 2025 · SIMD 2020v2 (OGL)");
    expect(scaleWords(us, "overall")).toEqual(["Most hardship", "Least hardship"]);
    // featured: false is respected even for an id the fallback list would feature
    const hidden = buildCriteria({ ...us, zones: { ...us.zones, indicators: [{ ...us.zones.indicators[0], featured: false }] } } as RegionManifest);
    expect(hidden[1].featured).toBe(false);
  });

  test("a caution comes from the indicator's words, only on that criterion", () => {
    const CAUTION = "This score counts disability and one-parent families among its measures. Use it to understand an area, not to rule people out.";
    const withCaution = { ...us, zones: { ...us.zones, indicators: [{ ...us.zones.indicators[0], words: { ...us.zones.indicators[0].words, caution: CAUTION } }] } } as RegionManifest;
    const criteria = buildCriteria(withCaution);
    expect(criteria[1].caution).toBe(CAUTION);
    expect(criteria[0].caution).toBeUndefined(); // walkability
    expect(buildCriteria(us)[1].caution).toBeUndefined(); // an index without one says nothing
  });

  test("values off the scale are worded in the indicator's own style, never “best” or “worst”", () => {
    const h = buildCriteria(us)[1];
    expect(levelLabel(h, 7)).toBe("Lowest 40%");
    expect(levelLabel(h, 9)).toBe("Lowest 20%");
    expect(levelLabel(h, 3)).toBe("Avoid the highest 20%");
    expect(levelLabel(h, 5)).toBe("Avoid the highest 40%");
    expect(levelsFor(h, 7).find((l) => l.value === 7)).toEqual({ value: 7, label: "Lowest 40%", short: "Lowest 40%" });
    expect(levelsFor(h, 3).find((l) => l.value === 3)).toEqual({ value: 3, label: "Avoid the highest 20%", short: "Not top 20%" });
    for (let v = 2; v <= 10; v++) expect(`${levelLabel(h, v)} ${levelsFor(h, v).map((l) => l.short).join(" ")} ${chipText(h, v)}`).not.toMatch(/best|worst/i);
    // wording with no percentages to copy still says something true
    const plain = { ...h, levels: [{ value: 0, label: "Any", short: "Any" }, { value: 6, label: "Lower half", short: "Lower half" }] };
    expect(levelLabel(plain, 8)).toBe("8 or more out of 10");
    expect(levelsFor(plain, 8).find((l) => l.value === 8)!.short).toBe("8+");
  });
});

describe("locale words", () => {
  test("British English is the default and is unchanged", () => {
    const gb = t(undefined);
    expect(gb).toBe(t("en-GB"));
    expect(gb.neighbourhood).toBe("neighbourhood");
    expect(gb.placePlaceholder).toBe("Address, place or postcode");
    expect(gb.areaPlaceholder).toBe("Town, address or postcode");
    expect(gb.noPlaces("Great Britain")).toMatch(/^Nothing in Great Britain matches that\. Try a postcode,/);
    expect(gb.currency).toBe("£");
    expect(modeLabel("cycle", manifest)).toBe("Cycle");
    expect(clock("09:00", undefined)).toBe("09:00");
    expect(modesNotHere({ modes: { bus: { label: "Bus", enabled: false } } } as unknown as RegionManifest)).toBe("Bus, coach and train journeys aren’t available here yet.");
    expect(neighbourhoodChip(noFilters(), [])).toBe("Any neighbourhood");
  });

  test("American English: neighborhood, bike, ZIP code, dollars", () => {
    const w = t("en-US");
    expect(w.neighbourhood).toBe("neighborhood");
    expect(w.placePlaceholder).toBe("Address, place or ZIP code");
    expect(w.areaPlaceholder).toBe("Town, address or ZIP code");
    expect(w.noPlaces("South Carolina")).toMatch(/^Nothing in South Carolina matches that\. Try a ZIP code,/);
    expect(w.currency).toBe("$");
    expect(w.colour).toBe("color");
    expect(modeLabel("cycle", us)).toBe("Bike"); // not the manifest's GB-flavoured "Cycle"
    expect(modeLabel("walk", us)).toBe("Walk");
    expect(clock("09:00", "en-US")).toBe("9 am");
    expect(clock("08:30", "en-US")).toBe("8:30 am");
    expect(modesNotHere(us)).toBe("Bus and train journeys aren’t available here yet.");
    expect(neighbourhoodChip(noFilters(), [], "en-US")).toBe("Any neighborhood");
    expect(targetChip(newTarget({ label: "College of Charleston", modes: { cycle: 20 } }), us)).toBe("20 min bike ride to College of Charleston");
    expect(targetChip(newTarget({ label: "Work", modes: { walk: 15, cycle: 20 } }), us)).toBe("15 min walk or 20 min bike ride to Work");
    const a: AreaInfo = { index: 0, areaKm2: 1, centre: [0, 0], minutes: [{ target: 0, mode: "cycle", minutes: 9 }] };
    expect(journeyText(a, [{ label: "Work" }])).toBe("from 9 min by bike");
  });

  test("a search radius is stored in miles and said in the region's units", () => {
    const a = { kind: "circle" as const, label: "Leeds", at: [-1.5, 53.8] as [number, number], miles: 3 };
    expect(areaChip(a, true)).toBe("Within 3 miles of Leeds");
    expect(areaChip({ ...a, miles: 1 }, true)).toBe("Within 1 mile of Leeds");
    expect(areaChip(a, false)).toBe("Within 4.8 km of Leeds");
    expect(areaChip({ ...a, miles: 25 }, false)).toBe("Within 40 km of Leeds");
    expect(areaChip({ ...a, label: "" }, false)).toBe("Within 4.8 km of a place");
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

  test("a huge area that takes in several towns is named after what it surrounds, and lists its towns", () => {
    // a big square round Peterborough with two more towns in it, the middle of the city ruled out
    const big = [[[-0.6, 52.3], [0.1, 52.3], [0.1, 52.8], [-0.6, 52.8], [-0.6, 52.3]], [[-0.26, 52.56], [-0.23, 52.56], [-0.23, 52.58], [-0.26, 52.58], [-0.26, 52.56]]];
    const towns: NearPlace[] = [...places, ["Huntingdon", "town", -0.18, 52.33, 25000], ["Stamford", "town", -0.48, 52.65, 20000], ["Oundle", "town", -0.47, 52.48, 5000], ["Whittlesey", "town", -0.13, 52.56, 16000]];
    const station = { label: "Peterborough station", at: [-0.25, 52.575] as [number, number] };
    const huge = area(0, [-0.25, 52.55], 3000);
    const names = nameAreas([huge], [big], towns, station);
    // the city's own point is in the ruled-out middle, but the area surrounds it
    expect(names[0]).toBe("Around Peterborough");
    expect(townsIn([huge], [big], towns, names)[0]).toEqual(["Huntingdon", "Stamford", "Whittlesey"]);
    // a place just outside the outer edge (a bay cuts in) but near the area's middle: still round it
    expect(nameAreas([huge], [big], towns, { label: "Thorney", at: [0.12, 52.62] })[0]).toBe("Around Thorney");
    // not round the search's place: round its biggest town
    expect(nameAreas([huge], [big], towns, { label: "Far away", at: [1.5, 53] })[0]).toBe("Around Huntingdon");
    // the same shape, small: named as before, and no list
    const small = area(0, [-0.25, 52.55], 40);
    expect(nameAreas([small], [big], towns, station)[0]).toBe("Huntingdon");
    expect(townsIn([small], [big], towns, nameAreas([small], [big], towns, station))).toEqual({});
  });

  test("a big area goes by the city people know, not a borough or a district of it", () => {
    const london: NearPlace[] = [["London", "city", -0.1277, 51.5074, 8900000], ["Greenwich", "town", -0.0098, 51.4779, 290000], ["Ilford", "town", 0.0762, 51.5588, 168000], ["Bow", "suburb", -0.02, 51.53, 30000]];
    const whole = [[[-0.3, 51.35], [0.2, 51.35], [0.2, 51.65], [-0.3, 51.65], [-0.3, 51.35]]];
    const wharf = { label: "Canary Wharf", at: [-0.0195, 51.5049] as [number, number] };
    expect(nameAreas([area(0, [-0.02, 51.5], 400)], [whole], london, wharf)[0]).toBe("Around London");
    // Paris's own point is in the river: a district mustn't name 234 km² round it
    const paris: NearPlace[] = [["Paris", "city", 2.3484, 48.8535, 2133111], ["15e Arrondissement", "suburb", 2.2928, 48.8411, 227746]];
    const seine = [[[2.2, 48.8], [2.45, 48.8], [2.45, 48.92], [2.2, 48.92], [2.2, 48.8]], [[2.345, 48.852], [2.351, 48.852], [2.351, 48.855], [2.345, 48.855], [2.345, 48.852]]];
    expect(nameAreas([area(0, [2.33, 48.86], 234)], [seine], paris, null)[0]).toBe("Around Paris");
    expect(nameAreas([area(0, [2.33, 48.86], 8)], [seine], paris, null)[0]).toBe("15e Arrondissement");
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

describe("public transport words", () => {
  const base = { locale: "en-GB", arriveBy: "09:00", modes: { bus: { label: "Bus", enabled: true }, train: { label: "Train, metro & tram", enabled: true }, coach: { label: "Coach", enabled: false } } };
  const withTransit = { ...base, transit: { date: "2026-12-15" } } as unknown as RegionManifest;
  test("a region with timetables names its own vehicles and has nothing 'coming'", () => {
    expect(modeLabel("train", withTransit)).toBe("Train, metro & tram");
    expect(modesNotHere(withTransit)).toBeNull();
    expect(modeLabel("train", base as unknown as RegionManifest)).toBe("Train, Tube & tram"); // no timetables: the locale's words
  });
  test("the timetable's day is said once a public transport mode is chosen", () => {
    expect(timetableNote(withTransit, { walk: 20 })).toBeNull();
    expect(timetableNote(withTransit, { bus: 30 })).toBe("Public transport times follow the timetable for Tuesday 15 December: the quickest journey that gets in between 08:30 and 09:00, with the walks and any wait for a connection. Waiting after you arrive isn’t counted.");
    // the timetables start at 07:00: a limit long enough to set off before then finds only later arrivals
    const timed = { ...withTransit, transit: { date: "2026-12-15", windowStartS: 25200, windowS: 7200 } } as unknown as RegionManifest;
    expect(timetableNote(timed, { bus: 90 })).not.toContain("07:00");
    expect(timetableNote(timed, { bus: 30, train: 100 })).toMatch(/isn’t counted\. Only journeys setting off after 07:00 are included\.$/);
    expect(timetableNote({ ...timed, locale: "en-US" } as unknown as RegionManifest, { train: 120 })).toMatch(/Only trips setting off after 7 am are included\.$/);
    const us = { ...withTransit, locale: "en-US" } as unknown as RegionManifest;
    expect(timetableNote(us, { transit: 45 })).toMatch(/^Transit times follow the schedule for Tuesday, December 15: the quickest trip that gets in between 8:30 am and 9 am,/);
    expect(timetableNote(base as unknown as RegionManifest, { bus: 30 })).toBeNull();
  });
  test("journeys by public transport, in each region's words", () => {
    const a = { minutes: [{ mode: "transit", minutes: 21, target: 0 }] } as unknown as AreaInfo;
    expect(journeyText(a, [{ label: "Work" }])).toBe("from 21 min by public transport");
    expect(journeyText(a, [{ label: "Work" }], "en-US")).toBe("from 21 min by transit");
  });
});

test("lists in words", () => {
  expect([listWords([]), listWords(["Lisburn"]), listWords(["Lisburn", "Bangor"]), listWords(["Lisburn", "Bangor", "Holywood"])]).toEqual(["", "Lisburn", "Lisburn and Bangor", "Lisburn, Bangor and Holywood"]);
});

test("a lost connection is said in our words, whichever browser's it was", async () => {
  const { searchError } = await import("./words");
  for (const raw of ["Failed to fetch", "TypeError: Load failed", "NetworkError when attempting to fetch resource.", "HTTP 503"]) expect(searchError(raw)).toMatch(/Check your connection, then try again/);
  expect(searchError("No roads near that pin.")).toBe("No roads near that pin.");
});
