import { afterEach, describe, expect, test, vi } from "vitest";
import { REGIONS } from "../config";
import { inRing } from "../coords";
import { askRounds, namedRegions, regionAt, searchElsewhere } from "./elsewhere";

const regions = [
  { id: "gb", name: "Great Britain", version: "v1", path: "gb/v1", bbox: [-8.7, 49.8, 1.8, 60.9] as [number, number, number, number] },
  { id: "us-sc", name: "South Carolina", version: "v1", path: "us-sc/v1", bbox: [-83.9, 31.6, -78, 35.7] as [number, number, number, number] },
];

afterEach(() => vi.unstubAllGlobals());

describe("other regions", () => {
  test("the region whose box holds a point, never the current one", () => {
    expect(regionAt(regions, [-0.12, 51.5], "us-sc")?.id).toBe("gb");
    expect(regionAt(regions, [-0.12, 51.5], "gb")).toBeUndefined();
    expect(regionAt(regions, [-74, 40.7], "gb")).toBeUndefined();
  });

  // The real boxes, and North Carolina's clip ring (pipeline/hah/regions/us_nc.py).
  const NC_RING: [number, number][] = [
    [-82.2, 37.05], [-75.2, 37.05], [-75.2, 35.0], [-76.2, 34.2], [-77.6, 33.4], [-79.0, 33.4], [-80.0, 34.3], [-81.3, 34.35],
    [-82.6, 34.6], [-83.3, 34.5], [-84.9, 34.5], [-84.9, 35.5], [-84.2, 36.0], [-83.2, 36.6], [-82.2, 37.05],
  ];
  const nc = { id: "us-nc", name: "North Carolina", version: "v1", path: "us-nc/v1", bbox: [-84.9, 33.4, -75.2, 37.05] as [number, number, number, number], area: NC_RING };
  const orders = [[...regions, nc], [regions[0], nc, regions[1]], [nc, regions[1], regions[0]]];
  const SC: Record<string, [number, number]> = {
    Greenville: [-82.394, 34.8526], Spartanburg: [-81.932, 34.9496], Anderson: [-82.6501, 34.5034], "Rock Hill": [-81.0251, 34.9249],
    "Fort Mill": [-80.9451, 35.0074], Columbia: [-81.0348, 34.0007], Charleston: [-79.9311, 32.7765], "Myrtle Beach": [-78.8867, 33.6891],
    "Hilton Head": [-80.7526, 32.2163],
  };
  const NC: Record<string, [number, number]> = {
    Charlotte: [-80.8431, 35.2271], Gastonia: [-81.1873, 35.2621], Asheville: [-82.5515, 35.5951], Raleigh: [-78.6382, 35.7796],
    Wilmington: [-77.9447, 34.2257], "Kitty Hawk": [-75.7057, 36.0646], Murphy: [-84.0341, 35.0876],
  };

  test.each(Object.entries(SC))("%s is South Carolina's, though North Carolina's box and ring may hold it too", (_, at) => {
    for (const three of orders) expect(regionAt(three, at, "gb")?.id).toBe("us-sc");
  });

  test.each(Object.entries(NC))("%s is North Carolina's, though South Carolina's box may hold it too", (_, at) => {
    for (const three of orders) expect(regionAt(three, at, "gb")?.id).toBe("us-nc");
  });

  test("a neighbouring state's town goes to the region whose data reaches it", () => {
    for (const three of orders) {
      expect(regionAt(three, [-81.9748, 33.4735], "gb")?.id).toBe("us-sc"); // Augusta GA: in North Carolina's box, outside its ring
      expect(regionAt(three, [-81.0998, 32.0809], "gb")?.id).toBe("us-sc"); // Savannah GA
      expect(regionAt(three, [-83.9207, 35.9606], "gb")?.id).toBe("us-nc"); // Knoxville TN
      expect(regionAt(three, [-76.2859, 36.8508], "gb")?.id).toBe("us-nc"); // Norfolk VA
      expect(regionAt(three, [-84.388, 33.749], "gb")).toBeUndefined(); // Atlanta: in North Carolina's box only, and outside its ring
      expect(regionAt(three, [-0.12, 51.5], "us-nc")?.id).toBe("gb"); // London: a region with no outline, by its box
    }
  });

  test("never the current region, and a home outline is asked before any box", () => {
    for (const three of orders) {
      expect(regionAt(three, SC.Greenville, "us-sc")?.id).toBe("us-nc"); // North Carolina's ring reaches Greenville
      expect(regionAt(three, NC.Charlotte, "us-nc")?.id).toBe("us-sc");
      expect(regionAt(three, SC.Columbia, "us-nc")?.id).toBe("us-sc");
      expect(regionAt(three, SC.Columbia, "us-sc")).toBeUndefined(); // outside North Carolina's ring
    }
  });

  test("a regions list without areas (published before 2026-12-04) falls back to the boxes", () => {
    const old = { ...nc, area: undefined };
    // home outlines still decide the Carolinas
    expect(regionAt([...regions, old], SC.Greenville, "gb")?.id).toBe("us-sc");
    expect(regionAt([...regions, old], NC.Charlotte, "gb")?.id).toBe("us-nc");
    // outside both states, the box is all there is: Atlanta is in North Carolina's
    expect(regionAt([...regions, old], [-84.388, 33.749], "gb")?.id).toBe("us-nc");
  });

  test("the home outlines hold their own state's corners and not the other's", () => {
    // the outlines overlap in a sliver along the line (about a kilometre each side)
    const inHome = (id: string, at: [number, number]) => inRing(at, REGIONS[id].home!);
    for (const at of Object.values(SC)) expect([inHome("us-sc", at), inHome("us-nc", at)]).toEqual([true, false]);
    for (const at of Object.values(NC)) expect([inHome("us-sc", at), inHome("us-nc", at)]).toEqual([false, true]);
    expect(REGIONS.gb.home).toBeUndefined();
  });

  test("each other region is searched with its own manifest, once; a failing one is skipped", async () => {
    const calls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) => {
        calls.push(url);
        const body: Record<string, unknown> = {
          "/gb/v1/manifest.json": { geocode: { postcodes: "", names: "", postcode: "uk" }, bbox: regions[0].bbox, defaultView: { center: [-2, 54], zoom: 5 } },
          "/gb/v1/geocode/names/wa.json": [["Edinburgh Waverley", "station", -3.19, 55.952, 30000, "Edinburgh"]],
        };
        const key = Object.keys(body).find((k) => url.endsWith(k));
        return { ok: !!key, status: key ? 200 : 404, json: async () => (key ? body[key] : null) } as Response;
      }),
    );
    const found = await searchElsewhere(regions, "us-sc", "waverley");
    expect(found).toHaveLength(1);
    expect(found[0].region.id).toBe("gb");
    expect(found[0].results[0]).toMatchObject({ label: "Edinburgh Waverley", kind: "station" });
    await searchElsewhere(regions, "us-sc", "waverley");
    expect(calls.filter((c) => c.endsWith("manifest.json"))).toHaveLength(1); // the manifest is fetched once
    expect(await searchElsewhere(regions, "us-sc", "nowhere at all")).toEqual([]);
  });
});

