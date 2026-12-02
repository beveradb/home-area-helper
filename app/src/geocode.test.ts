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

describe("named things and addresses (the find index)", () => {
  const welsh = ["John R. Welsh Humanities Building", "University building", -81.02447, 33.99882, 150, "1620 College Street, Columbia"];
  const zoo = ["Riverbanks Zoo", "Zoo", -81.07364, 34.00934, 2000, "500 Wildlife Parkway, West Columbia"];
  const near = ["Starbucks", "Cafe", -81.02486, 33.99904, 50, "Columbia"];
  const far = ["Starbucks", "Cafe", -79.93, 32.78, 50, "Charleston"];
  const files: Record<string, unknown> = {
    "geocode/find/keys/w.json": { wel: 1, wil: 1 },
    "geocode/find/keys/h.json": { hum: 1 },
    "geocode/find/keys/r.json": { riv: 1 },
    "geocode/find/keys/s.json": { sta: -1, star: 2 },
    "geocode/find/keys/c.json": { col: 4 },
    "geocode/find/wel.json": [welsh],
    "geocode/find/hum.json": [welsh],
    "geocode/find/riv.json": [zoo],
    "geocode/find/star.json": [far, near],
    "geocode/find/col.json": [zoo, welsh, near, far],
    "geocode/addr/keys/c.json": { col: 1 },
    "geocode/addr/keys/m.json": { mai: 2 },
    "geocode/addr/keys/j.json": { joa: 1 },
    "geocode/addr/joa.json": [
      // no numbers mapped in OSM: where the street is, then the Census ranges for each side of two blocks
      ["Joan Street", "Columbia, 29203", [["", -81.0445, 34.0447]], [
        [601, 607, -81.04587, 34.04467, -81.04422, 34.04471],
        [600, 608, -81.04587, 34.04467, -81.04422, 34.04471],
        [609, 699, -81.04422, 34.04471, -81.04277, 34.04455],
        [610, 698, -81.04422, 34.04471, -81.04277, 34.04455],
      ]],
    ],
    "geocode/addr/col.json": [["College Street", "Columbia, 29201", [["1600", -81.0244, 33.9984], ["1620", -81.02447, 33.99882]]]],
    "geocode/addr/mai.json": [
      ["Main Street", "Columbia, 29201", [["1400", -81.03458, 34.00413]]],
      ["Main St", "Newberry, 29108", [["1400", -81.61801, 34.27486]]],
    ],
    "geocode/names/co.json": [["Columbia", "city", -81.035, 34.0, 139698, ""]],
    "geocode/names/us.json": [
      ["USC Union", "university", -81.6, 34.7, 15000, "Union"],
      ["University of South Carolina", "university", -81.0439, 33.98618, 15000, "Columbia", "USC"],
    ],
  };
  const calls: string[] = [];
  const fetchFn = (async (url: string) => {
    const path = String(url).replace("https://data.test/us-sc/", "");
    calls.push(path);
    const body = files[path];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  const find = { find: "geocode/find/{key}.json", findKeys: "geocode/find/keys/{c}.json", addr: "geocode/addr/{key}.json", addrKeys: "geocode/addr/keys/{c}.json" };
  const g = () => new Geocoder("https://data.test/us-sc", fetchFn, { postcode: "us-zip", locale: "en-US", find, bbox: [-83.9, 31.6, -78, 35.7], centre: [-80.9, 33.9] });

  test("a building by any of its words, typed partly", async () => {
    expect((await g().search("welsh hum"))[0]).toMatchObject({ label: "John R. Welsh Humanities Building", detail: "University building, 1620 College Street, Columbia", kind: "poi" });
    expect((await g().search("humanities building"))[0]?.label).toBe("John R. Welsh Humanities Building");
  });

  test("the rarest word's shard is the one fetched, and split keys are followed to the longer one", async () => {
    calls.length = 0;
    await g().search("starbucks");
    expect(calls).toContain("geocode/find/star.json");
    expect(calls).not.toContain("geocode/find/sta.json");
  });

  test("a word that stops at a split key searches the longer keys under it too", async () => {
    calls.length = 0;
    expect((await g().search("sta"))[0]?.label).toBe("Starbucks");
    expect(calls).toContain("geocode/find/star.json");
  });

  test("an address: number and street, with the town and country parts Google adds", async () => {
    const r = await g().search("1620 College St, Columbia, SC 29208, USA");
    expect(r[0]).toMatchObject({ label: "1620 College Street", detail: "Address, Columbia, 29201", kind: "address", at: [-81.02447, 33.99882] });
  });

  test("a flat or unit before the address doesn't stop it being found", async () => {
    const r = await g().search("Flat 2, 1620 College St, Columbia");
    expect(r[0]).toMatchObject({ label: "1620 College Street", kind: "address" });
  });

  test("a house number OSM doesn't map is placed along its block from the Census ranges", async () => {
    const r = (await g().search("612 joan st, columbia, sc 29203"))[0];
    expect(r).toMatchObject({ label: "612 Joan Street", kind: "address", detail: "Address (approximate position), Columbia, 29203" });
    // 612 is 2/88 of the way along the 610-698 block
    expect(r.at[0]).toBeCloseTo(-81.04422 + (-81.04277 + 81.04422) * (2 / 88), 4);
    // a street with no numbers at all is still found as a street
    expect((await g().search("joan street"))[0]).toMatchObject({ label: "Joan Street", kind: "street", at: [-81.0445, 34.0447] });
    // a number past every range: the street, said plainly
    expect((await g().search("950 joan st"))[0]).toMatchObject({ label: "Joan Street", kind: "street" });
  });

  test("a number we don't have gives the street, at the nearest number we do", async () => {
    const r = await g().search("1610 college street");
    expect(r[0]).toMatchObject({ label: "College Street", kind: "street", at: [-81.0244, 33.9984] });
    expect(r[0].detail).toMatch(/no number 1610/);
  });

  test("a pasted Google address finds the building by its first part", async () => {
    const r = await g().search("John R. Welsh Humanities Building, 1620 College St, Columbia, SC 29208");
    expect(r.map((x) => x.label)).toContain("John R. Welsh Humanities Building");
  });

  test("nearer things first when the search knows where you're looking", async () => {
    const r = await g().search("starbucks", [-81.03, 34.0]);
    expect(r.map((x) => x.detail)).toEqual(["Cafe, Columbia", "Cafe, Charleston"]);
    const s = await g().search("1400 main st", [-81.6, 34.27]);
    expect(s[0].detail).toBe("Address, Newberry, 29108");
  });

  test("another name a place goes by finds it first: usc is the University of South Carolina", async () => {
    expect((await g().search("usc"))[0]?.label).toBe("University of South Carolina");
  });

  test("a short Plus Code says which town completed it", async () => {
    const r = (await g().search("XX6C+W8 Columbia"))[0];
    expect(r).toMatchObject({ label: "XX6C+W8", detail: "Plus Code, near Columbia", kind: "point" });
  });

  test("two searches at once each rank around their own spot", async () => {
    const geo = g();
    const [nearCol, nearChs] = await Promise.all([geo.search("starbucks", [-81.03, 34.0]), geo.search("starbucks", [-79.93, 32.78])]);
    expect(nearCol[0].detail).toBe("Cafe, Columbia");
    expect(nearChs[0].detail).toBe("Cafe, Charleston");
  });

  test("a town still beats things named after it", async () => {
    expect((await g().search("columbia"))[0]).toMatchObject({ label: "Columbia", kind: "city" });
  });

  test("coordinates and links come back as points; outside the region they are flagged", async () => {
    expect(await g().search("33.99886, -81.02447")).toEqual([{ label: "33.99886, -81.02447", detail: "Coordinates", kind: "point", at: [-81.02447, 33.99886] }]);
    // either order of an ambiguous pair: the one inside the region wins
    expect((await g().search("-81.02447, 33.99886"))[0].at).toEqual([-81.02447, 33.99886]);
    expect((await g().search("51.5, -0.12"))[0]).toMatchObject({ outside: true });
    expect((await g().search("https://maps.app.goo.gl/x"))[0]).toMatchObject({ note: true });
    expect((await g().search("https://www.google.com/maps/search/?api=1&query=Riverbanks+Zoo"))[0]?.label).toBe("Riverbanks Zoo");
  });

  test("a region without the index still searches its gazetteer", async () => {
    const plain = new Geocoder("https://data.test/us-sc", fetchFn, { postcode: "us-zip", locale: "en-US" });
    calls.length = 0;
    expect((await plain.search("columbia"))[0]?.label).toBe("Columbia");
    expect(calls.some((c) => c.startsWith("geocode/find") || c.startsWith("geocode/addr"))).toBe(false);
  });
});

describe("query clean-up", () => {
  test("country and state parts after a comma are dropped, the first part never is", async () => {
    const { cleanQuery, splitAddress } = await import("./geocode");
    expect(cleanQuery("1620 College St, Columbia, SC 29208, USA")).toBe("1620 College St, Columbia");
    expect(cleanQuery("10 Downing St, London SW1A 2AA, UK")).toBe("10 Downing St, London SW1A 2AA");
    expect(cleanQuery("South Carolina State University")).toBe("South Carolina State University");
    expect(splitAddress("1620 College St, Columbia")).toEqual({ number: "1620", street: ["college", "street"], rest: ["columbia"] });
    expect(splitAddress("Flat 2, 10a High St")).toEqual({ number: "10a", street: ["high", "street"], rest: [] }); // the flat is not a place
    expect(splitAddress("29401")).toBeNull();
  });
});

test("placeInRanges keeps to the right side of the street and the right block", async () => {
  const { placeInRanges } = await import("./geocode");
  const ranges: [number, number, number, number, number, number][] = [
    [101, 199, 0, 0, 1, 0],
    [100, 198, 0, 0, 1, 0],
    [201, 299, 1, 0, 2, 0],
  ];
  expect(placeInRanges(150, ranges)![0]).toBeCloseTo(50 / 98, 4); // the even side: 100-198
  expect(placeInRanges(151, ranges)![0]).toBeCloseTo(0.5102, 3);
  expect(placeInRanges(250, ranges)).toBeNull(); // even numbers 200+ aren't on any block here
  expect(placeInRanges(201, ranges)).toEqual([1, 0]);
  expect(placeInRanges(5, ranges)).toBeNull();
});
