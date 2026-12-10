/**
 * Search-quality behaviour from the 2026-12-03 handoff (docs/handoff/2026-12-03-search-quality-handoff.md):
 * counties and states in each place's context, kinds typed after a name, typos in streets, and
 * more shapes of postcode, ZIP and coordinates. Each case comes from a real query in the
 * adversarial backlog or the scored corpus.
 */
import { describe, expect, test } from "vitest";
import { Geocoder } from "./geocode";

const find = { find: "geocode/find/{key}.json", findKeys: "geocode/find/keys/{c}.json", addr: "geocode/addr/{key}.json", addrKeys: "geocode/addr/keys/{c}.json" };

function geocoder(files: Record<string, unknown>, opts: ConstructorParameters<typeof Geocoder>[2] = {}) {
  const fetchFn = (async (url: string) => {
    const body = files[String(url).replace("https://data.test/r/", "")];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  return new Geocoder("https://data.test/r", fetchFn, opts);
}

describe("counties and districts (GB)", () => {
  const files: Record<string, unknown> = {
    "geocode/admin.json": {
      areas: [
        { names: ["South Gloucestershire"], show: "South Gloucestershire" },
        { names: ["Highland"], show: "Highland", also: ["Comhairle na Gàidhealtachd"] },
        { names: ["County of Herefordshire"], show: "County of Herefordshire" },
        { names: ["Kent"], show: "Kent" },
        { names: ["Cardiff"], show: "Cardiff", also: ["Caerdydd"] },
        { names: ["Shropshire"], show: "Shropshire" },
        { names: ["City of Edinburgh"], show: "City of Edinburgh" },
      ],
    },
    "geocode/names/wi.json": [
      ["Wick", "town", -3.09, 58.44, 7000, "", "", 1],
      ["Wick", "village", -2.43, 51.45, 1000, "Bristol", "", 0],
    ],
    "geocode/names/wh.json": [
      ["Whitchurch", "town", -2.68, 52.97, 9000, "", "", 5],
      ["Whitchurch", "suburb", -3.22, 51.52, 5000, "Cardiff", "", 4],
    ],
    "geocode/names/bi.json": [["Bishopstone", "village", -2.85, 52.06, 1000, "Hereford", "", 2]],
    "geocode/names/ba.json": [
      ["Bath", "city", -2.36, 51.38, 90000, "", ""],
      ["University of Bath", "university", -2.33, 51.38, 15000, "Bath", ""],
    ],
    "geocode/names/un.json": [["University of Bath", "university", -2.33, 51.38, 15000, "Bath", ""]],
    "geocode/names/ed.json": [
      ["Edinburgh", "city", -3.19, 55.95, 500000, "", "", 6],
      ["Royal Infirmary of Edinburgh", "hospital", -3.135, 55.92, 8000, "Edinburgh", "", 6],
    ],
    "geocode/names/ro.json": [["Royal Infirmary of Edinburgh", "hospital", -3.135, 55.92, 8000, "Edinburgh", "", 6]],
    "geocode/names/st.json": [["Staplehurst", "village", 0.55, 51.16, 1000, "Maidstone", "", 3]],
    "geocode/names/ca.json": [["Cardiff", "city", -3.18, 51.48, 360000, "", "Caerdydd", 4]],
    "geocode/find/keys/r.json": { roy: 1 },
    "geocode/find/roy.json": [["The Royal Oak", "Pub", -3.186, 55.947, 50, "Infirmary Street, Edinburgh", "", 6]],
    "geocode/find/keys/i.json": { inf: 1 },
    "geocode/find/inf.json": [["The Royal Oak", "Pub", -3.186, 55.947, 50, "Infirmary Street, Edinburgh", "", 6]],
    "geocode/find/keys/s.json": { sta: 2 },
    "geocode/find/sta.json": [
      ["Stamford Bridge", "Stadium", -0.191, 51.481, 6000, "Fulham", ""],
      ["Stamford Bridge", "Hamlet", -0.9, 53.99, 100, "York", ""],
    ],
    "geocode/find/keys/b.json": { bri: 1 },
    "geocode/find/bri.json": [["Stamford Bridge", "Stadium", -0.191, 51.481, 6000, "Fulham", ""]],
    "geocode/addr/keys/i.json": { ide: 1 },
    "geocode/addr/ide.json": [["Iden Crescent", "Cranbrook, TN12", [["40", 0.555, 51.17]], [], 3]],
    "geocode/addr/keys/b.json": { bis: 1 },
    "geocode/addr/bis.json": [
      ["Bishops Road", "Whitchurch, SY13", [["1", -2.69, 52.97]], [], 5],
      ["Bishops Road", "Cardiff, CF14", [["1", -3.22, 51.52]], [], 4],
    ],
    "geocode/pc/SW1A.json": { SW1A0AA: [-0.1247, 51.4997], SW1A1AA: [-0.1419, 51.501] },
    "geocode/pc/LS6.json": { LS61AA: [-1.57, 53.82], LS61AB: [-1.58, 53.83], LS62AA: [-1.6, 53.85] },
    "geocode/pc/W1.json": { W1: [-0.14, 51.515] },
    "geocode/pc/M14.json": { M146AA: [-2.22, 53.45] },
    "geocode/names/ma.json": [["Manchester", "city", -2.24, 53.48, 500000, ""]],
  };
  const g = () => geocoder(files, { find, admin: "geocode/admin.json" });

  test("a place named with its county is that place, and the county is shown", async () => {
    const [first] = await g().search("Wick, South Gloucestershire");
    expect(first).toMatchObject({ label: "Wick", at: [-2.43, 51.45], detail: "Village, near Bristol, South Gloucestershire" });
    // without the county the bigger Wick still comes first, with its county to tell them apart
    expect((await g().search("Wick"))[0].detail).toBe("Town, Highland");
  });

  test("county words people add or leave out", async () => {
    expect((await g().search("Bishopstone, County of Herefordshire"))[0]).toMatchObject({ label: "Bishopstone" });
    expect((await g().search("Bishopstone Herefordshire"))[0]).toMatchObject({ label: "Bishopstone" });
  });

  test("a street's county stands in for its town; each comma part may name the town", async () => {
    expect((await g().search("40 Iden Crescent, Staplehurst, Kent"))[0]).toMatchObject({ label: "40 Iden Crescent" });
    const r = await g().search("1 Bishops Road, Whitchurch, Cardiff");
    expect(r[0], JSON.stringify(r)).toMatchObject({ label: "1 Bishops Road", at: [-3.22, 51.52] });
  });

  test("a kind word: 'Bath uni' is the university, not Bath", async () => {
    expect((await g().search("Bath uni"))[0].label).toBe("University of Bath");
    expect((await g().search("Stamford Bridge stadium"))[0]).toMatchObject({ label: "Stamford Bridge", at: [-0.191, 51.481] });
  });

  test("a word found only in a street's name doesn't make a strong match", async () => {
    // the Royal Oak is on Infirmary Street: still the hospital first
    expect((await g().search("Edinburgh Royal Infirmary"))[0].label).toBe("Royal Infirmary of Edinburgh");
  });

  test("postcodes as people write them", async () => {
    expect((await g().search("SW1A OAA"))[0]).toMatchObject({ label: "SW1A 0AA", kind: "postcode" });
    expect((await g().search("sw1a-1aa"))[0]).toMatchObject({ label: "SW1A 1AA" });
    // a sector: the middle of LS6 1's postcodes
    const sector = (await g().search("LS6 1"))[0];
    expect(sector).toMatchObject({ label: "LS6 1", detail: "Postcode sector" });
    expect(sector.at[0]).toBeCloseTo(-1.575, 5);
    // Central London's districts by their parent ("W1"), and a district with its town
    expect((await g().search("W1"))[0]).toMatchObject({ label: "W1", at: [-0.14, 51.515] });
    expect((await g().search("M14 Manchester"))[0]).toMatchObject({ label: "M14", detail: "Postcode district" });
  });

  test("an OS grid reference is a point", async () => {
    const [r] = await g().search("TQ 30270 79641");
    expect(r.kind).toBe("point");
    expect(r.at[0]).toBeCloseTo(-0.1246, 3);
    expect(r.at[1]).toBeCloseTo(51.5007, 3);
  });
});

describe("a US region: the home state, ZIPs, typos", () => {
  const files: Record<string, unknown> = {
    "geocode/admin.json": {
      areas: [
        { names: ["Georgetown County", "South Carolina"], show: "Georgetown County", also: ["SC"] },
        { names: ["Chatham County"], show: "Chatham County", away: true },
        { names: ["Richland County", "South Carolina"], show: "Richland County", also: ["SC"] },
        { names: [], away: true },
      ],
    },
    "geocode/names/ge.json": [
      ["Georgetown", "town", -81.23, 31.98, 20050, "Pooler", "", 1],
      ["Georgetown", "town", -79.29, 33.37, 20050, "", "", 0],
    ],
    "geocode/names/cl.json": [["Clemson University", "university", -82.84, 34.67, 15000, "", "", 2]],
    "geocode/names/co.json": [["Columbia", "city", -81.035, 34.0, 139698, "", "", 2]],
    "geocode/find/keys/c.json": { cla: 1, cle: 1, col: 1 },
    "geocode/find/cla.json": [],
    "geocode/find/col.json": [],
    "geocode/find/cle.json": [["University Terrace", "Residential area", -82.83, 34.68, 300, "Clemson", "", 2]],
    "geocode/find/keys/u.json": { uni: 1 },
    "geocode/find/uni.json": [["University Terrace", "Residential area", -82.83, 34.68, 300, "Clemson", "", 2]],
    "geocode/find/keys/b.json": { bmw: 1 },
    "geocode/find/bmw.json": [["BMW Group Plant Spartanburg", "Factory", -82.18, 34.9, 800, "Greer", "", 2]],
    "geocode/addr/keys/c.json": { col: -1, coll: -1, colla: 1, colle: 22, cola: 1, cir: 2 },
    "geocode/addr/cir.json": [
      ["Circle Drive", "Columbia, 29201", [["12", -81.01, 33.99]], [], 2],
      ["Cirencester Road", "Columbia, 29201", [["12", -81.02, 33.99]], [], 2],
    ],
    "geocode/addr/colla.json": [["Collage Way", "Aiken, 29801", [["", -81.7, 33.56]], [], 2]],
    // "college" is common, "collage" rare (one street): a typo for the common one
    "geocode/addr/colle.json": [
      ["College Street", "Columbia, 29201", [["1600", -81.0244, 33.9984]], [], 2],
      ...Array.from({ length: 21 }, (_, i) => [`College Avenue`, `Town ${i}, 29631`, [["", -82.83 + i / 10, 34.68]], [], 2]),
    ],
    "geocode/addr/cola.json": [["Cola Road", "Gaston, 29053", [["", -81.1, 33.8]], [], 2]],
    "geocode/addr/keys/s.json": { sun: 2 },
    "geocode/addr/sun.json": [
      ["Sunset Drive", "Athens, 30606", [["", -83.4, 33.95]], [], 3],
      ["Sunset Drive", "Longs, 29568", [["", -78.73, 33.93]], [], 0],
    ],
    "geocode/addr/keys/g.json": { gre: 2 },
    "geocode/addr/gre.json": [
      ["Grove Street", "Columbia, 29201", [["1620", -81.02, 33.99]], [], 2],
      ["Green Street", "Columbia, 29201", [["1620", -81.03, 33.99]], [], 2],
    ],
    "geocode/pc/292.json": { "29201": [-81.03, 33.98] },
  };
  const g = () =>
    geocoder(files, {
      postcode: "us-zip",
      locale: "en-US",
      find,
      admin: "geocode/admin.json",
      state: { name: "South Carolina", abbr: "SC" },
      bbox: [-83.9, 31.6, -78, 35.7],
    });

  test("of two places with one name, the one in the home state comes first", async () => {
    expect((await g().search("Georgetown, SC"))[0]).toMatchObject({ at: [-79.29, 33.37], detail: "Town, Georgetown County" });
    expect((await g().search("Georgetown"))[0].at).toEqual([-79.29, 33.37]);
  });

  test("and of two streets: Sunset Drive in Athens, Georgia comes after the one at home", async () => {
    const r = await g().search("Sunset Drive");
    expect(r[0].detail).toContain("Longs");
  });

  test("a town typed before a name doesn't make a loose match strong", async () => {
    expect((await g().search("Clemson University Clemson SC"))[0].label).toBe("Clemson University");
  });

  test("ZIP codes with the state or 'zip' before them", async () => {
    expect((await g().search("SC 29201"))[0]).toMatchObject({ label: "29201", kind: "postcode" });
    expect((await g().search("zip 29201"))[0]).toMatchObject({ label: "29201", kind: "postcode" });
  });

  test("a kind typed after a name: 'BMW plant'", async () => {
    expect((await g().search("BMW plant"))[0].label).toBe("BMW Group Plant Spartanburg");
  });

  test("a misspelt street is found, even when the misspelling is a rare real word", async () => {
    expect((await g().search("Collage St Columbia"))[0]).toMatchObject({ label: "College Street" });
  });

  test("an abbreviation still being typed may be another word: '12 Cir'", async () => {
    const labels = (await g().search("12 Cir")).map((r) => r.label);
    expect(labels).toContain("12 Circle Drive");
    expect(labels).toContain("12 Cirencester Road");
  });

  test("coordinates with the longitude's minus sign forgotten are read onto the map", async () => {
    expect((await g().search("34.00037, 81.03272"))[0]).toMatchObject({ kind: "point", at: [-81.03272, 34.00037] });
  });

  test("a listing link is searched as its address", async () => {
    const r = await g().search("https://www.zillow.com/homedetails/1600-College-St-Columbia-SC-29201/12345678_zpid/");
    expect(r[0]).toMatchObject({ label: "1600 College Street", kind: "address" });
  });
});

describe("from the code review", () => {
  test("'M6 services' is not postcode district M6; 'M14 Manchester' still is", async () => {
    const files: Record<string, unknown> = {
      "geocode/pc/M6.json": { M66AA: [-2.3, 53.49] },
      "geocode/pc/M14.json": { M146AA: [-2.22, 53.45] },
      "geocode/names/ma.json": [["Manchester", "city", -2.24, 53.48, 500000, ""]],
      "geocode/find/keys/s.json": { ser: 1 },
      "geocode/find/ser.json": [["Hilton Park Services", "Services", -2.05, 52.64, 2000, "", "M6 services"]],
    };
    const g = geocoder(files, { find });
    expect((await g.search("M6 services")).map((r) => r.kind)).not.toContain("postcode");
    expect((await g.search("M14 Manchester"))[0]).toMatchObject({ label: "M14", kind: "postcode" });
  });

  test("a ZIP being typed in a US region is never a GB grid square", async () => {
    const g = geocoder({}, { postcode: "us-zip", bbox: [-83.9, 31.6, -78, 35.7] });
    expect((await g.search("SC 2920")).some((r) => r.kind === "point")).toBe(false);
  });

  test("a long run of spaces doesn't make the ZIP check slow", async () => {
    const g = geocoder({}, { postcode: "us-zip" });
    const t0 = Date.now();
    await g.search(`a${" ".repeat(50_000)}b`);
    expect(Date.now() - t0).toBeLessThan(1000);
  });
});

describe("a second US state: nothing about the home state is South Carolina's", () => {
  const files: Record<string, unknown> = {
    "geocode/admin.json": {
      areas: [
        { names: ["Wake County", "North Carolina"], show: "Wake County", also: ["NC"] },
        { names: ["York County", "South Carolina"], show: "York County", also: ["SC"], away: true },
        { names: ["Durham County", "North Carolina"], show: "Durham County", also: ["NC"] },
      ],
    },
    "geocode/names/ra.json": [["Raleigh", "city", -78.64, 35.78, 30000, "", "", 0]],
    "geocode/names/du.json": [["Durham", "city", -78.9, 35.99, 20000, "", "", 2]],
    "geocode/names/cl.json": [
      ["Clover", "town", -81.23, 35.11, 7000, "", "", 1],
      ["Clover", "town", -78.6, 35.9, 7000, "Raleigh", "", 0],
    ],
    // a city over the line outranks a town at home, until the home state is typed
    "geocode/names/co.json": [
      ["Conway", "city", -79.05, 33.84, 100050, "", "", 1],
      ["Conway", "village", -77.23, 36.44, 1000, "", "", 0],
    ],
    "geocode/names/ro.json": [["Rock Hill", "city", -81.03, 34.92, 30000, "", "", 1]],
    // the register spells it out; OpenStreetMap and the Census write the numeral
    "geocode/addr/keys/9.json": { "9th": 1 },
    "geocode/addr/9th.json": [["9th Street", "Durham, 27705", [["", -78.9221, 36.0082]], [[701, 799, -78.9221, 36.007, -78.9221, 36.009]], 2]],
    "geocode/addr/keys/n.json": { nin: 1 },
    "geocode/addr/nin.json": [["Ninth Street", "Durham, 27705", [["715", -78.9229, 36.0082]], [], 2]],
    "geocode/addr/keys/m.json": { mai: 2 },
    "geocode/addr/mai.json": [
      ["Main Street", "Durham, 27701", [["100", -78.9, 35.99]], [], 2],
      ["Main Street", "Raleigh, 27601", [["100", -78.64, 35.78]], [], 0],
    ],
    "geocode/addr/keys/5.json": { "54": 1 },
    "geocode/addr/54.json": [["NC 54", "Durham, 27713", [["2400", -78.92, 35.9]], [], 2]],
    "geocode/pc/276.json": { "27601": [-78.64, 35.78] },
  };
  const opts = { postcode: "us-zip" as const, locale: "en-US" as const, find, admin: "geocode/admin.json", bbox: [-84.9, 33.4, -75.2, 37.05] as [number, number, number, number] };
  const nc = () => geocoder(files, { ...opts, state: { name: "North Carolina", abbr: "NC" } });

  test("the state named in the manifest is dropped from the end of what's typed", async () => {
    const { cleanQuery } = await import("./geocode");
    const state = { name: "North Carolina", abbr: "NC" };
    expect(cleanQuery("100 Main St, Raleigh, NC 27601, USA", state)).toBe("100 Main St, Raleigh");
    expect(cleanQuery("100 main st raleigh n.c.", state)).toBe("100 main st raleigh");
    expect(cleanQuery("University of NC", state)).toBe("University of NC");
    expect((await nc().search("100 Main St, Raleigh, NC 27601, USA"))[0]).toMatchObject({ label: "100 Main Street", at: [-78.64, 35.78] });
    expect((await nc().search("NC 27601"))[0]).toMatchObject({ label: "27601", kind: "postcode" });
  });

  test("the state's name alone after an address is the state, where no place has its name", async () => {
    // (New York keeps it as the town: a city has the name. North Carolina has none)
    const { cleanQuery } = await import("./geocode");
    expect(cleanQuery("100 Main St, North Carolina", { name: "North Carolina", abbr: "NC" })).toBe("100 Main St");
    const all = await nc().search("100 Main St, North Carolina");
    expect(all[0]).toMatchObject({ label: "100 Main Street" });
  });

  test("its letters in the middle of an address are not a town: '100 main st nc raleigh'", async () => {
    expect((await nc().search("100 main st nc raleigh"))[0]).toMatchObject({ label: "100 Main Street", at: [-78.64, 35.78] });
    expect((await nc().search("100 main st, nc, durham"))[0]).toMatchObject({ label: "100 Main Street", at: [-78.9, 35.99] });
  });

  test("a state highway is found by its number: '2400 NC 54, Durham'", async () => {
    expect((await nc().search("2400 NC 54, Durham, NC 27713"))[0]).toMatchObject({ label: "2400 NC 54", kind: "address" });
    expect((await nc().search("2400 nc 54 durham"))[0]).toMatchObject({ label: "2400 NC 54" });
  });

  test("of two places with one name, the one in North Carolina comes before the one over the line", async () => {
    expect((await nc().search("Clover, NC"))[0].at).toEqual([-78.6, 35.9]);
  });

  test("the home state typed puts a village at home before a city over the line: 'Conway, NC'", async () => {
    expect((await nc().search("Conway"))[0]).toMatchObject({ kind: "city", at: [-79.05, 33.84] }); // nothing says which
    expect((await nc().search("Conway, NC"))[0]).toMatchObject({ kind: "village", at: [-77.23, 36.44] });
    expect((await nc().search("conway nc"))[0].at).toEqual([-77.23, 36.44]);
    expect((await nc().search("Conway, North Carolina"))[0].at).toEqual([-77.23, 36.44]);
    // the city is still offered, after it; and a place only over the line is still found
    expect((await nc().search("Conway, NC")).map((r) => r.kind)).toEqual(["village", "city"]);
    expect((await nc().search("Rock Hill, NC"))[0]).toMatchObject({ label: "Rock Hill" });
    // the neighbouring state typed finds the place there
    expect((await nc().search("Conway, SC"))[0]).toMatchObject({ kind: "city", at: [-79.05, 33.84] });
    expect((await nc().search("Rock Hill, SC"))[0]).toMatchObject({ label: "Rock Hill", detail: "City, York County" });
  });

  test("a street the register spells out is found by its numeral and by the word: '715 Ninth St', '715 9th St'", async () => {
    for (const q of ["715 Ninth St, Durham, NC 27705", "715 9th St, Durham", "715 ninth street durham"]) {
      const r = await nc().search(q);
      expect(r[0], q).toMatchObject({ label: "715 Ninth Street", detail: "Address, Durham, 27705", at: [-78.9229, 36.0082] });
      // the Census's estimate along the block comes after the mapped number
      expect(r[1], q).toMatchObject({ label: "715 9th Street", detail: "Address (approximate position), Durham, 27705" });
    }
  });
});

describe("New York: a state named like its biggest city", () => {
  const files: Record<string, unknown> = {
    "geocode/admin.json": {
      areas: [
        { names: ["New York", "New York County"], show: "New York County", also: ["NY", "New York State"] },
        { names: ["New York", "Kings County"], show: "Kings County", also: ["NY", "New York State"] },
      ],
    },
    "geocode/names/ne.json": [["New York", "city", -74.006, 40.7127, 900000, "", "", 0]],
    "geocode/addr/keys/5.json": { "5th": 2 },
    "geocode/addr/5th.json": [
      // Brooklyn's 5th Avenue is the longer street: only the town typed tells them apart
      ["5th Avenue", "Brooklyn, 11220", [["350", -73.9842, 40.672], ["352", -73.9841, 40.6719], ["354", -73.984, 40.6718]], [], 1],
      ["5th Avenue", "New York, 10016", [["350", -73.9849, 40.7484]], [], 0],
    ],
    "geocode/find/keys/e.json": { emp: 1 },
    "geocode/find/emp.json": [
      ["Empire Building", "Building", -74.0126, 40.7075, 3150, "New York", "", 0],
      ["Empire State Building", "Office", -73.986, 40.7485, 3060, "350 5th Avenue, New York", "ESB", 0],
    ],
    "geocode/find/keys/s.json": { sta: 1 },
    "geocode/find/sta.json": [["Empire State Building", "Office", -73.986, 40.7485, 3060, "350 5th Avenue, New York", "ESB", 0]],
    "geocode/find/keys/b.json": { bui: 1 },
    "geocode/find/bui.json": [
      ["Empire Building", "Building", -74.0126, 40.7075, 3150, "New York", "", 0],
      ["Empire State Building", "Office", -73.986, 40.7485, 3060, "350 5th Avenue, New York", "ESB", 0],
    ],
  };
  const ny = () =>
    geocoder(files, { postcode: "us-zip", locale: "en-US", find, admin: "geocode/admin.json", bbox: [-80.41, 40.0, -71.2, 45.15], state: { name: "New York", abbr: "NY" } });

  test("'…, New York' straight after an address is the city, not the state", async () => {
    const { cleanQuery } = await import("./geocode");
    const state = { name: "New York", abbr: "NY" };
    expect(cleanQuery("350 5th Ave, New York, NY 10118", state, true)).toBe("350 5th Ave, New York");
    expect(cleanQuery("350 5th Ave, New York, NY 10118", state)).toBe("350 5th Ave"); // no place of the state's name
    expect(cleanQuery("65 Niagara Square, Buffalo, New York", state, true)).toBe("65 Niagara Square, Buffalo"); // the state, after a town
    expect((await ny().search("350 5th Ave, New York, NY 10118"))[0]).toMatchObject({ label: "350 5th Avenue", at: [-73.9849, 40.7484] });
    expect((await ny().search("350 5th Ave, Brooklyn"))[0]).toMatchObject({ label: "350 5th Avenue", at: [-73.9842, 40.672] });
  });

  test("a name lacking a word typed with it isn't an exact match, though its state has the word", async () => {
    expect((await ny().search("Empire State Building"))[0]).toMatchObject({ label: "Empire State Building" });
    expect((await ny().search("Empire Building"))[0]).toMatchObject({ label: "Empire Building" });
  });
});

describe("California: a county named like a city in it", () => {
  const files: Record<string, unknown> = {
    "geocode/admin.json": { areas: [{ names: ["California", "Orange County"], show: "Orange County", also: ["CA"] }] },
    "geocode/names/or.json": [
      ["Orange", "city", -117.85, 33.787, 140000, "Santa Ana", "", 0],
      ["Orange County", "county", -117.754, 33.647, 80000, "", "", 0],
    ],
  };
  const ca = () => geocoder(files, { postcode: "us-zip", locale: "en-US", admin: "geocode/admin.json", bbox: [-125.1, 32.23, -113.5, 42.54], state: { name: "California", abbr: "CA" } });

  test("'Orange County' is the county, though the city of Orange is in it and ranks higher", async () => {
    expect((await ca().search("Orange County"))[0]).toMatchObject({ label: "Orange County" });
    expect((await ca().search("Orange"))[0]).toMatchObject({ label: "Orange" });
    expect((await ca().search("Orange, Orange County"))[0]).toMatchObject({ label: "Orange" }); // the place, then where it is
  });
});

describe("a district named like its town: the address with the number asked for", () => {
  // Belgium's arrondissements and Spain's provinces are named like their biggest town. A street in
  // the town itself counts most, but when its street hasn't the number asked for, the address
  // that has it, beside the town in that district, is the one meant (live corpus, 2026-12-09:
  // "Tervuursesteenweg 448, Mechelen" is in Hofstade; Mechelen's own Tervuursesteenweg has no 448)
  const files: Record<string, unknown> = {
    "geocode/admin.json": { areas: [{ names: ["Mechelen"], show: "Mechelen" }, { names: ["Valladolid"], show: "Valladolid" }] },
    "geocode/names/me.json": [["Mechelen", "city", 4.48, 51.03, 86000, "", "", 0]],
    "geocode/names/va.json": [["Valladolid", "city", -4.72, 41.65, 300000, "", "", 1]],
    "geocode/addr/keys/t.json": { ter: 1 },
    "geocode/addr/ter.json": [
      ["Tervuursesteenweg", "Mechelen, 2800", [["10", 4.485, 51.009]], [], 0],
      ["Tervuursesteenweg", "Hofstade, 1981", [["448", 4.488, 50.999]], [], 0],
    ],
    "geocode/addr/keys/d.json": { doc: 1 },
    "geocode/addr/doc.json": [
      ["Calle Doce de Octubre", "Valladolid, 47005", [["18", -4.71, 41.655]], [], 1],
      ["Calle Doce Octubre", "Arroyo de la Encomienda, 47195", [["18", -4.79, 41.62]], [], 1],
    ],
    "geocode/addr/keys/r.json": { rat: 1 },
    "geocode/addr/rat.json": [
      ["Rathausstraße", "Mechelen, 2800", [["1", 4.48, 51.03]], [], 0],
      // the same name in a village 9 km out: not the city's street running on
      ["Rathausstraße", "Bonheiden, 2820", [["5", 4.6, 51.09]], [], 0],
    ],
    "geocode/addr/keys/o.json": { oak: 1 },
    "geocode/addr/oak.json": [
      ["Oak Avenue", "Mechelen, 2800", [["2", 4.481, 51.031]], [], 0],
      ["Old Oak Avenue", "Hofstade, 1981", [["20", 4.49, 51.0]], [], 0],
    ],
    // Mechelen's Leuvensesteenweg has only block ranges (2-20); Hofstade's, 1.7 km on, a mapped 10
    // and ranges 200-400
    "geocode/addr/keys/l.json": { leu: 1 },
    "geocode/addr/leu.json": [
      ["Leuvensesteenweg", "Mechelen, 2800", [], [[2, 20, 4.478, 51.02, 4.482, 51.03]], 0],
      ["Leuvensesteenweg", "Hofstade, 1981", [["10", 4.485, 51.01]], [[200, 400, 4.485, 51.0, 4.487, 51.008]], 0],
    ],
    "geocode/pc/28.json": { "2800": [4.48, 51.03] },
    "geocode/pc/47.json": { "47003": [-4.727, 41.655] },
    "geocode/addr/keys/m.json": { mig: 1 },
    "geocode/addr/mig.json": [
      ["Plaza de San Miguel", "Valladolid, 47003", [["2", -4.727, 41.655]], [], 1],
      ["Plaza San Miguel", "Corcos, 47280", [["6", -4.694, 41.81]], [], 1],
    ],
  };
  const ES = { pattern: String.raw`\d{4,5}`, shard: 2, position: "before-town" as const, label: "Postcode" };
  const g = () => geocoder(files, { find, admin: "geocode/admin.json", postcode: "pattern", postcodeFormat: ES, language: "es" });

  test("the town's street hasn't the number: the address beside the town that has it", async () => {
    const r = await g().search("Tervuursesteenweg 448, Mechelen");
    expect(r[0], JSON.stringify(r)).toMatchObject({ label: "Tervuursesteenweg 448", kind: "address", at: [4.488, 50.999] });
    // a number the town's street has: the town's own, still
    expect((await g().search("Tervuursesteenweg 10, Mechelen"))[0]).toMatchObject({ at: [4.485, 51.009] });
  });

  test("not when the town's street has the number, even only along its block", async () => {
    // (Mechelen's 10 is placed from its ranges; Hofstade's is mapped, 1.7 km on)
    expect((await g().search("Leuvensesteenweg 10, Mechelen"))[0]).toMatchObject({ detail: expect.stringContaining("Mechelen") });
  });

  test("not an address whose own number is only placed along its block", async () => {
    // (300 is only in Hofstade's ranges: the town's street, which hasn't it, still first)
    expect((await g().search("Leuvensesteenweg 300, Mechelen"))[0]).toMatchObject({ kind: "street", detail: expect.stringContaining("Mechelen") });
  });

  test("not when the postcode typed is the town's", async () => {
    // (Hofstade's 448 is 1.5 km from Mechelen's street, but 1981 is not 2800)
    const r = await g().search("Tervuursesteenweg 448, 2800 Mechelen");
    expect(r[0], JSON.stringify(r)).toMatchObject({ kind: "street", detail: expect.stringContaining("Mechelen") });
  });

  test("not the same name far out, nor a worse name", async () => {
    // (the town's own street, which hasn't the number, before one 9 km away that has)
    expect((await g().search("Rathausstraße 5, Mechelen"))[0]).toMatchObject({ detail: expect.stringContaining("Mechelen") });
    // "Oak Ave" is not Old Oak Avenue, number or no
    expect((await g().search("Oak Avenue 20, Mechelen"))[0]).toMatchObject({ label: "Oak Avenue" });
  });

  test("both have the number: the town's own street first (a province named like its capital)", async () => {
    const r = await g().search("Calle Doce de Octubre 18, Valladolid");
    expect(r[0], JSON.stringify(r)).toMatchObject({ detail: "Address, Valladolid, 47005" });
  });

  test("not an address whose postcode isn't the one typed", async () => {
    const r = await g().search("Plaza San Miguel 6, 47003 Valladolid");
    expect(r[0].detail, JSON.stringify(r)).not.toContain("Corcos");
    // nor without one: Corcos has the number, but 17 km from the city's own square of that name
    expect((await g().search("Plaza San Miguel 6, Valladolid"))[0]).toMatchObject({ label: "Plaza de San Miguel" });
  });
});
