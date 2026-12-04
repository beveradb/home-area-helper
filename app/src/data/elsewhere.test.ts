import { afterEach, describe, expect, test, vi } from "vitest";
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

  test("where neighbouring states' boxes overlap, the one the point is deepest inside", () => {
    const nc = { id: "us-nc", name: "North Carolina", version: "v1", path: "us-nc/v1", bbox: [-84.9, 33.4, -75.2, 37.05] as [number, number, number, number] };
    for (const three of [[...regions, nc], [regions[0], nc, regions[1]]]) {
      expect(regionAt(three, [-80.843, 35.227], "gb")?.id).toBe("us-nc"); // Charlotte
      expect(regionAt(three, [-82.554, 35.595], "gb")?.id).toBe("us-nc"); // Asheville
      expect(regionAt(three, [-78.638, 35.78], "gb")?.id).toBe("us-nc"); // Raleigh: only in North Carolina's box
      expect(regionAt(three, [-81.035, 34.0], "gb")?.id).toBe("us-sc"); // Columbia
      expect(regionAt(three, [-79.931, 32.776], "gb")?.id).toBe("us-sc"); // Charleston: only in South Carolina's
      expect(regionAt(three, [-80.843, 35.227], "us-nc")?.id).toBe("us-sc"); // never the current one
    }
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
