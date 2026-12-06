/**
 * Dutch search (the Netherlands, `geocode.postcode: "nl"`, `geocode.language: "nl"`): postcodes
 * "1012 LG" and their four-digit areas, the house number after the street ("Damrak 1"), streets
 * that are one compound word ("Kalverstraat"), and the country's names at the end of an address.
 */
import { describe, expect, test } from "vitest";
import { Geocoder, cleanQuery } from "./geocode";

const find = { find: "geocode/find/{key}.json", findKeys: "geocode/find/keys/{c}.json", addr: "geocode/addr/{key}.json", addrKeys: "geocode/addr/keys/{c}.json" };

function geocoder(files: Record<string, unknown>, opts: ConstructorParameters<typeof Geocoder>[2] = {}) {
  const fetchFn = (async (url: string) => {
    const body = files[String(url).replace("https://data.test/r/", "")];
    return { ok: body !== undefined, status: body === undefined ? 404 : 200, json: async () => body } as Response;
  }) as unknown as typeof fetch;
  return new Geocoder("https://data.test/r", fetchFn, opts);
}

const files: Record<string, unknown> = {
  "geocode/pc/1012.json": { "1012": [4.893, 52.373], "1012LG": [4.8945, 52.3755], "1012NX": [4.8915, 52.3702] },
  "geocode/pc/3511.json": { "3511": [5.115, 52.092], "3511AB": [5.111, 52.091] },
  "geocode/names/am.json": [["Amsterdam", "city", 4.8897, 52.374, 800000, "", "", 0]],
  "geocode/names/ut.json": [["Utrecht", "city", 5.1214, 52.0907, 300000, "", "", 1]],
  "geocode/admin.json": { areas: [{ names: ["Amsterdam"], show: "Noord-Holland" }, { names: ["Utrecht"], show: "Utrecht" }] },
  "geocode/addr/keys/d.json": { dam: 2 },
  "geocode/addr/dam.json": [
    ["Damrak", "Amsterdam, 1012", [["1", 4.8945, 52.3755], ["70", 4.8932, 52.3736]], [], 0],
    ["Damstraat", "Utrecht, 3511", [["2", 5.111, 52.091]], [], 1],
  ],
  "geocode/addr/keys/k.json": { kal: 1 },
  "geocode/addr/kal.json": [["Kalverstraat", "Amsterdam, 1012", [["92", 4.8915, 52.3702], ["92a", 4.8916, 52.3703]], [], 0]],
  "geocode/addr/keys/w.json": { wet: 1 },
  "geocode/addr/wet.json": [
    ["2e Weteringdwarsstraat", "Amsterdam, 1017", [["10", 4.8935, 52.3612], ["12", 4.8937, 52.3612]], [], 0],
    ["1e Weteringdwarsstraat", "Amsterdam, 1017", [["10", 4.8925, 52.3618]], [], 0],
  ],
  "geocode/addr/keys/a.json": { ams: 1 },
  "geocode/addr/ams.json": [["Amsterdamsestraatweg", "Utrecht, 3513", [["1", 5.1, 52.1]], [], 1]],
  "geocode/addr/keys/p.json": { pri: 1 },
  "geocode/addr/pri.json": [["Prins Hendrikkade", "Amsterdam, 1012", [["33", 4.9001, 52.3772]], [], 0]],
};
const opts = { postcode: "nl" as const, language: "nl" as const, locale: "en-GB" as const, find, admin: "geocode/admin.json", bbox: [3.3, 50.7, 7.3, 53.6] as [number, number, number, number] };
const nl = () => geocoder(files, opts);

describe("Dutch postcodes", () => {
  test("a full postcode, with or without the space, in either case", async () => {
    for (const q of ["1012 LG", "1012LG", "1012 lg", "1012lg"]) {
      expect((await nl().search(q))[0], q).toMatchObject({ label: "1012 LG", kind: "postcode", at: [4.8945, 52.3755] });
    }
  });

  test("a postcode and a house number, the Dutch shorthand: the postcode, not things numbered like the house", async () => {
    const files2 = { ...files, "geocode/find/keys/1.json": { "108": 1 }, "geocode/find/108.json": [["108", "poi", 4.53, 52.37, 100, "Zandvoort", "", 0]] };
    for (const q of ["1012 LG 108", "1012LG 1", "1012 lg 92a", "1012 LG 12-2"]) {
      const r = await geocoder(files2, opts).search(q);
      expect(r[0], q).toMatchObject({ label: "1012 LG", kind: "postcode", at: [4.8945, 52.3755] });
      expect(r.length, q).toBe(1);
    }
  });

  test("four digits are the postcode area", async () => {
    expect((await nl().search("1012"))[0]).toMatchObject({ label: "1012", detail: "Postcode area", kind: "postcode", at: [4.893, 52.373] });
  });

  test("a postcode that isn't there finds nothing rather than something else", async () => {
    expect(await nl().search("9999 ZZ")).toEqual([]);
  });

  test("UK grid references mean nothing here: 'SN 1012' is not a point in Wales", async () => {
    const r = await nl().search("SN 1012");
    expect(r.every((x) => x.kind !== "point")).toBe(true);
  });
});

