/**
 * Postcodes for a country whose format its data describes (`geocode.postcode: "pattern"`,
 * `geocode.postcodeFormat`), and the country's own names at the end of an address
 * (`geocode.countryNames`): Australia's four digits last, Canada's "M5V 3L9" and its three-character
 * areas, Ireland's Eircode routing keys, France's five digits before the town.
 */
import { describe, expect, test } from "vitest";
import { tidySpanish, Geocoder, dropCountry, postcodeInText, tidyAustrian, tidyPolish, tidyItalian, tidySingapore, normalise, type PostcodeFormat } from "./geocode";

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
    expect(postcodeInText("75001 Paris", FR)).toEqual({ code: "75001", whole: false, rest: "Paris" });
    expect(postcodeInText("Calle Mayor 3, Madrid 28013", { ...FR, position: "end" })).toMatchObject({ code: "28013", rest: "Calle Mayor 3, Madrid" });
    // a candidate only: the search then looks the code up, and leaves the text alone when there is no such code
    expect(postcodeInText("12345 rue de Rivoli", FR)).toMatchObject({ code: "12345", rest: "rue de Rivoli" });
    expect(postcodeInText("12 rue de Rivoli", FR)).toBeNull();
  });
});

test("the country's names are dropped from the end", () => {
  expect(dropCountry("1 Grafton Street, Dublin 2, Ireland", ["Ireland", "Éire", "Republic of Ireland"])).toBe("1 Grafton Street, Dublin 2");
  expect(dropCountry("Cork Ireland", ["Ireland"])).toBe("Cork");
  expect(dropCountry("Ireland", ["Ireland"])).toBe("Ireland");
  expect(dropCountry("New Ireland Road", ["Ireland"])).toBe("New Ireland Road");
  expect(dropCountry("Leeds", undefined)).toBe("Leeds");
  expect(dropCountry("Place de Belgique", ["Belgique", "Belgium"])).toBe("Place de Belgique");
  expect(dropCountry("Place de Belgique, Bruxelles, Belgique", ["Belgique", "Belgium"])).toBe("Place de Belgique, Bruxelles");
  expect(dropCountry("Belfast, Northern Ireland", ["Ireland", "Northern Ireland"])).toBe("Belfast");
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
  test("the state before the code is dropped with it", async () => {
    const g = geocoder(files, { postcode: "pattern", postcodeFormat: AU, countryNames: ["Australia", "NSW", "New South Wales"], locale: "en-GB", find, admin: "geocode/admin.json", bbox: [112, -44, 154, -10] });
    const r = await g.search("12 Smith Street, Surry Hills NSW 2010");
    expect(r[0]).toMatchObject({ kind: "address", label: "12 Smith Street" });
    expect((await g.search("Sydney NSW"))[0]).toMatchObject({ label: "Sydney", kind: "city" });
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

describe("other languages' addresses (geocode.language)", () => {
  const nordic: Record<string, unknown> = {
    "geocode/addr/keys/s.json": { sto: 1 },
    "geocode/addr/sto.json": [["Storgata", "Oslo, 0184", [["5", 10.752, 59.914], ["5b", 10.7521, 59.9141]], [], 0]],
    "geocode/addr/keys/r.json": { riv: 1 },
    "geocode/addr/riv.json": [["Rue de Rivoli", "Paris, 75001", [["12", 2.3572, 48.8556]], [], 0]],
    "geocode/addr/keys/m.json": { may: 1 },
    "geocode/addr/may.json": [["Calle Mayor", "Madrid, 28013", [["3", -3.7065, 40.4165]], [], 0]],
  };
  const base = { locale: "en-GB" as const, find, bbox: [-10, 35, 30, 72] as [number, number, number, number] };
  test("Norwegian: the number after the street, a street as one word", async () => {
    const no = geocoder(nordic, { ...base, postcode: "pattern", postcodeFormat: { pattern: "\\d{4}", shard: 2, position: "before-town", label: "Postcode" }, language: "nb" });
    expect((await no.search("Storgata 5"))[0]).toMatchObject({ kind: "address", label: "Storgata 5", at: [10.752, 59.914] });
    expect((await no.search("Storgata 5B, Oslo"))[0]).toMatchObject({ kind: "address", label: "Storgata 5b" });
    expect((await no.search("storgata"))[0]).toMatchObject({ kind: "street", label: "Storgata" });
  });
  test("French: the number first, the kind of street first", async () => {
    const fr = geocoder(nordic, { ...base, postcode: "none", language: "fr" });
    expect((await fr.search("12 rue de Rivoli, Paris"))[0]).toMatchObject({ kind: "address", label: "12 Rue de Rivoli" });
    expect((await fr.search("rue de rivoli"))[0]).toMatchObject({ kind: "street", label: "Rue de Rivoli" });
  });
  test("Belgium: Dutch and French street names in one region, the number after in both", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/b.json": { bon: 1 },
      "geocode/addr/bon.json": [["Bondgenotenlaan", "Leuven, 3000", [["20A", 4.7036, 50.8797]], [], 0]],
      "geocode/addr/keys/l.json": { loi: 1 },
      "geocode/addr/loi.json": [["Rue de la Loi", "Bruxelles, 1000", [["16", 4.3665, 50.8455]], [], 0]],
      "geocode/pc/30.json": { "3000": [4.7, 50.88] },
    };
    const be = geocoder(files, { ...base, postcode: "pattern", postcodeFormat: { pattern: "\\d{4}", shard: 2, position: "before-town", label: "Postcode" }, language: "be", countryNames: ["Belgium", "België", "Belgique"] });
    expect((await be.search("Bondgenotenlaan 20A, 3000 Leuven, België"))[0]).toMatchObject({ kind: "address", label: "Bondgenotenlaan 20A" });
    expect((await be.search("bondgenotenlaan"))[0]).toMatchObject({ kind: "street", label: "Bondgenotenlaan" });
    expect((await be.search("Rue de la Loi 16, Bruxelles"))[0]).toMatchObject({ kind: "address", label: "Rue de la Loi 16" });
    expect((await be.search("rue de la loi"))[0]).toMatchObject({ kind: "street", label: "Rue de la Loi" });
    expect((await be.search("3000 Leuven")).map((r) => r.kind)).toContain("postcode");
  });
  test("a comma after the house number is no break (Luxembourg, France)", async () => {
    const fr = geocoder(nordic, { ...base, postcode: "none", language: "fr" });
    expect((await fr.search("12, rue de Rivoli, Paris"))[0]).toMatchObject({ kind: "address", label: "12 Rue de Rivoli" });
  });
  test("Czech: the number after the street; of \"1896/46\" the second is the number on the street", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/v.json": { vin: 1 },
      "geocode/addr/vin.json": [["Vinohradská", "Praha, 12000", [["46", 14.4414, 50.0769], ["12", 14.4345, 50.0786]], [], 0]],
    };
    const cz = geocoder(files, { ...base, postcode: "none", language: "cs" });
    expect((await cz.search("Vinohradská 12, Praha"))[0]).toMatchObject({ kind: "address", label: "Vinohradská 12" });
    expect((await cz.search("Vinohradská 1896/46, Praha"))[0]).toMatchObject({ kind: "address", label: "Vinohradská 46", at: [14.4414, 50.0769] });
  });
  test("German: the number after the street, \"Str.\" for Straße, ß typed as ss", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/h.json": { hau: 1 },
      "geocode/addr/hau.json": [["Hauptstraße", "Heidelberg, 69117", [["120", 8.6985, 49.4116], ["12a", 8.7001, 49.4119]], [], 0]],
      "geocode/addr/keys/b.json": { ber: 1 },
      "geocode/addr/ber.json": [["Berliner Straße", "Potsdam, 14467", [["5", 13.0702, 52.4031]], [], 0]],
    };
    const de = geocoder(files, { ...base, postcode: "pattern", postcodeFormat: FR, language: "de", countryNames: ["Deutschland", "Germany"] });
    expect((await de.search("Hauptstraße 120, 69117 Heidelberg"))[0]).toMatchObject({ kind: "address", label: "Hauptstraße 120", at: [8.6985, 49.4116] });
    expect((await de.search("Hauptstr. 120, Heidelberg"))[0]).toMatchObject({ kind: "address", label: "Hauptstraße 120" });
    expect((await de.search("hauptstrasse 12a heidelberg"))[0]).toMatchObject({ kind: "address", label: "Hauptstraße 12a" });
    expect((await de.search("Berliner Str. 5, Potsdam, Deutschland"))[0]).toMatchObject({ kind: "address", label: "Berliner Straße 5" });
    expect((await de.search("Berliner Str 5"))[0]).toMatchObject({ kind: "address", label: "Berliner Straße 5" });
    expect((await de.search("hauptstraße"))[0]).toMatchObject({ kind: "street", label: "Hauptstraße" });
  });
  test("Switzerland: German, French and Italian streets, the number after in all three; \"Str.\" and \"Av.\" written out", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/b.json": { bah: 1 },
      "geocode/addr/bah.json": [["Bahnhofstrasse", "Zürich, 8001", [["12", 8.5393, 47.3721]], [], 0]],
      "geocode/addr/keys/r.json": { rho: 1 },
      "geocode/addr/rho.json": [["Rue du Rhône", "Genève, 1204", [["8", 6.1466, 46.2037]], [], 0]],
      "geocode/addr/keys/n.json": { nas: 1 },
      "geocode/addr/nas.json": [["Via Nassa", "Lugano, 6900", [["5", 8.9511, 46.0036]], [], 0]],
      "geocode/addr/keys/g.json": { gar: 1 },
      "geocode/addr/gar.json": [["Avenue de la Gare", "Lausanne, 1003", [["5", 6.6302, 46.5181]], [], 0]],
      "geocode/pc/80.json": { "8001": [8.54, 47.37] },
    };
    const ch = geocoder(files, { ...base, postcode: "pattern", postcodeFormat: { pattern: "\\d{4}", shard: 2, position: "before-town", label: "Postcode" }, language: "ch", countryNames: ["Switzerland", "Schweiz", "Suisse", "Svizzera", "CH"] });
    expect((await ch.search("Bahnhofstrasse 12, 8001 Zürich, Schweiz"))[0]).toMatchObject({ kind: "address", label: "Bahnhofstrasse 12" });
    expect((await ch.search("Bahnhofstr. 12, Zürich"))[0]).toMatchObject({ kind: "address", label: "Bahnhofstrasse 12" });
    expect((await ch.search("Rue du Rhône 8, 1204 Genève"))[0]).toMatchObject({ kind: "address", label: "Rue du Rhône 8" });
    expect((await ch.search("rue du rhone"))[0]).toMatchObject({ kind: "street", label: "Rue du Rhône" });
    expect((await ch.search("Via Nassa 5, 6900 Lugano"))[0]).toMatchObject({ kind: "address", label: "Via Nassa 5" });
    expect((await ch.search("Av. de la Gare 5, Lausanne"))[0]).toMatchObject({ kind: "address", label: "Avenue de la Gare 5" });
    expect((await ch.search("8001 Zürich")).map((r) => r.kind)).toContain("postcode");
  });
  test("Austria: Vienna's flat parts after the number left out (\"12/3/14\", \"Top 5\", \"Stiege 2\"), \"Str.\" and \"g.\" written out, \"A-1070\"", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/n.json": { neu: 1 },
      "geocode/addr/neu.json": [["Neubaugasse", "Wien, 1070", [["12", 16.3493, 48.2003], ["12a", 16.3494, 48.2005]], [], 0]],
      "geocode/addr/keys/m.json": { mar: 1 },
      "geocode/addr/mar.json": [["Mariahilfer Straße", "Wien, 1060", [["45", 16.3515, 48.1985]], [], 0]],
      "geocode/addr/keys/s.json": { ste: 1 },
      "geocode/addr/ste.json": [["Stephansplatz", "Wien, 1010", [["1", 16.3726, 48.2087]], [], 0]],
      "geocode/pc/10.json": { "1070": [16.35, 48.2], "1010": [16.37, 48.21] },
    };
    const at = geocoder(files, { ...base, postcode: "pattern", postcodeFormat: { pattern: "\\d{4}", shard: 2, position: "before-town", label: "Postcode" }, language: "at", countryNames: ["Austria", "Österreich", "AT"] });
    expect((await at.search("Neubaugasse 12/3/14, 1070 Wien"))[0]).toMatchObject({ kind: "address", label: "Neubaugasse 12", at: [16.3493, 48.2003] });
    expect((await at.search("Neubaugasse 12/Stiege 2/Top 5, Wien"))[0]).toMatchObject({ kind: "address", label: "Neubaugasse 12" });
    expect((await at.search("Neubaugasse 12a, Top 3, 1070 Wien, Österreich"))[0]).toMatchObject({ kind: "address", label: "Neubaugasse 12a" });
    expect((await at.search("Neubaug. 12, A-1070 Wien"))[0]).toMatchObject({ kind: "address", label: "Neubaugasse 12" });
    expect((await at.search("Mariahilfer Str. 45, Wien"))[0]).toMatchObject({ kind: "address", label: "Mariahilfer Straße 45" });
    expect((await at.search("mariahilfer strasse 45 tür 7"))[0]).toMatchObject({ kind: "address", label: "Mariahilfer Straße 45" });
    expect((await at.search("Stephansplatz 1, 1010 Wien"))[0]).toMatchObject({ kind: "address", label: "Stephansplatz 1" });
    expect((await at.search("neubaugasse"))[0]).toMatchObject({ kind: "street", label: "Neubaugasse" });
    expect((await at.search("1070 Wien")).map((r) => r.kind)).toContain("postcode");
  });
  test("tidyAustrian", () => {
    expect(tidyAustrian("Neubaugasse 12/3/14, 1070 Wien")).toBe("Neubaugasse 12, 1070 Wien");
    expect(tidyAustrian("Hauptstraße 5/2/7")).toBe("Hauptstraße 5");
    expect(tidyAustrian("Stock-im-Eisen-Platz 3")).toBe("Stock-im-Eisen-Platz 3");
    expect(tidyAustrian("A-6020 Innsbruck")).toBe("6020 Innsbruck");
  });
  test("tidySingapore", () => {
    expect(tidySingapore("Blk 123 Ang Mo Kio Ave 6 #05-67 Singapore 560123")).toBe("123 Ang Mo Kio Ave 6, 560123");
    expect(tidySingapore("Block 338B Yishun Avenue 6")).toBe("338B Yishun Avenue 6");
    expect(tidySingapore("blk 18 jln bt merah #10-235")).toBe("18 jln bt merah");
    expect(tidySingapore("S(529510)")).toBe("529510");
    expect(tidySingapore("Singapore 018956")).toBe("018956");
    expect(tidySingapore("10 Bayfront Avenue, Singapore")).toBe("10 Bayfront Avenue");
    expect(tidySingapore("Tampines")).toBe("Tampines");
  });
  test("Singapore: Blk, units, short street words and postal codes", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/m.json": { mer: 1 },
      "geocode/addr/mer.json": [["Jalan Bukit Merah", "Bukit Merah, 160018", [["18", 103.8272, 1.2862]], [], 0]],
      "geocode/addr/keys/a.json": { ang: 1 },
      "geocode/addr/ang.json": [["Ang Mo Kio Avenue 6", "Ang Mo Kio, 560123", [["123", 103.8448, 1.3705]], [], 0]],
      "geocode/pc/56.json": { "560123": [103.8448, 1.3705] },
    };
    const sg = geocoder(files, { ...base, postcode: "pattern", postcodeFormat: { pattern: "\\d{6}", shard: 2, position: "end", label: "Postal code" }, language: "sg", countryNames: ["Singapore", "SG"] });
    expect((await sg.search("Blk 123 Ang Mo Kio Ave 6 #05-67 Singapore 560123"))[0]).toMatchObject({ kind: "address", label: "123 Ang Mo Kio Avenue 6" });
    expect((await sg.search("blk 18 jln bt merah"))[0]).toMatchObject({ kind: "address", label: "18 Jalan Bukit Merah" });
    expect((await sg.search("Singapore 560123"))[0]).toMatchObject({ kind: "postcode", label: "560123" });
    expect((await sg.search("S(560123)"))[0]).toMatchObject({ kind: "postcode", label: "560123" });
  });
  test("Austria: \"g.\" is Gasse only before a number", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/n.json": { neu: 1 },
      "geocode/addr/neu.json": [["Neubaugasse", "Wien, 1070", [["12", 16.3493, 48.2003]], [], 0]],
      "geocode/addr/keys/g.json": { get: 1 },
      "geocode/addr/get.json": [["Getreidegasse", "Salzburg, 5020", [["9", 13.0431, 47.8001]], [], 0]],
    };
    const at = geocoder(files, { ...base, postcode: "pattern", postcodeFormat: { pattern: "\\d{4}", shard: 2, position: "before-town", label: "Postcode" }, language: "at", countryNames: ["Austria", "Österreich", "AT"] });
    expect((await at.search("Neubaug. 12, 1070 Wien"))[0]).toMatchObject({ kind: "address", label: "Neubaugasse 12" });
    expect((await at.search("Getreidegasse 9, 5020 Salzburg."))[0]).toMatchObject({ kind: "address", label: "Getreidegasse 9" });
    expect(tidyAustrian("Innrain 52, Stiege 1, Top 12, 6020 Innsbruck")).toBe("Innrain 52, 6020 Innsbruck");
  });
  test("tidyItalian", () => {
    expect(tidyItalian("Via Roma, 12, 20121 Milano MI")).toBe("Via Roma 12, 20121 Milano");
    expect(tidyItalian("V.le Monza 140, Milano (MI)")).toBe("Viale Monza 140, Milano");
    expect(tidyItalian("P.zza del Duomo n. 1, Milano")).toBe("Piazza del Duomo 1, Milano");
    expect(tidyItalian("C.so Buenos Aires civico 33")).toBe("Corso Buenos Aires 33");
    expect(tidyItalian("Via Garibaldi 12 rosso, Genova")).toBe("Via Garibaldi 12r, Genova");
    expect(tidyItalian("Via Garibaldi 12/r, 16124 Genova GE")).toBe("Via Garibaldi 12r, 16124 Genova");
    expect(tidyItalian("Via dei Mille 5 scala B int. 4, Napoli")).toBe("Via dei Mille 5, Napoli");
    expect(tidyItalian("Località Pian di Sco snc, 52020 Castelfranco Piandiscò AR")).toBe("Località Pian di Sco, 52020 Castelfranco Piandiscò");
    expect(tidyItalian("Via XX Settembre 4, Roma")).toBe("Via XX Settembre 4, Roma");
    // two letters that aren't a province stay ("Bari", "Lo")
    expect(tidyItalian("Via Napoli 3, Sant'Angelo Lodigiano LO")).toBe("Via Napoli 3, Sant'Angelo Lodigiano");
    expect(tidyItalian("Corso Italia 1, Pisa")).toBe("Corso Italia 1, Pisa");
  });
  test("Italy: the number after the street, the province's letters and \"n.\" dropped", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/r.json": { rom: 1 },
      "geocode/addr/rom.json": [["Via Roma", "Milano, 20121", [["12", 9.19, 45.466]], [], 0]],
      "geocode/addr/keys/m.json": { mon: 1 },
      "geocode/addr/mon.json": [["Viale Monza", "Milano, 20127", [["140", 9.226, 45.5]], [], 0]],
    };
    const it = geocoder(files, { ...base, postcode: "pattern", postcodeFormat: { pattern: "\\d{5}", shard: 2, position: "before-town", label: "Postcode" }, language: "it", countryNames: ["Italy", "Italia", "IT"] });
    expect((await it.search("Via Roma, 12, 20121 Milano MI"))[0]).toMatchObject({ kind: "address", label: "Via Roma 12" });
    expect((await it.search("via roma n. 12 milano"))[0]).toMatchObject({ kind: "address", label: "Via Roma 12" });
    expect((await it.search("V.le Monza 140, Milano (MI), Italia"))[0]).toMatchObject({ kind: "address", label: "Viale Monza 140" });
  });
  test("Mexico: Spanish streets, \"No.\" or \"#\" before the number, the colonia and the postcode before the town", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/i.json": { ins: 1 },
      "geocode/addr/ins.json": [["Avenida Insurgentes Sur", "Benito Juárez, 03940", [["1602", -99.1789, 19.3715]], [], 0]],
      "geocode/addr/keys/m.json": { may: 1 },
      "geocode/addr/may.json": [["Calle 5 de Mayo", "Cuauhtémoc, 06000", [["12", -99.1366, 19.4344]], [], 0]],
      "geocode/addr/keys/o.json": { obr: 1 },
      "geocode/addr/obr.json": [["Avenida Álvaro Obregón", "Cuauhtémoc, 06700", [["123", -99.16, 19.42]], [], 0]],
      "geocode/addr/keys/v.json": { val: 1 },
      "geocode/addr/val.json": [["Privada Valle Dorado", "Zapopan, 45010", [["14", -103.41, 20.68]], [], 0]],
      "geocode/addr/keys/t.json": { tla: 1 },
      "geocode/addr/tla.json": [["Calzada de Tlalpan", "Coyoacán, 04420", [["3000", -99.1416, 19.3394]], [], 0]],
      "geocode/pc/06.json": { "06700": [-99.1634, 19.4181] },
    };
    const mx = geocoder(files, { ...base, postcode: "pattern", postcodeFormat: { pattern: "\\d{5}", shard: 2, position: "before-town", label: "Postcode" }, language: "es", countryNames: ["México", "Mexico", "Méx", "MX", "Estados Unidos Mexicanos"] });
    const first = async (q: string) => (await mx.search(q))[0];
    expect(await first("Av. Insurgentes Sur 1602, Col. Crédito Constructor, 03940 Ciudad de México, CDMX")).toMatchObject({ kind: "address", label: "Avenida Insurgentes Sur 1602" });
    // a street named after a date: the door number is the last number
    expect(await first("Calle 5 de Mayo No. 12, Centro, Cuauhtémoc")).toMatchObject({ kind: "address", label: "Calle 5 de Mayo 12" });
    expect(await first("calle 5 de mayo 12 cuauhtemoc")).toMatchObject({ kind: "address", label: "Calle 5 de Mayo 12" });
    expect(await first("Calle 5 de Mayo # 12 Int. 3, Col. Centro, C.P. 06000, Ciudad de México")).toMatchObject({ kind: "address", label: "Calle 5 de Mayo 12" });
    expect(await first("Av. Álvaro Obregón No. 123 Depto. 302, Col. Roma Norte, C.P. 06700, CDMX")).toMatchObject({ kind: "address", label: "Avenida Álvaro Obregón 123" });
    expect(await first("5 de Mayo #12, Cuauhtémoc")).toMatchObject({ kind: "address", label: "Calle 5 de Mayo 12" });
    expect(await first("Álvaro Obregón 123 Int. 4, Roma Norte, 06700 CDMX, México")).toMatchObject({ kind: "address", label: "Avenida Álvaro Obregón 123" });
    expect(await first("Priv. Valle Dorado 14, Zapopan, Jal.")).toMatchObject({ kind: "address", label: "Privada Valle Dorado 14" });
    expect(await first("Calz. de Tlalpan 3000, Coyoacán")).toMatchObject({ kind: "address", label: "Calzada de Tlalpan 3000" });
    expect((await mx.search("06700 Ciudad de México")).map((r) => r.kind)).toContain("postcode");
  });
  test("Estonian: the number after the street; \"tn\" left off, \"maantee\" and \"puiestee\" short, as the index writes them", async () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/u.json": { uus: 1 },
      "geocode/addr/uus.json": [["Uus", "Tallinn, 10111", [["15", 24.7489, 59.4381], ["7", 24.7481, 59.4373]], [], 0]],
      "geocode/addr/keys/n.json": { nar: 1 },
      "geocode/addr/nar.json": [["Narva mnt", "Tallinn, 10117", [["5", 24.7601, 59.4371]], [], 0]],
      "geocode/addr/keys/e.json": { est: 1 },
      "geocode/addr/est.json": [["Estonia pst", "Tallinn, 10145", [["9", 24.7486, 59.4346]], [], 0]],
      "geocode/pc/10.json": { "10111": [24.74, 59.437] },
      "geocode/addr/keys/l.json": { lag: 1 },
      "geocode/addr/lag.json": [["Lagle aiandusühistu", "Kibuna, 76313", [["9", 24.2789, 59.2108]], [], 0]],
    };
    const ee = geocoder(files, { ...base, postcode: "pattern", postcodeFormat: FR, language: "et", countryNames: ["Estonia", "Eesti", "EE"] });
    expect((await ee.search("Uus tn 15, 10111 Tallinn"))[0]).toMatchObject({ kind: "address", label: "Uus 15", at: [24.7489, 59.4381] });
    expect((await ee.search("Uus tänav 7, Tallinn, Eesti"))[0]).toMatchObject({ kind: "address", label: "Uus 7" });
    expect((await ee.search("Narva maantee 5"))[0]).toMatchObject({ kind: "address", label: "Narva mnt 5" });
    expect((await ee.search("Narva mnt 5, Tallinn"))[0]).toMatchObject({ kind: "address", label: "Narva mnt 5" });
    expect((await ee.search("Estonia puiestee 9"))[0]).toMatchObject({ kind: "address", label: "Estonia pst 9" });
    expect((await ee.search("10111 Tallinn")).map((r) => r.kind)).toContain("postcode");
    expect((await ee.search("Lagle AÜ 9, Kibuna"))[0]).toMatchObject({ kind: "address", label: "Lagle aiandusühistu 9" });
  });
  test("a Mexican unit word must end before what follows: Spanish towns starting Torre, Local, Int… keep their name", () => {
    expect(tidySpanish("Calle Mayor 12, Torrevieja")).toContain("Torrevieja");
    expect(tidySpanish("Calle Mayor 12, Torrent")).toContain("Torrent");
    expect(tidySpanish("Calle Mayor 5 Torres")).toContain("Torres");
    expect(tidySpanish("Av. Álvaro Obregón No. 123 Depto. 302, Roma Norte")).not.toMatch(/302/);
    expect(tidySpanish("Calle 5 de Mayo 12 Int. 3")).not.toMatch(/Int/i);
    expect(tidySpanish("Calle 5 de Mayo 12 Torre B")).not.toMatch(/Torre/);
  });
  describe("Poland: the kind of street first and short, the number after, the flat after a slash or \"m.\"", () => {
    const files: Record<string, unknown> = {
      "geocode/addr/keys/m.json": { mar: 1, maj: 1 },
      // the register leaves "ul." off
      "geocode/addr/mar.json": [["Marszałkowska", "Warszawa, 00-001", [["10", 21.0122, 52.2297], ["12", 21.0123, 52.2299]], [], 0]],
      // a street named after a date ("ul. 3 Maja")
      "geocode/addr/maj.json": [["3 Maja", "Rzeszów, 35-030", [["12", 22.0047, 50.0375]], [], 0]],
      "geocode/addr/keys/j.json": { jer: 1 },
      "geocode/addr/jer.json": [["Aleje Jerozolimskie", "Warszawa, 00-024", [["44", 21.0101, 52.2318]], [], 0]],
      "geocode/addr/keys/d.json": { def: 1, dlu: 1 },
      "geocode/addr/def.json": [["Plac Defilad", "Warszawa, 00-901", [["1", 21.0067, 52.2319]], [], 0]],
      "geocode/addr/dlu.json": [["Długa", "Gdańsk, 80-827", [["5", 18.6522, 54.3489]], [], 0]],
      "geocode/addr/keys/t.json": { tys: 1 },
      "geocode/addr/tys.json": [["Osiedle Tysiąclecia", "Katowice, 40-871", [["12", 18.9758, 50.2741]], [], 0]],
      "geocode/addr/keys/g.json": { glo: 1 },
      "geocode/addr/glo.json": [["Rynek Główny", "Kraków, 31-042", [["1", 19.9373, 50.0619]], [], 0]],
      "geocode/addr/keys/r.json": { ryn: 1 },
      "geocode/addr/ryn.json": [["Rynek", "Wrocław, 50-106", [["5", 17.0326, 51.1098]], [], 0]],
      "geocode/addr/keys/z.json": { zol: 1 },
      "geocode/addr/zol.json": [["Żółkiewskiego", "Łódź, 90-001", [["7", 19.4559, 51.7592]], [], 0]],
      "geocode/addr/keys/n.json": { nie: 1 },
      // two streets of one name in one town, of two kinds
      "geocode/addr/nie.json": [
        ["Aleja Niepodległości", "Warszawa, 02-653", [["5", 21.0111, 52.2001]], [], 0],
        ["Niepodległości", "Warszawa, 02-653", [["5", 21.0505, 52.1502]], [], 0],
      ],
      "geocode/pc/00.json": { "00001": [21.012, 52.23] },
    };
    const pl = () =>
      geocoder(files, { ...base, postcode: "pattern", postcodeFormat: { pattern: "\\d{2}-?\\d{3}", shard: 2, position: "before-town", label: "Postcode" }, language: "pl", countryNames: ["Polska", "Poland", "PL"] });
    const first = async (q: string) => (await pl().search(q))[0];
    test("\"ul.\" or \"ulica\", which the index leaves off", async () => {
      expect(await first("ul. Marszałkowska 10, 00-001 Warszawa")).toMatchObject({ kind: "address", label: "Marszałkowska 10", at: [21.0122, 52.2297] });
      expect(await first("ulica Marszałkowska 12, Warszawa")).toMatchObject({ kind: "address", label: "Marszałkowska 12" });
      expect(await first("ul Marszałkowska 12")).toMatchObject({ kind: "address", label: "Marszałkowska 12" });
      expect(await first("Marszałkowska 10, Warszawa, Polska")).toMatchObject({ kind: "address", label: "Marszałkowska 10" });
      expect(await first("ul. Marszałkowska")).toMatchObject({ kind: "street", label: "Marszałkowska" });
    });
    test("the flat after the house number: \"10/12\", \"10 m. 12\", \"10 m 12\", \"10 lok. 3\"", async () => {
      for (const q of ["Marszałkowska 10/12, Warszawa", "ul. Marszałkowska 10 m. 12", "Marszałkowska 10 m 12, 00-001 Warszawa", "ul. Marszałkowska 10 lok. 3, Warszawa", "ul. Marszałkowska 10/3, 00-001 Warszawa, Poland"])
        expect(await first(q), q).toMatchObject({ kind: "address", label: "Marszałkowska 10", at: [21.0122, 52.2297] });
    });
    test("\"al.\", \"pl.\", \"os.\": the index's name in full, or typed in full, or left off", async () => {
      expect(await first("al. Jerozolimskie 44, Warszawa")).toMatchObject({ kind: "address", label: "Aleje Jerozolimskie 44" });
      expect(await first("Aleje Jerozolimskie 44, 00-024 Warszawa")).toMatchObject({ kind: "address", label: "Aleje Jerozolimskie 44" });
      expect(await first("Jerozolimskie 44, Warszawa")).toMatchObject({ kind: "address", label: "Aleje Jerozolimskie 44" });
      expect(await first("aleja jerozolimskie 44")).toMatchObject({ kind: "address", label: "Aleje Jerozolimskie 44" });
      expect(await first("pl. Defilad 1, Warszawa")).toMatchObject({ kind: "address", label: "Plac Defilad 1" });
      expect(await first("plac defilad 1")).toMatchObject({ kind: "address", label: "Plac Defilad 1" });
      expect(await first("os. Tysiąclecia 12, Katowice")).toMatchObject({ kind: "address", label: "Osiedle Tysiąclecia 12" });
      expect(await first("osiedle tysiaclecia 12")).toMatchObject({ kind: "address", label: "Osiedle Tysiąclecia 12" });
      expect(await first("al. jerozolimskie")).toMatchObject({ kind: "street", label: "Aleje Jerozolimskie" });
    });
    test("the kind typed picks between two streets of one name", async () => {
      expect(await first("al. Niepodległości 5, Warszawa")).toMatchObject({ label: "Aleja Niepodległości 5", at: [21.0111, 52.2001] });
      expect(await first("ul. Niepodległości 5, Warszawa")).toMatchObject({ label: "Niepodległości 5", at: [21.0505, 52.1502] });
      expect(await first("Niepodległości 5, Warszawa")).toMatchObject({ label: "Niepodległości 5", at: [21.0505, 52.1502] });
    });
    test("\"Rynek\" is part of a street's name, and a name on its own", async () => {
      expect(await first("Rynek Główny 1, 31-042 Kraków")).toMatchObject({ kind: "address", label: "Rynek Główny 1" });
      expect(await first("rynek glowny 1 krakow")).toMatchObject({ kind: "address", label: "Rynek Główny 1" });
      expect(await first("Rynek 5, Wrocław")).toMatchObject({ kind: "address", label: "Rynek 5" });
    });
    test("a street named after a date: the last number is the house's", async () => {
      expect(await first("ul. 3 Maja 12, Rzeszów")).toMatchObject({ kind: "address", label: "3 Maja 12" });
      expect(await first("3 Maja 12/4, 35-030 Rzeszów")).toMatchObject({ kind: "address", label: "3 Maja 12" });
    });
    test("as the register writes them (2026-12-10): bare streets, other kinds written out", async () => {
      const files: Record<string, unknown> = {
        "geocode/addr/keys/m.json": { maj: 1, mlo: 1 },
        "geocode/addr/maj.json": [["Aleja 3 Maja", "Kraków, 30-062", [["5", 19.9139, 50.0577]], [], 0]],
        "geocode/addr/keys/w.json": { wol: 1 },
        "geocode/addr/wol.json": [["Plac Wolności", "Poznań, 61-738", [["1", 16.9286, 52.4081]], [], 0]],
        "geocode/addr/keys/r.json": { rod: 1 },
        "geocode/addr/rod.json": [["Rodzinna", "Lublin, 20-001", [["4", 22.56, 51.24]], [], 0]],
        "geocode/addr/mlo.json": [["Osiedle Młodych", "Ostrów, 63-400", [["3", 17.81, 51.65]], [], 0]],
        "geocode/addr/keys/p.json": { paw: 1 },
        "geocode/addr/paw.json": [["aleja Jana Pawła II", "Kraków, 31-864", [["41", 20.0, 50.07]], [], 0]],
      };
      const g = geocoder(files, { ...base, postcode: "none", language: "pl", countryNames: ["Polska", "Poland", "PL"] });
      const one = async (q: string) => (await g.search(q))[0];
      expect(await one("al. 3 Maja 5, Kraków")).toMatchObject({ kind: "address", label: "Aleja 3 Maja 5" });
      expect(await one("aleja 3 Maja 5")).toMatchObject({ kind: "address", label: "Aleja 3 Maja 5" });
      expect(await one("pl. Wolności 1, Poznań")).toMatchObject({ kind: "address", label: "Plac Wolności 1" });
      expect(await one("ul. Rodzinna 4")).toMatchObject({ kind: "address", label: "Rodzinna 4" });
      expect(await one("ulica Rodzinna 4, Lublin")).toMatchObject({ kind: "address", label: "Rodzinna 4" });
      expect(await one("os. Młodych 3")).toMatchObject({ kind: "address", label: "Osiedle Młodych 3" });
      expect(await one("al. Jana Pawła II 41, Kraków")).toMatchObject({ kind: "address", label: "aleja Jana Pawła II 41" });
      expect(await one("Jana Pawla II 41")).toMatchObject({ kind: "address", label: "aleja Jana Pawła II 41" });
    });
    test("letters typed without their marks", async () => {
      expect(await first("ul. Zolkiewskiego 7, Lodz")).toMatchObject({ kind: "address", label: "Żółkiewskiego 7" });
      expect(await first("Dluga 5, Gdansk")).toMatchObject({ kind: "address", label: "Długa 5" });
      expect(await first("marszalkowska 10 warszawa")).toMatchObject({ kind: "address", label: "Marszałkowska 10" });
      expect(normalise("Łódź Kraków Gdańsk Zażółć gęślą jaźń")).toBe("lodz krakow gdansk zazolc gesla jazn");
    });
    test("the postcode before the town", async () => {
      expect((await pl().search("00-001 Warszawa"))[0]).toMatchObject({ kind: "postcode", label: "00-001" });
      const r = await pl().search("ul. Marszałkowska 10, 00-001 Warszawa");
      expect(r[1]).toMatchObject({ kind: "postcode" });
      expect(dropCountry("Długa 5, Gdańsk, PL", ["Polska", "Poland", "PL"])).toBe("Długa 5, Gdańsk");
    });
  });
  test("tidyPolish", () => {
    expect(tidyPolish("ul. Marszałkowska 10/12, 00-001 Warszawa")).toBe("ul. Marszałkowska 10, 00-001 Warszawa");
    expect(tidyPolish("ul. Długa 5 m. 3")).toBe("ul. Długa 5");
    expect(tidyPolish("ul. Długa nr 5 lok. 2, Gdańsk")).toBe("ul. Długa 5, Gdańsk");
    expect(tidyPolish("ul. 3 Maja 12, Rzeszów")).toBe("12 ul. 3 Maja, Rzeszów");
    expect(tidyPolish("11 Listopada 5 m 2")).toBe("5 11 Listopada");
    // a town starting with "M" stays; so does the postcode
    expect(tidyPolish("ul. Płocka 5, 06-500 Mława")).toBe("ul. Płocka 5, 06-500 Mława");
    expect(tidyPolish("Rynek 5 Mszana Dolna")).toBe("Rynek 5 Mszana Dolna");
  });
  test("Spanish: the kind of street first, the number after", async () => {
    const es = geocoder(nordic, { ...base, postcode: "none", language: "es" });
    expect((await es.search("Calle Mayor 3, Madrid"))[0]).toMatchObject({ kind: "address", label: "Calle Mayor 3" });
    expect((await es.search("calle mayor"))[0]).toMatchObject({ kind: "street", label: "Calle Mayor" });
  });
});

test("a full code the data doesn't hold gives its area (Ireland: only Eircode routing keys are open)", async () => {
  const IE: PostcodeFormat = { pattern: "(?:[AC-FHKNPRTV-Y]\\d{2}|D6W)(?:\\s?[0-9AC-FHKNPRTV-Y]{4})?", shard: 3, areas: [3], position: "end", label: "Eircode", areaLabel: "Eircode area" };
  const ie = geocoder({ "geocode/pc/D02.json": { D02: [-6.2546, 53.3382] } }, { postcode: "pattern", postcodeFormat: IE, countryNames: ["Ireland"], locale: "en-GB", find, bbox: [-10.7, 51.3, -5.3, 55.5] });
  expect((await ie.search("D02 X285"))[0]).toMatchObject({ label: "D02", detail: "Eircode area", kind: "postcode", at: [-6.2546, 53.3382] });
  expect((await ie.search("d02"))[0]).toMatchObject({ label: "D02", detail: "Eircode area" });
  expect(await ie.search("T12 AB34")).toEqual([]);
  expect((await ie.resolve("1 Grafton Street, Dublin 2, D02 X285"))?.detail).toBe("Eircode area");
});
