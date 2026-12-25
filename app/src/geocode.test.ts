import { describe, expect, test, vi } from "vitest";
import { findPostcode, Geocoder, geocoderFor, normalise } from "./geocode";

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
    "geocode/addr/keys/c.json": { col: 2 },
    "geocode/addr/keys/m.json": { mai: 2, mea: 2 },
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
    "geocode/addr/col.json": [
      ["College Street", "Columbia, 29201", [["1600", -81.0244, 33.9984], ["1620", -81.02447, 33.99882]]],
      // another College Street with more numbers mapped, but 1620 only along a block
      ["College St", "Newberry, 29108", [["1", -81.62, 34.28], ["3", -81.6201, 34.2801], ["5", -81.6202, 34.2802]], [[1616, 1698, -81.622, 34.279, -81.621, 34.28]]],
    ],
    "geocode/addr/mai.json": [
      ["Main Street", "Columbia, 29201", [["1400", -81.03458, 34.00413]]],
      ["Main St", "Newberry, 29108", [["1400", -81.61801, 34.27486]]],
    ],
    "geocode/addr/keys/n.json": {},
    "geocode/addr/keys/w.json": { wil: 1 },
    "geocode/addr/wil.json": [["Wildlife Parkway", "West Columbia, 29210", [["", -81.0745, 34.0085]]]],
    "geocode/addr/keys/l.json": { lak: 2 },
    "geocode/addr/lak.json": [
      ["Lakewood Drive", "Spartanburg, 29301", [["116", -81.95, 34.95]]],
      ["North Lakewood Drive", "Florence, 29501", [["", -79.77, 34.2]], [[100, 198, -79.771, 34.2, -79.77, 34.21]]],
    ],
    "geocode/addr/mea.json": [
      // OSM files it under Simpsonville; the post office says Mauldin
      ["Meadowbrook Drive", "Simpsonville, 29681", [["101", -82.3077, 34.7638]]],
      ["Meadowbrook Drive", "Rock Hill, 29730", [["103", -81.02, 34.92]]],
    ],
    "geocode/pc/291.json": { "29108": [-81.62, 34.27] },
    "geocode/addr/keys/q.json": { que: 3 },
    "geocode/addr/que.json": [
      ["Queens Road", "Columbia, 29205", [["391", -81.0, 34.0]]],
      ["Queens Road", "Spartanburg, 29301", [["", -81.93, 34.95]]],
    ],
    "geocode/names/sp.json": [["Spartanburg", "city", -81.93, 34.95, 38000, ""]],
    "geocode/find/keys/q.json": { que: 1 },
    "geocode/find/que.json": [["Queens Road", "Emergency access point", -79.9, 32.8, 10, "Charleston"]],
    "geocode/names/co.json": [["Columbia", "city", -81.035, 34.0, 139698, ""]],
    "geocode/names/ma.json": [["Mauldin", "town", -82.31, 34.78, 25000, ""]],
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

  test("with no town, a number on the map comes before one placed along a block elsewhere", async () => {
    const r = await g().search("1620 College St");
    expect(r[0]).toMatchObject({ label: "1620 College Street", detail: "Address, Columbia, 29201" });
    expect(r[1]).toMatchObject({ label: "1620 College St", detail: "Address (approximate position), Newberry, 29108" });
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
    const r = await g().search("1610 college street columbia");
    expect(r[0]).toMatchObject({ label: "College Street", kind: "street", at: [-81.0244, 33.9984] });
    expect(r[0].detail).toMatch(/no number 1610/);
  });

  // Found by the search corpus (app/corpus/search): people name the town they'd write on a
  // letter, which often isn't the town OSM files the street under.
  test("a street filed under a neighbouring town is found by the town people write", async () => {
    const r = await g().search("103 Meadowbrook Drive, Mauldin");
    expect(r[0]).toMatchObject({ label: "Meadowbrook Drive", kind: "street", at: [-82.3077, 34.7638] });
    // the exact number on a street in a town far away comes later, not first
    expect(r.findIndex((x) => x.detail.includes("Rock Hill"))).toBeGreaterThan(0);
  });

  test("a direction typed (N, W) picks the street that has it", async () => {
    expect((await g().search("116 N Lakewood Dr"))[0]).toMatchObject({ label: "116 North Lakewood Drive" });
    expect((await g().search("116 Lakewood Dr"))[0]).toMatchObject({ label: "116 Lakewood Drive" });
  });

  test("only places count as the town: Spartanburg isn't 'Spartanburg Square' in Columbia", async () => {
    files["geocode/names/sp.json"] = [
      ["Spartanburg", "city", -81.93, 34.95, 38000, ""],
      ["Spartanburg Square", "square", -81.0, 34.0, 10, "Columbia"],
    ];
    const r = await g().search("391 queens road spartanburg");
    expect(r[0]).toMatchObject({ label: "Queens Road", detail: "Street (no number 391 on our map), Spartanburg, 29301" });
  });

  test("the street in the town asked for comes before other things with its name", async () => {
    expect((await g().search("Queens Road, Spartanburg"))[0]).toMatchObject({ label: "Queens Road", kind: "street", detail: "Street, Spartanburg, 29301" });
  });

  test("building names and flats before the number aren't the town", async () => {
    expect((await g().search("Flat 1, Regatta House, 391 Queens Road, Columbia"))[0]).toMatchObject({ label: "391 Queens Road", kind: "address" });
    expect((await g().search("Ground Floor Flat, 391 Queens Road, Columbia"))[0]).toMatchObject({ label: "391 Queens Road", kind: "address" });
  });

  test("a kind of place typed after a name isn't a town ('… station')", async () => {
    files["geocode/names/st.json"] = [["Station", "hamlet", -81.0, 34.0, 10, ""]];
    files["geocode/names/qu.json"] = [["Queensville", "suburb", -81.0, 34.0, 10, ""]];
    // "station" is no town, and "queens" isn't Queensville: Queens Road is found, but in no town
    const r = await g().search("queens road station");
    expect(r[0]).toMatchObject({ label: "Queens Road", kind: "street" });
  });

  test("a named thing in a town its context doesn't mention: 'Riverbanks Zoo, Columbia'", async () => {
    // the zoo's context says West Columbia; Columbia is a place close by
    expect((await g().search("riverbanks zoo, columbia"))[0]).toMatchObject({ label: "Riverbanks Zoo" });
    // a town far away doesn't make it a full match: it's offered only as a match for its name
    files["geocode/names/gr.json"] = [["Greenville", "city", -82.4, 34.85, 70000, ""]];
    files["geocode/addr/keys/g.json"] = {};
    expect((await g().search("riverbanks zoo, greenville"))[0]).toMatchObject({ label: "Riverbanks Zoo" });
  });

  test("a building copied with its street address leads, even when the number isn't mapped", async () => {
    expect((await g().search("Riverbanks Zoo, 500 Wildlife Pkwy, West Columbia, SC 29210"))[0]).toMatchObject({ label: "Riverbanks Zoo" });
  });

  test("a short Plus Code is completed from its town even with the state after it", async () => {
    expect((await g().search("XX6C+W8 Columbia, South Carolina"))[0]).toMatchObject({ detail: "Plus Code, near Columbia" });
  });

  test("a first 'St' is Saint, not Street: a named thing, not a street", async () => {
    files["geocode/find/keys/m.json"] = { mar: 1 };
    files["geocode/find/mar.json"] = [["St Mary's School", "School", -81.03, 34.0, 10, "Columbia"]];
    files["geocode/addr/keys/m.json"] = { mai: 2, mea: 2, mar: 1 };
    files["geocode/addr/mar.json"] = [["St Mary's Mews", "Columbia, 29201", [["", -81.03, 34.01]]]];
    expect((await g().search("st marys school columbia"))[0]).toMatchObject({ label: "St Mary's School" });
    expect((await g().search("St Mary's Mews, Columbia"))[0]).toMatchObject({ label: "St Mary's Mews", kind: "street" });
  });

  test("a street filed under the town typed beats the number on one in a town nearby", async () => {
    // Queens Road in Columbia has 391; one filed under Lexington (near Columbia) has 12
    files["geocode/addr/que.json"] = [
      ["Queens Road", "Lexington, 29072", [["12", -81.2, 33.98]]],
      ["Queens Road", "Columbia, 29205", [["391", -81.0, 34.0]]],
    ];
    const r = await g().search("12 Queens Road, Columbia");
    expect(r[0]).toMatchObject({ label: "Queens Road", detail: "Street (no number 12 on our map), Columbia, 29205" });
    expect(r.map((x) => x.label)).toContain("12 Queens Road");
  });

  test("a number typed matches whole numbers only", async () => {
    files["geocode/find/keys/w.json"] = { wel: 1, wil: 1 };
    expect((await g().search("50 wildlife")).map((r) => r.label)).not.toContain("Riverbanks Zoo"); // its context has 500
  });

  test("a whole name beats streets that share a word with it; a town comes after the street, not before", async () => {
    files["geocode/find/keys/h.json"] = { hum: 1, hun: 1 };
    files["geocode/find/hun.json"] = [["Hunting Island State Park", "Park", -80.45, 32.37, 100, ""]];
    files["geocode/addr/keys/h.json"] = { hun: 1 };
    files["geocode/addr/hun.json"] = [["Hunting Lane", "Wilmington Island, 31411", [["", -81.03, 31.94]]]];
    files["geocode/names/wi.json"] = [["Wilmington Island", "town", -81.0, 31.95, 15000, ""]];
    expect((await g().search("Hunting Island State Park"))[0]).toMatchObject({ label: "Hunting Island State Park" });
    // "island" comes before "lane" here, so it isn't Hunting Lane's town
    expect((await g().search("island hunting lane")).map((r) => r.label)).not.toContain("Hunting Lane");
  });

  test("a place merely on the street isn't put first: 'King Street Charleston' is the street", async () => {
    files["geocode/addr/keys/k.json"] = { kin: 1 };
    files["geocode/addr/kin.json"] = [["King Street", "Charleston, 29401", [["", -79.935, 32.784]]]];
    files["geocode/find/keys/k.json"] = { kin: 1 };
    files["geocode/find/kin.json"] = [["Kings Courtyard Inn", "Hotel", -79.933, 32.7796, 50, "198 King Street, Charleston"]];
    expect((await g().search("King Street Charleston"))[0]).toMatchObject({ label: "King Street", kind: "street" });
  });

  test("a word of the street that is also the town's last word ('88 o king road tseung kwan o')", async () => {
    files["geocode/addr/keys/k.json"] = { kin: 2 };
    files["geocode/addr/kin.json"] = [
      ["King Street", "Charleston, 29401", [["", -79.935, 32.784]]],
      ["O King Road", "Tiu Keng Leng", [["88", -81.0, 34.01]]],
    ];
    expect((await g().search("88 o king road tseung kwan o"))[0]).toMatchObject({ label: "88 O King Road", kind: "address" });
  });

  test("a town nobody has heard of doesn't hide the street", async () => {
    const r = await g().search("1620 College St, Nowhereville");
    expect(r.map((x) => x.label)).toContain("1620 College Street");
  });

  test("an address typed without commas, with the state and ZIP", async () => {
    expect((await g().search("1620 college st columbia sc 29208"))[0]).toMatchObject({ label: "1620 College Street", kind: "address" });
    expect((await g().search("612 joan st columbia sc 29203"))[0]).toMatchObject({ label: "612 Joan Street", kind: "address" });
    expect((await g().search("1620 College Street Columbia South Carolina"))[0]).toMatchObject({ label: "1620 College Street" });
  });

  test("a ZIP code in an address says which of two same-named streets it is", async () => {
    expect((await g().search("1400 Main St, SC 29108"))[0]).toMatchObject({ detail: "Address, Newberry, 29108" });
    expect((await g().search("1400 main st 29108"))[0]).toMatchObject({ detail: "Address, Newberry, 29108" });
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

  const NC_AREA: [number, number][] = [
    [-82.2, 37.05], [-75.2, 37.05], [-75.2, 35.0], [-76.2, 34.2], [-77.6, 33.4], [-79.0, 33.4], [-80.0, 34.3], [-81.3, 34.35],
    [-82.6, 34.6], [-83.3, 34.5], [-84.9, 34.5], [-84.9, 35.5], [-84.2, 36.0], [-83.2, 36.6], [-82.2, 37.05],
  ];
  const bbox: [number, number, number, number] = [-84.9, 33.4, -75.2, 37.05];

  test("a region with an area: coordinates in its box but outside its ring are flagged too", async () => {
    // North Carolina's clip ring (pipeline/hah/regions/us_nc.py): its box takes in Atlanta and Columbia
    const area = NC_AREA;
    const nc = new Geocoder("https://data.test/us-nc", fetchFn, { postcode: "us-zip", locale: "en-US", bbox, area, centre: [-79.8, 35.4] });
    expect((await nc.search("33.749, -84.388"))[0]).toMatchObject({ at: [-84.388, 33.749], outside: true }); // Atlanta
    expect((await nc.search("34.0007, -81.0348"))[0]).toMatchObject({ at: [-81.0348, 34.0007], outside: true }); // Columbia SC
    expect((await nc.search("35.2271, -80.8431"))[0].outside).toBeUndefined(); // Charlotte
    expect((await nc.search("35.9606, -83.9207"))[0].outside).toBeUndefined(); // Knoxville
    // a forgotten minus sign is still read as the point on this region's map
    expect((await nc.search("35.2271, 80.8431"))[0]).toMatchObject({ at: [-80.8431, 35.2271] });
    // a manifest without an area: the box, as before
    const boxOnly = new Geocoder("https://data.test/us-nc", fetchFn, { postcode: "us-zip", locale: "en-US", bbox, centre: [-79.8, 35.4] });
    expect((await boxOnly.search("33.749, -84.388"))[0].outside).toBeUndefined();
    expect((await boxOnly.search("51.5, -0.12"))[0]).toMatchObject({ outside: true });
  });

  test("the geocoder for a manifest takes its area", async () => {
    const manifest = { geocode: { postcodes: "", names: "", postcode: "us-zip" }, locale: "en-US", bbox, area: NC_AREA, defaultView: { center: [-79.8, 35.4], zoom: 6 } };
    const viaManifest = geocoderFor(manifest as never, "https://data.test/us-nc", fetchFn);
    expect((await viaManifest.search("33.749, -84.388"))[0]).toMatchObject({ outside: true });
    const { area: _, ...old } = manifest;
    expect((await geocoderFor(old as never, "https://data.test/us-nc", fetchFn).search("33.749, -84.388"))[0].outside).toBeUndefined();
  });

  test("a region without the index still searches its gazetteer", async () => {
    const plain = new Geocoder("https://data.test/us-sc", fetchFn, { postcode: "us-zip", locale: "en-US" });
    calls.length = 0;
    expect((await plain.search("columbia"))[0]?.label).toBe("Columbia");
    expect(calls.some((c) => c.startsWith("geocode/find") || c.startsWith("geocode/addr"))).toBe(false);
  });
});