describe("Dutch addresses", () => {
  test("the number after the street: 'Damrak 1, Amsterdam'", async () => {
    expect((await nl().search("Damrak 1, Amsterdam"))[0]).toMatchObject({ label: "Damrak 1", kind: "address", at: [4.8945, 52.3755] });
    expect((await nl().search("Damrak 70 Amsterdam"))[0]).toMatchObject({ label: "Damrak 70", kind: "address" });
  });

  test("a whole address as written on a letter: 'Damrak 1, 1012 LG Amsterdam, Nederland'", async () => {
    const r = await nl().search("Damrak 1, 1012 LG Amsterdam, Nederland");
    expect(r[0]).toMatchObject({ label: "Damrak 1", kind: "address", at: [4.8945, 52.3755] });
    expect(r.some((x) => x.kind === "postcode" && x.label === "1012 LG")).toBe(true);
  });

  test("a house letter: 'Kalverstraat 92a' and 'Kalverstraat 92 A'", async () => {
    expect((await nl().search("Kalverstraat 92a, Amsterdam"))[0]).toMatchObject({ label: "Kalverstraat 92a", at: [4.8916, 52.3703] });
    expect((await nl().search("Kalverstraat 92 A, Amsterdam"))[0]).toMatchObject({ label: "Kalverstraat 92a" });
  });

  test("a compound street name alone is a street: 'Kalverstraat'", async () => {
    expect((await nl().search("Kalverstraat"))[0]).toMatchObject({ label: "Kalverstraat", kind: "street" });
    expect((await nl().search("kalverstr"))[0]).toMatchObject({ label: "Kalverstraat" });
  });

  test("a street of two words: 'Prins Hendrikkade 33'", async () => {
    expect((await nl().search("Prins Hendrikkade 33"))[0]).toMatchObject({ label: "Prins Hendrikkade 33", kind: "address" });
  });

  test("the town after a street picks the right one: 'Damstraat 2, Utrecht'", async () => {
    expect((await nl().search("Damstraat 2, Utrecht"))[0]).toMatchObject({ label: "Damstraat 2", at: [5.111, 52.091] });
  });

  test("the country's names at the end are dropped", () => {
    for (const end of ["Nederland", "Netherlands", "The Netherlands", "NL", "Holland"]) {
      expect(cleanQuery(`Damrak 1, Amsterdam, ${end}`)).toBe("Damrak 1, Amsterdam");
    }
  });

  test("the number-first order still works", async () => {
    expect((await nl().search("1 Damrak, Amsterdam"))[0]).toMatchObject({ kind: "address", at: [4.8945, 52.3755] });
  });
});

describe("streets that start with an ordinal (Amsterdam's 1e, 2e, 3e …)", () => {
  test("'2e Weteringdwarsstraat 10' is number 10 on that street, not number 2", async () => {
    expect((await nl().search("2e Weteringdwarsstraat 10, Amsterdam"))[0]).toMatchObject({ label: "2e Weteringdwarsstraat 10", kind: "address", at: [4.8935, 52.3612] });
    expect((await nl().search("1e Weteringdwarsstraat 10"))[0]).toMatchObject({ label: "1e Weteringdwarsstraat 10", at: [4.8925, 52.3618] });
  });

  test("a house letter 'e' is not an ordinal: 'Kalverstraat 92e'", async () => {
    const files2 = { ...files, "geocode/addr/kal.json": [["Kalverstraat", "Amsterdam, 1012", [["92", 4.8915, 52.3702], ["92e", 4.8917, 52.3704]], [], 0]] };
    expect((await geocoder(files2, opts).search("kalverstraat 92e amsterdam"))[0]).toMatchObject({ label: "Kalverstraat 92e", at: [4.8917, 52.3704] });
  });

  test("the street alone", async () => {
    expect((await nl().search("2e Weteringdwarsstraat"))[0]).toMatchObject({ label: "2e Weteringdwarsstraat", kind: "street" });
  });
});

describe("a town's name is not a street", () => {
  test("'Amsterdam' is the city, with no street named after it in the way", async () => {
    const r = await nl().search("Amsterdam");
    expect(r[0]).toMatchObject({ label: "Amsterdam", kind: "city" });
    expect(r.some((x) => x.kind === "street")).toBe(false);
  });
});

describe("English regions are unchanged", () => {
  test("a number after a US highway's name is part of its name", async () => {
    const { splitAddress } = await import("./geocode");
    expect(splitAddress("NC Highway 54")).toBeNull();
  });
});
