import { afterEach, describe, expect, test, vi } from "vitest";
import { REGIONS } from "../config";
import { inRing } from "../coords";
import { regionAt, searchElsewhere } from "./elsewhere";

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
