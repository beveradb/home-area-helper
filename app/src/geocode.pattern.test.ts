/**
 * Postcodes for a country whose format its data describes (`geocode.postcode: "pattern"`,
 * `geocode.postcodeFormat`), and the country's own names at the end of an address
 * (`geocode.countryNames`): Australia's four digits last, Canada's "M5V 3L9" and its three-character
 * areas, Ireland's Eircode routing keys, France's five digits before the town.
 */
import { describe, expect, test } from "vitest";
import { Geocoder, dropCountry, postcodeInText, type PostcodeFormat } from "./geocode";

const find = { find: "geocode/find/{key}.json", findKeys: "geocode/find/keys/{c}.json", addr: "geocode/addr/{key}.json", addrKeys: "geocode/addr/keys/{c}.json" };

function geocoder(files: Record<string, unknown>, opts: ConstructorParameters<typeof Geocoder>[2] = {}) {
  const fetchFn = (async (url: string) => {
    const body = files[String(url).replace("https://data.test/r/", "")];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  return new Geocoder("https://data.test/r", fetchFn, opts);
}

const AU: PostcodeFormat = { pattern: "\\d{4}", shard: 2, position: "end", label: "Postcode" };
const CA: PostcodeFormat = { pattern: "[A-Z]\\d[A-Z](?:\\s?\\d[A-Z]\\d)?", shard: 3, areas: [3], position: "end", label: "Postal code", areaLabel: "Postal code area" };
const FR: PostcodeFormat = { pattern: "\\d{5}", shard: 2, position: "before-town", label: "Postcode" };

describe("postcodeInText", () => {
  test("the whole text", () => {
    expect(postcodeInText("2000", AU)).toEqual({ code: "2000", whole: true, rest: "" });
    expect(postcodeInText(" m5v 3l9 ", CA)).toMatchObject({ code: "m5v 3l9", whole: true });
    expect(postcodeInText("M5V", CA)).toMatchObject({ code: "M5V", whole: true });
  });
  test("last in an address, never the number it starts with", () => {
    expect(postcodeInText("12 Smith St, Sydney NSW 2000", AU)).toEqual({ code: "2000", whole: false, rest: "12 Smith St, Sydney NSW" });
    expect(postcodeInText("2000 Smith Street", AU)).toBeNull();
    expect(postcodeInText("1234 Main Road, Hobart", AU)).toBeNull();
    expect(postcodeInText("Flat 2, 1234 Main Road", AU)).toBeNull();
    expect(postcodeInText("301 Front St W, Toronto, ON M5V 2T6", CA)).toEqual({ code: "M5V 2T6", whole: false, rest: "301 Front St W, Toronto, ON" });
  });
  test("before the town", () => {
    expect(postcodeInText("12 rue de Rivoli, 75001 Paris", FR)).toEqual({ code: "75001", whole: false, rest: "12 rue de Rivoli, Paris" });
    expect(postcodeInText("12 rue de Rivoli 75001 Paris", FR)).toMatchObject({ code: "75001", rest: "12 rue de Rivoli Paris" });
    expect(postcodeInText("75001 Paris", FR)).toBeNull(); // nothing before it: read as text ("75001 Paris" finds Paris)
    expect(postcodeInText("12345 rue de Rivoli", FR)).toBeNull();
  });
});

test("the country's names are dropped from the end", () => {
  expect(dropCountry("1 Grafton Street, Dublin 2, Ireland", ["Ireland", "Éire", "Republic of Ireland"])).toBe("1 Grafton Street, Dublin 2");
  expect(dropCountry("Cork Ireland", ["Ireland"])).toBe("Cork");
  expect(dropCountry("Ireland", ["Ireland"])).toBe("Ireland");
  expect(dropCountry("New Ireland Road", ["Ireland"])).toBe("New Ireland Road");
  expect(dropCountry("Leeds", undefined)).toBe("Leeds");
});

const files: Record<string, unknown> = {
  "geocode/pc/20.json": { "2000": [151.207, -33.87], "2010": [151.215, -33.884] },
  "geocode/pc/M5V.json": { M5V: [-79.39, 43.644], M5V2T6: [-79.387, 43.6426], M5V3L9: [-79.3871, 43.6427] },
  "geocode/names/sy.json": [["Sydney", "city", 151.2093, -33.8688, 5000000, "", "", 0]],
  "geocode/names/sm.json": [["Smithfield", "suburb", 150.94, -33.85, 30000, "", "", 0]],
  "geocode/admin.json": { areas: [{ names: ["Sydney"], show: "New South Wales" }] },
  "geocode/addr/keys/s.json": { smi: 1 },
  "geocode/addr/smi.json": [["Smith Street", "Surry Hills, 2010", [["12", 151.21, -33.885]], [], 0]],
};
const au = () => geocoder(files, { postcode: "pattern", postcodeFormat: AU, countryNames: ["Australia"], locale: "en-GB", find, admin: "geocode/admin.json", bbox: [112, -44, 154, -10] });
const ca = () => geocoder(files, { postcode: "pattern", postcodeFormat: CA, countryNames: ["Canada"], locale: "en-GB", find, bbox: [-141, 41, -52, 84] });

describe("a pattern country's search", () => {
  test("a code alone", async () => {
    expect((await au().search("2000"))[0]).toMatchObject({ label: "2000", detail: "Postcode", kind: "postcode", at: [151.207, -33.87] });
    expect(await au().search("2999")).toEqual([]);
    expect((await ca().search("m5v 3l9"))[0]).toMatchObject({ label: "M5V 3L9", detail: "Postal code", at: [-79.3871, 43.6427] });
    expect((await ca().search("M5V3L9"))[0]).toMatchObject({ detail: "Postal code", at: [-79.3871, 43.6427] });
    expect((await ca().search("M5V"))[0]).toMatchObject({ label: "M5V", detail: "Postal code area", at: [-79.39, 43.644] });
  });
  test("a code in an address is dropped from it, and the address comes first", async () => {
    const r = await au().search("12 Smith Street, Surry Hills NSW 2010, Australia");
    expect(r[0]).toMatchObject({ kind: "address", label: "12 Smith Street" });
    expect(r[1]).toMatchObject({ kind: "postcode", label: "2010" });
  });
  test("a place and its code", async () => {
    const r = await au().search("Sydney 2000");
    expect(r.map((x) => x.kind)).toContain("postcode");
    expect(r.find((x) => x.kind === "city")).toMatchObject({ label: "Sydney" });
  });
  test("no UK reading of what's typed: no grid references, no outward codes", async () => {
    expect(await au().search("SW1A 1AA")).toEqual([]);
  });
});

test("a region with no postcode points reads no postcodes", async () => {
  const g = geocoder(files, { postcode: "none", locale: "en-GB", find, bbox: [112, -44, 154, -10] });
  expect((await g.search("Sydney"))[0]).toMatchObject({ label: "Sydney" });
  expect(await g.search("SW1A 1AA")).toEqual([]);
});
