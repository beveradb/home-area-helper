import { describe, expect, test } from "vitest";
import { t } from "../words";
import { baitText, bedsText, detailsOf, factsOf, homeName, pinText, priceText, sortHomes, sourceName, viewLabel, saysText, waitText } from "./format";
import { groupPins } from "./grouping";
import type { Listing } from "./types";

const us = t("en-US");
const gb = t("en-GB");
const home = (o: Partial<Listing> = {}): Listing => ({ id: "redfin:1", lat: 32.78, lon: -79.94, url: "https://www.redfin.com/x", source: "redfin", ...o });

describe("prices", () => {
  test("a sale price in the region's money", () => {
    expect(priceText(home({ price: 835000, currency: "USD" }), us)).toBe("$835,000");
    expect(priceText(home({ price: 250000 }), gb)).toBe("£250,000");
    expect(pinText(home({ price: 835000 }), us)).toBe("$835k");
    expect(pinText(home({ price: 1_240_000 }), us)).toBe("$1.2M");
    expect(pinText(home({ price: 999_900 }), us)).toBe("$1M");
    expect(pinText(home({ price: 250000 }), gb)).toBe("£250k");
  });
  test("a rent says per month in the card and stays short on the pin", () => {
    const r = home({ price: 1450, pricePeriod: "month" });
    expect(priceText(r, us)).toBe("$1,450/mo");
    expect(priceText(r, gb)).toBe("£1,450 pcm");
    expect(pinText(r, us)).toBe("$1,450");
  });
  test("a rental building is priced from its cheapest home", () => {
    const b = home({ pricePeriod: "month", units: { minPrice: 1450, maxPrice: 3200, minBeds: 0, maxBeds: 3 } });
    expect(priceText(b, us)).toBe("From $1,450/mo");
    expect(pinText(b, us)).toBe("from $1,450");
    expect(bedsText(b)).toBe("Studio to 3 beds");
  });
  test("nothing is invented when a field is missing", () => {
    const bare = home();
    expect(priceText(bare, us)).toBeNull();
    expect(pinText(bare, us)).toBeNull();
    expect(factsOf(bare, us)).toEqual([]);
    expect(detailsOf(bare, us)).toEqual([]);
    expect(homeName(bare, us)).toBe("Home");
  });
});

test("facts, details and the name a pin goes by", () => {
  const h = home({ price: 835000, beds: 2, baths: 2.5, sqft: 1158, type: "flat", address: "158 Wentworth St", yearBuilt: 1920, status: "Active" });
  expect(factsOf(h, us)).toEqual(["2 beds", "2.5 baths", "1,158 sq ft"]);
  expect(detailsOf(h, us)).toEqual(["Apartment", "Built 1920"]);
  expect(detailsOf({ ...h, status: "Pending" }, gb)).toEqual(["Flat", "Built 1920", "Pending"]);
  expect(homeName(h, us)).toBe("$835,000, 2 beds, 158 Wentworth St");
  expect(bedsText(home({ beds: 0 }))).toBe("Studio");
  expect(bedsText(home({ beds: 1 }))).toBe("1 bed");
});

test("the button names the site the link goes to; RentCast's link is a web search", () => {
  expect(viewLabel(home())).toBe("View on Redfin");
  expect(viewLabel(home({ source: "realtor" }))).toBe("View on Realtor.com");
  expect(viewLabel(home({ source: "rentcast" }))).toBe("Search for this address");
  expect(sourceName("somewhere")).toBe("Somewhere");
});

test("the list is cheapest first, buildings by where they start, homes without a price last", () => {
  const list = [home({ id: "a" }), home({ id: "b", price: 900 }), home({ id: "c", units: { minPrice: 700 } }), home({ id: "d", price: 900, address: "1 A St" }), home({ id: "e", price: 800 })];
  expect(sortHomes(list).map((l) => l.id)).toEqual(["c", "e", "b", "d", "a"]);
});

test("waits are said in words", () => {
  expect(waitText(40)).toBe("a minute");
  expect(waitText(125)).toBe("3 minutes");
  expect(waitText(3600)).toBe("an hour");
  expect(waitText(7300)).toBe("2 hours");
});

describe("pins on the map", () => {
  const at = (id: string, x: number, y: number) => ({ home: home({ id }), x, y, text: "$835k" });
  test("pills that would overlap become one count; ones with room stay pills", () => {
    const groups = groupPins([at("a", 100, 100), at("b", 110, 104), at("c", 300, 100)], null, 100);
    expect(groups.map((g) => g.members.length).sort()).toEqual([1, 2]);
  });
  test("the picked home always keeps its own pill", () => {
    const groups = groupPins([at("a", 100, 100), at("b", 104, 100), at("c", 108, 100)], "b", 100);
    expect(groups.find((g) => g.anchor.id === "b")?.members).toHaveLength(1);
    expect(groups).toHaveLength(2);
  });
  test("300 homes never make more pins than the map has room for", () => {
    const many = Array.from({ length: 300 }, (_, i) => at(`h${i}`, (i % 20) * 18, Math.floor(i / 20) * 22));
    expect(groupPins(many, null, 45).length).toBeLessThanOrEqual(45);
    expect(groupPins(many, null, 45).reduce((n, g) => n + g.members.length, 0)).toBe(300);
  });
});

