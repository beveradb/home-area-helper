import { describe, expect, test, vi } from "vitest";
import { findPostcode, Geocoder, normalise } from "./geocode";

const files: Record<string, unknown> = {
  "geocode/pc/PE1.json": { PE11QL: [-0.25, 52.575], PE11AA: [-0.24, 52.57] },
  "geocode/names/pe.json": [
    ["Peterborough", "city", -0.24, 52.57, 215700, ""],
    ["Peterborough", "station", -0.25, 52.575, 30000, "Peterborough"],
  ],
  "geocode/names/ed.json": [["Edinburgh Waverley", "station", -3.19, 55.952, 30000, "Edinburgh"]],
  "geocode/names/wa.json": [["Edinburgh Waverley", "station", -3.19, 55.952, 30000, "Edinburgh"]],
};

const fakeFetch = vi.fn(async (url: string) => {
  const path = String(url).replace("https://data.test/gb/", "");
  const body = files[path];
  return { ok: body !== undefined, json: async () => body } as Response;
}) as unknown as typeof fetch;

const geo = () => new Geocoder("https://data.test/gb", fakeFetch);

test("normalise and postcode detection", () => {
  expect(normalise("Café-Nero, St. Albans")).toBe("cafe nero st albans");
  expect(findPostcode("Peterborough railway station, pe1 1ql")).toEqual({ outward: "PE1", full: "PE11QL" });
  expect(findPostcode("Leeds")).toBeNull();
});

describe("Geocoder", () => {
  test("full postcode, outward district and names", async () => {
    const g = geo();
    expect((await g.search("PE1 1QL"))[0]).toMatchObject({ kind: "postcode", at: [-0.25, 52.575] });
    expect((await g.search("pe1"))[0]).toMatchObject({ kind: "postcode", detail: "Postcode district" });
    const names = await g.search("peter");
    expect(names.map((n) => n.kind)).toEqual(["city", "station"]);
  });

  test("word-prefix search finds a station by its second word", async () => {
    const r = await geo().search("waverley");
    expect(r[0]).toMatchObject({ label: "Edinburgh Waverley", detail: "Station, near Edinburgh" });
  });

  test("resolve prefers an embedded postcode, then falls back to name parts", async () => {
    const g = geo();
    expect(await g.resolve("Peterborough railway station, PE1 1QL")).toMatchObject({ at: [-0.25, 52.575] });
    expect(await g.resolve("Edinburgh Waverley station")).toMatchObject({ at: [-3.19, 55.952] }); // 'station' is a hint
    expect((await g.search("peterborough station"))[0].kind).toBe("station"); // hint ranks stations first
    expect(await g.resolve("Somewhere, Edinburgh Waverley")).toMatchObject({ at: [-3.19, 55.952] });
  });
});

describe("US ZIP codes", () => {
  const zipFiles: Record<string, unknown> = {
    "geocode/pc/294.json": { "29401": [-79.932, 32.77718], "29403": [-79.94543, 32.80339] },
    "geocode/names/ch.json": [["Charleston", "city", -79.94, 32.78, 150000, ""]],
    "geocode/names/ha.json": [["Harleston Village", "neighbourhood", -79.94, 32.78, 100, "Charleston"]],
  };
  const calls: string[] = [];
  const zipFetch = (async (url: string) => {
    const path = String(url).replace("https://data.test/us-sc/", "");
    calls.push(path);
    const body = zipFiles[path];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  const zip = () => new Geocoder("https://data.test/us-sc", zipFetch, { postcode: "us-zip", locale: "en-US" });

  test("a five-digit ZIP is found in the shard named by its first three digits", async () => {
    const r = await zip().search("29401");
    expect(r).toEqual([{ label: "29401", detail: "ZIP code", kind: "postcode", at: [-79.932, 32.77718] }]);
    expect(calls).toContain("geocode/pc/294.json");
    expect((await zip().search(" 29403 "))[0]).toMatchObject({ label: "29403", at: [-79.94543, 32.80339] });
    expect((await zip().search("29403-1234"))[0]).toMatchObject({ label: "29403" }); // ZIP+4 reads as its ZIP
    expect(await zip().search("29499")).toEqual([]); // no such ZIP in the shard
    expect(await zip().search("99999")).toEqual([]); // no such shard
  });

  test("short digit strings don't throw and show place matches only", async () => {
    const g = zip();
    await expect(g.search("29")).resolves.toEqual([]);
    await expect(g.search("294")).resolves.toEqual([]);
    await expect(g.search("2940")).resolves.toEqual([]);
    expect((await g.search("charl")).map((p) => p.label)).toEqual(["Charleston"]);
  });

  test("UK postcode patterns are not read in a ZIP region, and kinds use the region's spelling", async () => {
    const g = zip();
    calls.length = 0;
    await g.search("PE1 1QL");
    expect(calls.some((c) => c.startsWith("geocode/pc/"))).toBe(false);
    expect((await g.search("harleston"))[0].detail).toBe("Neighborhood, near Charleston");
  });

  test("resolve reads a ZIP inside free text", async () => {
    expect(await zip().resolve("Somewhere, Charleston, SC 29401")).toMatchObject({ detail: "ZIP code", at: [-79.932, 32.77718] });
    expect(await zip().resolve("Charleston")).toMatchObject({ at: [-79.94, 32.78] });
  });

  test("a UK region is unchanged: five digits are not a postcode", async () => {
    const r = await geo().search("29401");
    expect(r).toEqual([]);
  });
});