test("words that are Object's own property names don't break search", async () => {
  const { streetWords } = await import("./geocode");
  expect(streetWords("constructor toString valueOf __proto__ hasOwnProperty")).toEqual(["constructor", "tostring", "valueof", "proto", "hasownproperty"]);
  const files: Record<string, unknown> = {
    "geocode/addr/keys/c.json": { con: 1 },
    "geocode/addr/con.json": [["Constructor Way", "Valueof, 12345", [["76", 0, 0]]]],
    "geocode/names/co.json": [["Constructor", "constructor", 0, 0, 1, ""]],
  };
  const fetchFn = (async (url: string) => {
    const body = files[String(url).replace("https://data.test/x/", "")];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  const find = { find: "geocode/find/{key}.json", findKeys: "geocode/find/keys/{c}.json", addr: "geocode/addr/{key}.json", addrKeys: "geocode/addr/keys/{c}.json" };
  const g = new Geocoder("https://data.test/x", fetchFn, { find });
  await expect(g.search("76 constructor way, tostring")).resolves.toBeInstanceOf(Array);
  await expect(g.search("constructor")).resolves.toBeInstanceOf(Array);
});

describe("typos in place names", () => {
  const files: Record<string, unknown> = {
    "geocode/names/ch.json": [
      ["Charleston", "city", -79.94, 32.78, 150000, ""],
      ["Chapin", "town", -81.35, 34.16, 1500, ""],
    ],
    "geocode/names/mi.json": [["Middlesbrough", "town", -1.23, 54.57, 140000, ""]],
    "geocode/names/st.json": [["Stoke-on-Trent", "city", -2.18, 53.0, 250000, ""]],
  };
  const fetchFn = (async (url: string) => {
    const body = files[String(url).replace("https://data.test/x/", "")];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  const g = () => new Geocoder("https://data.test/x", fetchFn);

  test("one letter out, swapped, missing or doubled still finds the town", async () => {
    expect((await g().search("Charelston"))[0]?.label).toBe("Charleston");
    expect((await g().search("charlston"))[0]?.label).toBe("Charleston");
    expect((await g().search("Middlesborough"))[0]?.label).toBe("Middlesbrough");
    expect((await g().search("StokeonTrent"))[0]?.label).toBe("Stoke-on-Trent");
  });

  test("short words aren't guessed at, and a real match isn't second-guessed", async () => {
    expect(await g().search("chap")).toEqual([expect.objectContaining({ label: "Chapin" })]);
    expect((await g().search("chx")).length).toBe(0);
  });
});

describe("from the code review (2026-12-02)", () => {
  const files: Record<string, unknown> = {
    "geocode/names/th.json": [["The Hague", "city", 4.3, 52.07, 500000, ""]],
    "geocode/names/co.json": [["Columbia", "city", -81.035, 34.0, 139698, ""]],
    "geocode/find/keys/s.json": { sta: 1 },
    "geocode/find/sta.json": [["Starbucks Coffee Company Store Downtown", "Cafe", -81.03, 34.0, 50, "Columbia"]],
    "geocode/addr/keys/s.json": { sta: 1 },
    "geocode/addr/sta.json": [["Starbucks Lane", "Columbia, 29201", [["", -81.04, 34.0]]], ["Starbucks Street", "Columbia, 29201", [["", -81.05, 34.0]]]],
    "geocode/pc/292.json": { "29201": [-81.03, 34.0] },
  };
  let fail = false;
  const fetchFn = (async (url: string) => {
    const path = String(url).replace("https://data.test/x/", "");
    if (fail && path === "geocode/names/co.json") return { ok: false, status: 503, json: async () => null } as Response;
    const body = files[path];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  const find = { find: "geocode/find/{key}.json", findKeys: "geocode/find/keys/{c}.json", addr: "geocode/addr/{key}.json", addrKeys: "geocode/addr/keys/{c}.json" };
  const g = () => new Geocoder("https://data.test/x", fetchFn, { find, postcode: "us-zip" });

  test("only stop words find nothing", async () => {
    expect(await g().search("the of")).toEqual([]);
  });

  test("a name that starts with what was typed stays a strong match however many words follow", async () => {
    expect((await g().search("starbucks"))[0]).toMatchObject({ label: "Starbucks Coffee Company Store Downtown" });
  });

  test("a town that failed to load once is looked up again", async () => {
    const geo = g();
    fail = true;
    await geo.search("1 starbucks lane, columbia");
    fail = false;
    expect((await geo.search("1 starbucks lane, columbia"))[0]).toMatchObject({ label: "Starbucks Lane", detail: expect.stringContaining("Columbia") });
  });

  test("a five-digit house number after a building's name isn't a ZIP code", async () => {
    const { zipInAddress } = await import("./geocode");
    expect(zipInAddress("Welsh Humanities Building, 29201 Broad River Rd, Columbia")).toBeNull();
    expect(zipInAddress("1620 College St, Columbia, SC 29208")).toBe("29208");
  });
});

describe("query clean-up", () => {
  test("country and state parts after a comma are dropped, the first part never is", async () => {
    const { cleanQuery, splitAddress } = await import("./geocode");
    const sc = { name: "South Carolina", abbr: "SC" };
    expect(cleanQuery("1620 College St, Columbia, SC 29208, USA", sc)).toBe("1620 College St, Columbia");
    expect(cleanQuery("1620 College St, Columbia, SC 29208, USA")).toBe("1620 College St, Columbia, SC"); // no state: only the country goes
    expect(cleanQuery("612 joan st columbia s.c.", sc)).toBe("612 joan st columbia");
    expect(cleanQuery("Grantchester nr Cambridge")).toBe("Grantchester, Cambridge");
    expect(cleanQuery("Shaw AFB")).toBe("Shaw air force base");
    expect(cleanQuery("10 Downing St, London SW1A 2AA, UK")).toBe("10 Downing St, London SW1A 2AA");
    expect(cleanQuery("South Carolina State University")).toBe("South Carolina State University");
    expect(splitAddress("1620 College St, Columbia")).toMatchObject({ number: "1620", street: ["college", "street"], rest: ["columbia"], parts: [["columbia"]] });
    // Wisconsin's grid numbers: a compass letter and three or more digits, sometimes two of them
    expect(splitAddress("W2420 Fox Coulee Road, Nelson, WI")).toMatchObject({ number: "w2420", street: ["fox", "coulee", "road"] });
    expect(splitAddress("N56W12345 Silver Spring Dr, Menomonee Falls")).toMatchObject({ number: "n56w12345", street: ["silver", "spring", "drive"] });
    // not a compass word before a street, and not a London postcode district
    expect(splitAddress("N Main St, Columbia")).toBeNull();
    expect(splitAddress("N1 9GU")).toBeNull();
    expect(splitAddress("SW19 5AE")).toBeNull();
    expect(splitAddress("E17 Village Hall")).toBeNull();
    expect(splitAddress("1 Bishops Road, Whitchurch, Cardiff")?.parts).toEqual([["whitchurch"], ["cardiff"]]);
    expect(splitAddress("Flat 2, 10a High St")).toMatchObject({ number: "10a", street: ["high", "street"], rest: [] }); // the flat is not a place
    expect(splitAddress("Flat 1, Regatta House, 21 Atlantis Avenue, London")?.rest).toEqual(["london"]); // nor is the building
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

describe("of two places called the same, the big city's", () => {
  const search = async (rows: unknown[], q: string) => {
    const files: Record<string, unknown> = { [`geocode/names/${q.slice(0, 2).toLowerCase()}.json`]: rows };
    const g = new Geocoder("https://data.test/x", (async (url: string) => {
      const body = files[String(url).replace("https://data.test/x/", "")];
      return body ? new Response(JSON.stringify(body)) : new Response("", { status: 404 });
    }) as never);
    return (await g.search(q)).map((r) => r.detail);
  };
  test("a station in Copenhagen before its namesake in Aarhus", async () => {
    expect((await search([["Norreport", "station", 10.21, 56.16, 33000, "Aarhus"], ["Norreport", "station", 12.57, 55.68, 30000, "Kobenhavn"]], "Norreport"))[0]).toContain("Kobenhavn");
  });
  test("but a village of that name before a neighbourhood of a middling city; and a megacity's before a small town", async () => {
    expect((await search([["Salinas", "village", -0.91, 38.52, 1500, "Alicante"], ["Salinas", "neighbourhood", -5.99, 37.39, 500, "Sevilla"]], "Salinas"))[0]).toContain("Alicante");
    expect((await search([["Ipanema", "town", -41.71, -19.8, 20000, "Minas"], ["Ipanema", "suburb", -43.2, -22.98, 5000, "Rio de Janeiro"]], "Ipanema"))[0]).toContain("Rio de Janeiro");
  });
});