describe("what the listing says, for the card", () => {
  test("its own tags, in the filters' words; never our guesses or a source's stamp", () => {
    const l = { id: "a", lat: 1, lon: 2, url: "https://x", source: "redfin", tags: ["apartment", "student", "dogs", "wholeHouse", "ok:dogs", "deal"] };
    expect(saysText(l)).toEqual(["Student housing", "Dogs allowed", "Has a deal or offer"]);
    expect(saysText({ ...l, tags: undefined })).toEqual([]);
  });
});

describe("possible bait listings", () => {
  test("the evidence in words, and what to do", () => {
    const l = home({ tags: ["bait", "flat"], extra: { bait: { copies: 396, copiesNotFound: 0.9, notFound: true, rentShare: 0.45 } } });
    expect(baitText(l)).toBe(
      "This may be a bait listing. The same words advertise 396 addresses, and 9 in 10 of them aren’t real addresses. " +
        "This address isn’t in our address data. The rent is 45% of what homes like it nearby ask. See it in person before paying anything.",
    );
    expect(baitText(home({ tags: ["bait"], extra: { bait: { copies: 6, copiesNotFound: 1 } } }))).toContain("almost all of them");
    expect(baitText(home({ tags: ["bait"] }))).toBe("This may be a bait listing. See it in person before paying anything.");
    expect(baitText(home({ tags: ["flat"], extra: { bait: { copies: 6 } } }))).toBeNull();
  });

  test("said once, by the warning, not again among what the listing says", () => {
    expect(saysText(home({ tags: ["bait", "student"] }))).toEqual(["Student housing"]);
  });
});

test("a homes.co.nz home (New Zealand): dollars a week, square metres, the site named as it writes itself", async () => {
  const { sizeText, priceLabel } = await import("./format");
  const home: Listing = { id: "homesnz:bf2537e3", source: "homesnz", lat: -36.8558, lon: 174.7426, url: "https://homes.co.nz/address/auckland/ponsonby/2d-38-douglas-street/OYkWw", price: 720, pricePeriod: "week", currency: "NZD", beds: 2, baths: 1, m2: 74, sqft: 797, address: "2D/38-40 Douglas Street, Ponsonby" };
  expect(priceText(home, gb)).toBe("$720 pw"); // "$", not "NZ$": everything in the region is in its dollars
  expect(priceText(home, us)).toBe("$720/wk");
  expect(pinText(home, gb)).toBe("$720");
  expect(pinText({ ...home, price: 12500 }, gb)).toBe("$12,500"); // a rent is never shortened to "k"
  const sale: Listing = { ...home, price: 1_495_000, pricePeriod: undefined };
  expect(priceText(sale, gb)).toBe("$1,495,000");
  expect(pinText(sale, gb)).toBe("$1.5M");
  expect(sizeText(home, gb)).toBe("74 m²");
  expect(homeName(home, gb)).toBe("$720 pw, 2 beds, 2D/38-40 Douglas Street, Ponsonby");
  expect(viewLabel(home)).toBe("View on homes.co.nz");
  // over the price fields of the filter form
  expect(priceLabel("homesnz", true, gb)).toBe("Rent, $ per week");
  expect(priceLabel("homesnz", false, gb)).toBe("Price, $");
  expect(priceLabel("funda", true, gb)).toBe("Rent, € per month");
  expect(priceLabel("redfin", true, us)).toBe("Rent, $ per month");
  expect(priceLabel("rightmove", false, gb)).toBe("Price, £");
  expect(priceLabel(null, true, gb)).toBe("Rent, £ per month");
});