describe("which other regions are asked, with every US state published", () => {
  const box = (w: number, s: number): [number, number, number, number] => [w, s, w + 4, s + 3];
  const state = (id: string, name: string, w: number, s: number) => ({ id, name, version: "v1", path: `${id}/v1`, bbox: box(w, s) });
  // 30 made-up states in a row from west to east, and three real names among them
  const row = Array.from({ length: 30 }, (_, i) => state(`us-${String.fromCharCode(97 + Math.floor(i / 26))}${String.fromCharCode(97 + (i % 26))}`, `State ${i}`, -120 + i * 1.5, 35));
  const many = [
    { id: "gb", name: "Great Britain", version: "v1", path: "gb/v1", bbox: [-8.7, 49.8, 1.8, 60.9] as [number, number, number, number] },
    { id: "nl", name: "Netherlands", version: "v1", path: "nl/v1", bbox: [3.2, 50.7, 7.3, 53.7] as [number, number, number, number] },
    ...row,
    state("us-sc", "South Carolina", -83, 32),
    state("us-in", "Indiana", -88, 38),
    state("us-or", "Oregon", -124, 42),
    state("us-va", "Virginia", -83, 36.5),
    state("us-wv", "West Virginia", -82, 37.5),
  ];

  test("a state named in the query is asked first, alone", () => {
    const ids = (q: string) => namedRegions(many, q).map((r) => r.id);
    expect(ids("University of South Carolina")).toEqual(["us-sc"]);
    expect(ids("1600 Main St, Columbia, SC 29201")).toEqual(["us-sc"]);
    expect(ids("main st, columbia, sc")).toEqual(["us-sc"]);
    expect(ids("Main St, Columbia, SC.")).toEqual(["us-sc"]);
    expect(ids("West Virginia University")).toEqual(["us-va", "us-wv"]);
    // two letters that are also words name nothing unless written as a state
    expect(ids("a flat in or near the centre")).toEqual([]);
    expect(ids("Portland, OR")).toEqual(["us-or"]);
    expect(askRounds(many, "gb", "University of South Carolina")[0].map((r) => r.id)).toEqual(["us-sc"]);
  });

  test("otherwise other countries first, then this country's regions from the nearest out, in three rounds of eight", () => {
    const rounds = askRounds(many, "us-sc", "waverley");
    expect(rounds.map((r) => r.length)).toEqual([8, 8, 8]);
    expect(rounds[0].slice(0, 2).map((r) => r.id)).toEqual(["gb", "nl"]);
    // South Carolina's nearest neighbours here are Virginia and West Virginia
    expect(rounds[0].map((r) => r.id)).toContain("us-va");
    expect(rounds.flat().some((r) => r.id === "us-sc")).toBe(false);
    // from Great Britain: the Netherlands and one state lead, never 37 states at once
    const fromGb = askRounds(many, "gb", "waverley");
    expect(fromGb[0][0].id).toBe("nl");
    expect(fromGb.flat()).toHaveLength(24);
  });

  test("a few regions are all asked in one round, as before", () => {
    expect(askRounds(regions, "us-sc", "waverley").map((r) => r.map((x) => x.id))).toEqual([["gb"]]);
  });

  test("it stops asking once the answer is no longer wanted", async () => {
    const fetched = vi.fn(async () => ({ ok: false, status: 404, json: async () => null }) as Response);
    vi.stubGlobal("fetch", fetched);
    expect(await searchElsewhere(many, "gb", "zzzz", 3, () => false)).toEqual([]);
    expect(fetched).not.toHaveBeenCalled();
  });
});

test("a big city named in the query says which country to ask first", async () => {
  const { regionsOfCities, askRounds } = await import("./elsewhere");
  expect(await regionsOfCities("Eiffel Tower, Paris")).toEqual(["fr"]);
  expect(await regionsOfCities("Marienplatz München")).toEqual([]); // GeoNames' English names only
  expect((await regionsOfCities("Alexanderplatz, Berlin"))[0]).toBe("de");
  const r = (id: string, name: string) => ({ id, name, bbox: [0, 0, 1, 1] }) as never;
  expect(askRounds([r("gb", "Great Britain"), r("nz", "New Zealand"), r("fr", "France")], "gb", "Eiffel Tower, Paris", ["fr"])[0].map((x: { id: string }) => x.id)).toEqual(["fr"]);
});