test("homes from view.com.au, Oikotie and HomeQ: each in its own money, the site named as it writes itself", async () => {
  const { sizeText, priceLabel } = await import("./format");
  const sydney: Listing = { id: "viewau:18293952", source: "viewau", lat: -33.8853, lon: 151.1796, url: "https://view.com.au/property/nsw/camperdown-2050/204d-30-barr-street-18293952/", price: 800, pricePeriod: "week", currency: "AUD", beds: 1, baths: 1, address: "204D/30 Barr Street, Camperdown NSW 2050" };
  expect(priceText(sydney, gb)).toBe("$800 pw"); // "$", not "A$": everything in the region is in its dollars
  expect(pinText(sydney, gb)).toBe("$800");
  expect(pinText({ ...sydney, price: 1_300_000, pricePeriod: undefined }, gb)).toBe("$1.3M");
  expect(viewLabel(sydney)).toBe("View on view.com.au");
  expect(priceLabel("viewau", true, gb)).toBe("Rent, $ per week");
  expect(priceLabel("viewau", false, gb)).toBe("Price, $");

  const helsinki: Listing = { id: "oikotie:24814084", source: "oikotie", lat: 60.1875, lon: 24.9194, url: "https://asunnot.oikotie.fi/vuokra-asunnot/helsinki/24814084", price: 1800, pricePeriod: "month", currency: "EUR", beds: 3, m2: 92, sqft: 990, address: "Mannerheimintie 41 a, 00250 Helsinki" };
  expect(priceText(helsinki, gb)).toBe("€1,800 pcm");
  expect(pinText(helsinki, gb)).toBe("€1,800");
  expect(sizeText(helsinki, gb)).toBe("92 m²");
  expect(viewLabel(helsinki)).toBe("View on Oikotie");
  expect(priceLabel("oikotie", true, gb)).toBe("Rent, € per month");
  expect(priceLabel("oikotie", false, gb)).toBe("Price, €");

  const goteborg: Listing = { id: "homeq:298618", source: "homeq", lat: 57.7344, lon: 11.8913, url: "https://www.homeq.se/lagenhet/298618", price: 7686, pricePeriod: "month", currency: "SEK", beds: 2, m2: 78, sqft: 840, address: "Lufttrycksgatan 5, Göteborg" };
  expect(priceText(goteborg, gb)?.replace(/\s/g, " ")).toBe("kr 7,686 pcm"); // kronor, as English writes them
  expect(pinText(goteborg, gb)).toBe("kr7,686");
  expect(viewLabel(goteborg)).toBe("View on HomeQ");
  expect(priceLabel("homeq", true, gb)).toBe("Rent, kr per month");
});

test("homes from Bien'ici and Sreality: euros and koruna, the sites named as they write themselves", async () => {
  const { sizeText, priceLabel } = await import("./format");
  const lyon: Listing = { id: "bienici:apimo-87672897", source: "bienici", lat: 45.767, lon: 4.8481, url: "https://www.bienici.com/annonce/apimo-87672897", price: 700, pricePeriod: "month", currency: "EUR", beds: 1, m2: 34, sqft: 366, address: "Tête d'Or - Vitton, 69006 Lyon 6e" };
  expect(priceText(lyon, gb)).toBe("€700 pcm");
  expect(pinText(lyon, gb)).toBe("€700");
  expect(sizeText(lyon, gb)).toBe("34 m²");
  expect(viewLabel(lyon)).toBe("View on Bien'ici");
  expect(priceLabel("bienici", true, gb)).toBe("Rent, € per month");
  expect(priceLabel("bienici", false, gb)).toBe("Price, €");
  // a new development gives a range of prices: "From", as for an American rental building
  const development: Listing = { ...lyon, price: undefined, pricePeriod: undefined, beds: undefined, units: { minPrice: 290000, maxPrice: 545000, minBeds: 1, maxBeds: 3 } };
  expect(priceText(development, gb)).toBe("From €290,000");
  expect(pinText(development, gb)).toBe("from €290k");

  const brno: Listing = { id: "sreality:4096749644", source: "sreality", lat: 49.1998, lon: 16.6145, url: "https://www.sreality.cz/detail/pronajem/byt/2+1/brno-zabrdovice-prikop/4096749644", price: 28490, pricePeriod: "month", currency: "CZK", beds: 1, m2: 112, sqft: 1206, address: "Příkop, Zábrdovice, Brno" };
  expect(priceText(brno, gb)?.replace(/\s/g, " ")).toBe("Kč 28,490 pcm"); // koruna, as English writes them
  expect(pinText(brno, gb)).toBe("Kč28,490");
  expect(pinText({ ...brno, price: 6_990_000, pricePeriod: undefined }, gb)).toBe("Kč7M");
  expect(viewLabel(brno)).toBe("View on Sreality");
  expect(priceLabel("sreality", true, gb)).toBe("Rent, Kč per month");
  expect(priceLabel("sreality", false, gb)).toBe("Price, Kč");
});

test("a Funda home (the Netherlands): euros a month, square metres, Funda named", async () => {
  const { sizeText } = await import("./format");
  const home: Listing = { id: "funda:8107391", source: "funda", lat: 52.08, lon: 4.88, url: "https://www.funda.nl/detail/huur/woerden/huis-willem-van-naaldwijkstraat-5/44552754/", price: 2500, pricePeriod: "month", currency: "EUR", beds: 3, m2: 106, sqft: 1141, address: "Willem van Naaldwijkstraat 5, 3442 BT Woerden" } as Listing;
  expect(priceText(home, gb)).toMatch(/^€2,500/);
  expect(pinText(home, gb)).toBe("€2,500");
  expect(sizeText(home, gb)).toBe("106 m²"); // the listing's own metres, not its converted feet
  expect(sourceName("funda")).toBe("Funda");
  expect(viewLabel(home)).toBe("View on Funda");
});
