import { describe, expect, test } from "vitest";
import { rightmoveOnly } from "./homeFilters";
import type { Position } from "geojson";
import polyline from "@mapbox/polyline";
import { areaLinks, fotocasaCode, immoscoutUrl, type PropertyPrefs, rightmoveUrl, roughLink } from "./portals";


describe("Rightmove links carry the home filters", () => {
  const url = (p: Partial<PropertyPrefs>) => decodeURIComponent(rightmoveUrl("abc", { channel: "rent", propertyType: "any", ...p }));
  test("from the catalogue, with GB's defaults", () => {
    const u = url({ more: { propertyTypes: "detached,bungalow", furnishTypes: "furnished", shortTerm: true, garden: true, student: "hide", minBaths: 2, addedDays: 7, includeTaken: true } });
    expect(u).toContain("propertyTypes=detached,bungalow");
    expect(u).toContain("furnishTypes=furnished");
    expect(u).toContain("letType=shortTerm");
    expect(u).toContain("mustHave=garden");
    expect(u).toMatch(/dontShow=[a-zA-Z,]*student/);
    expect(u).toMatch(/dontShow=[a-zA-Z,]*houseShare/);
    expect(u).toContain("minBathrooms=2");
    expect(u).toContain("maxDaysSinceAdded=7");
    expect(u).toContain("includeLetAgreed=true");
  });
  test("old preferences mean what they meant", () => {
    expect(url({ channel: "buy", propertyType: "houses" })).toContain("propertyTypes=detached,semi-detached,terraced,bungalow");
    expect(url({ channel: "buy" })).toMatch(/dontShow=retirement,sharedOwnership|dontShow=sharedOwnership,retirement/);
    expect(url({ channel: "buy", includeShared: true, includeRetirement: true })).not.toContain("dontShow");
    expect(url({ more: { houseShare: "only" } })).toContain("mustHave=houseShare");
  });
});

test("the filters only Rightmove's link can take", () => {
  expect(rightmoveOnly({ channel: "rent", propertyType: "any" })).toEqual([]);
  expect(rightmoveOnly({ channel: "rent", propertyType: "houses" })).toEqual([]);
  expect(rightmoveOnly({ channel: "rent", propertyType: "any", more: { propertyTypes: "detached", garden: true, houseShare: "only" } })).toEqual(["Type", "Garden"]);
});

test("a value can't add a parameter to a portal link", async () => {
  const { sourceParams } = await import("./homeFilters");
  expect(sourceParams("redfin", "buy", { keywords: "pool&uipt=5" })).toEqual([["ft", "pool&uipt=5"]]);
});

describe("Funda links carry the drawn area (the Netherlands)", () => {
  // tested in Chrome on 2026-12-06: Funda reads `custom_area` as a Google encoded polyline with
  // LONGITUDE first, for koop and huur; a 301-point ring (1,461 characters escaped) came back whole
  const square: [number, number][] = [[4.85663, 52.1472], [4.97336, 52.15141], [4.95962, 52.04596], [4.84289, 52.05019], [4.85663, 52.1472]];

  test("the area as Funda draws it: longitude first", async () => {
    const { areaLinks } = await import("./portals");
    const polyline = (await import("@mapbox/polyline")).default;
    const [link] = areaLinks([square], { channel: "rent", propertyType: "any" }, ["funda"]);
    const u = new URL(link.url);
    expect(u.origin + u.pathname).toBe("https://www.funda.nl/zoeken/kaart/huur");
    const back = polyline.decode(u.searchParams.get("custom_area")!, 5);
    expect(back[0]).toEqual([4.85663, 52.1472]); // [lon, lat]: Funda's order, not Google's usual
    expect(back).toHaveLength(5);
  });

  test("homes to buy, with a price range and bedrooms", async () => {
    const { areaLinks } = await import("./portals");
    const [link] = areaLinks([square], { channel: "buy", propertyType: "any", minPrice: 300000, maxPrice: 500000, minBeds: 2 }, ["funda"]);
    const u = new URL(link.url);
    expect(u.pathname).toBe("/zoeken/kaart/koop");
    expect(u.searchParams.get("price")).toBe("300000-500000");
    expect(u.searchParams.get("bedrooms")).toBe("2-");
  });

  test("a long ring is simplified to fit what was tested", async () => {
    const { areaLinks, POLYLINE_BUDGET } = await import("./portals");
    const ring: [number, number][] = [];
    for (let i = 0; i <= 2000; i++) {
      const t = (i / 2000) * 2 * Math.PI;
      ring.push([5.12 + 0.05 * Math.cos(t) + 0.004 * Math.cos(37 * t), 52.09 + 0.03 * Math.sin(t) + 0.003 * Math.sin(41 * t)]);
    }
    ring[ring.length - 1] = ring[0];
    const [link] = areaLinks([ring], { channel: "rent", propertyType: "any" }, ["funda"]);
    expect(encodeURIComponent(new URL(link.url).searchParams.get("custom_area")!).length).toBeLessThanOrEqual(POLYLINE_BUDGET.funda + 20);
  });
});

describe("rough links: a circle or box around an area, for regions with no site that takes its shape", () => {
  const ring: [number, number][] = [[5.0, 52.0], [5.2, 52.0], [5.2, 52.1], [5.0, 52.1], [5.0, 52.0]];

  test("the template's placeholders are the area's middle, radius and box", async () => {
    const { roughLink } = await import("./portals");
    const url = roughLink("https://example.test/?lat={lat}&lon={lon}&km={km}&mi={miles}&b={west},{south},{east},{north}", [ring]);
    const u = new URL(url);
    expect(Number(u.searchParams.get("lat"))).toBeCloseTo(52.05, 3);
    expect(Number(u.searchParams.get("lon"))).toBeCloseTo(5.1, 3);
    // from the middle to the farthest corner: 0.1° of longitude at 52° and 0.05° of latitude, about 9.0 km
    expect(Number(u.searchParams.get("km"))).toBeGreaterThan(8.5);
    expect(Number(u.searchParams.get("km"))).toBeLessThan(9.6);
    expect(Number(u.searchParams.get("mi"))).toBeCloseTo(Number(u.searchParams.get("km")) / 1.609, 0);
    expect(u.searchParams.get("b")).toBe("5,52,5.2,52.1");
  });

  test("a radius rounds up to one the site offers, when the template lists them", async () => {
    const { roughLink } = await import("./portals");
    expect(roughLink("https://example.test/r-{km:1,5,10,25,50}", [ring])).toBe("https://example.test/r-10");
    // beyond the largest: the largest
    const big: [number, number][] = [[3, 50], [7, 50], [7, 54], [3, 54], [3, 50]];
    expect(roughLink("https://example.test/r-{km:1,5,10,25,50}", [big])).toBe("https://example.test/r-50");
  });

  test("a value can't add a parameter", async () => {
    const { roughLink } = await import("./portals");
    expect(roughLink("https://example.test/?q={lat}", [ring])).not.toContain("&");
  });
});

describe("FINN.no (Norway)", () => {
  const square: Position[] = [[10.752, 59.92], [10.765, 59.92], [10.765, 59.928], [10.752, 59.928], [10.752, 59.92]];
  test("the area written out, longitude first, closed; homes to buy and lettings", () => {
    const [buy] = areaLinks([square], { channel: "buy", propertyType: "any" }, ["finn"]);
    expect(buy.url.startsWith("https://www.finn.no/realestate/homes/search.html?polylocation=")).toBe(true);
    const pts = decodeURIComponent(new URL(buy.url).search.replace("?polylocation=", "")).split(",").map((p) => p.split("+").map(Number));
    expect(pts[0]).toEqual(pts[pts.length - 1]);
    expect(pts).toContainEqual([10.752, 59.92]);
    expect(pts.every(([lon, lat]) => lon > 10 && lon < 11 && lat > 59 && lat < 60)).toBe(true);
    const [rent] = areaLinks([square], { channel: "rent", propertyType: "any" }, ["finn"]);
    expect(new URL(rent.url).pathname).toBe("/realestate/lettings/search.html");
  });
  test("a long ring is simplified to a link a browser will take", () => {
    const ring: Position[] = Array.from({ length: 2000 }, (_, i) => {
      const a = (i / 2000) * 2 * Math.PI;
      const r = 0.05 + 0.004 * Math.sin(i * 1.7);
      return [10.75 + Math.cos(a) * r * 2, 59.92 + Math.sin(a) * r] as Position;
    });
    ring.push(ring[0]);
    const [link] = areaLinks([ring], { channel: "buy", propertyType: "any" }, ["finn"]);
    expect(link.url.length).toBeLessThan(4500);
  });
});

describe("Fotocasa (Spain)", () => {
  test("its code for a ring: the vectors checked against the site", () => {
    expect(fotocasaCode([[-3.71, 40.43], [-3.69, 40.43], [-3.69, 40.415], [-3.71, 40.415], [-3.71, 40.43]])).toBe("-xin50iujBwrq0HkippEvum0H8-rpE");
    expect(fotocasaCode([[-0.01, 39.99], [0.02, 40.0], [0.0, 40.03], [-0.01, 39.99]])).toBe("v2-pmqqjdw47we3k71vB4tv1vB");
    expect(fotocasaCode([[2.6402, 39.5667], [2.6611, 39.5598], [2.6689, 39.5743], [2.6523, 39.5852], [2.6377, 39.5791], [2.6402, 39.5667]])).toBe("ii8u0y9sgB4833O2s0vJhiztOu3tlIqlvnE");
  });
  test("links to rent and to buy", () => {
    const square: Position[] = [[-3.71, 40.415], [-3.69, 40.415], [-3.69, 40.43], [-3.71, 40.43], [-3.71, 40.415]];
    const [rent] = areaLinks([square], { channel: "rent", propertyType: "any" }, ["fotocasa"]);
    expect(rent.url.startsWith("https://www.fotocasa.es/es/alquiler/viviendas/espana/todas-las-zonas/l?searchArea=")).toBe(true);
    const [buy] = areaLinks([square], { channel: "buy", propertyType: "any" }, ["fotocasa"]);
    expect(new URL(buy.url).pathname).toBe("/es/comprar/viviendas/espana/todas-las-zonas/l");
    expect(new URL(buy.url).searchParams.get("searchArea")).toMatch(/^[A-Za-z0-9_-]+$/);
  });
});

describe("athome.lu (Luxembourg)", () => {
  test("the ring as JSON, latitude first, closed, and never long enough to come back empty", () => {
    const tri: Position[] = [[6.12, 49.6], [6.14, 49.6], [6.13, 49.62], [6.12, 49.6]];
    const [rent] = areaLinks([tri], { channel: "rent", propertyType: "any" }, ["athome"]);
    const u = new URL(rent.url);
    expect(u.origin + u.pathname).toBe("https://www.athome.lu/en/srp/");
    expect(u.searchParams.get("tr")).toBe("rent");
    const poly = JSON.parse(u.searchParams.get("geopolygon")!).polygon as number[][];
    expect(poly[0]).toEqual(poly[poly.length - 1]);
    expect(poly).toContainEqual([49.62, 6.13]);
    const ring: Position[] = Array.from({ length: 1500 }, (_, i) => {
      const a = (i / 1500) * 2 * Math.PI;
      const r = 0.03 + 0.003 * Math.sin(i * 1.7);
      return [6.13 + Math.cos(a) * r * 1.5, 49.61 + Math.sin(a) * r] as Position;
    });
    ring.push(ring[0]);
    const [buy] = areaLinks([ring], { channel: "buy", propertyType: "any" }, ["athome"]);
    expect(JSON.parse(new URL(buy.url).searchParams.get("geopolygon")!).polygon.length).toBeLessThanOrEqual(100);
    expect(buy.url.length).toBeLessThan(2800);
  });
});

describe("Boligsiden (Denmark)", () => {
  const square: Position[] = [[12.55, 55.68], [12.57, 55.68], [12.57, 55.69], [12.55, 55.69], [12.55, 55.68]];
  test("the area written out, longitude first, closed; homes for sale only", () => {
    const [buy] = areaLinks([square], { channel: "buy", propertyType: "any" }, ["boligsiden"]);
    expect(buy.url.startsWith("https://www.boligsiden.dk/tilsalg?polygon=")).toBe(true);
    const pts = decodeURIComponent(buy.url.split("polygon=")[1]).split("|").map((p) => p.split(",").map(Number));
    expect(pts[0]).toEqual(pts[pts.length - 1]);
    expect(pts).toContainEqual([12.55, 55.68]);
    expect(areaLinks([square], { channel: "rent", propertyType: "any" }, ["boligsiden"])).toEqual([]);
  });
});

describe("ImmoScout24 (Germany)", () => {
  // the drawn area of a link the site itself made (docs/research/2026-12-08-countries/de.md), longitude first
  const mitte: Position[] = [[13.37734, 52.51406], [13.38089, 52.52588], [13.39603, 52.52485], [13.39708, 52.51302], [13.41222, 52.50949], [13.37734, 52.51406]];
  const unshape = (url: string) => atob(new URL(url).searchParams.get("shape")!.replace(/_/g, "+").replace(/-/g, "/").replace(/\./g, "="));

  test("the site's own sample: base64 of a polyline, latitude first, the ring left open", () => {
    const url = immoscoutUrl("", { channel: "rent", propertyType: "flats" }, mitte);
    expect(url).toBe("https://www.immobilienscout24.de/Suche/shape/wohnung-mieten?shape=e3NvX0lrd3NwQXtoQWVVbEVzfUF8aEFxRWBVc31B");
    expect(polyline.decode(unshape(url), 5)).toEqual(mitte.slice(0, -1).map(([lon, lat]) => [lat, lon]));
  });

  test("the kind of home in the path, prices and rooms (bedrooms plus the living room) in the query", () => {
    const buy = immoscoutUrl("", { channel: "buy", propertyType: "houses", maxPrice: 900000, minBeds: 3 }, mitte);
    expect(buy.startsWith("https://www.immobilienscout24.de/Suche/shape/haus-kaufen?shape=")).toBe(true);
    expect(new URL(buy).searchParams.get("price")).toBe("-900000.0");
    expect(new URL(buy).searchParams.get("numberofrooms")).toBe("4.0-");
    const rent = new URL(immoscoutUrl("", { channel: "rent", propertyType: "any", minPrice: 500, maxPrice: 1200, maxBeds: 2 }, mitte));
    expect(rent.pathname).toBe("/Suche/shape/immobilie-mieten");
    expect([rent.searchParams.get("price"), rent.searchParams.get("numberofrooms")]).toEqual(["500.0-1200.0", "-3.5"]);
  });

  test("the URL-safe alphabet: no +, / or = left in the shape", () => {
    // a ring whose polyline's base64 holds + and / (and padding)
    const ring: Position[] = Array.from({ length: 60 }, (_, i) => [13.4 + 0.02 * Math.cos((i / 60) * 2 * Math.PI), 52.5 + 0.012 * Math.sin((i / 60) * 2 * Math.PI)]);
    const [link] = areaLinks([[...ring, ring[0]]], { channel: "buy", propertyType: "any" }, ["immoscout"]);
    const raw = link.url.split("shape=")[1].split("&")[0];
    expect(raw).toMatch(/^[A-Za-z0-9_\-.]+$/);
    expect(btoa(unshape(link.url))).not.toBe(raw); // the substitutions were needed
    const pts = polyline.decode(unshape(link.url), 5);
    expect(pts.length).toBe(60);
    expect(pts[0]).toEqual([52.5, 13.42]);
  });

  test("a big area is simplified to fit the budget, both channels", () => {
    const ring: Position[] = Array.from({ length: 2000 }, (_, i) => {
      const a = (i / 2000) * 2 * Math.PI;
      const r = 0.05 * (1 + 0.2 * Math.sin(17 * a));
      return [13.4 + r * Math.cos(a), 52.5 + 0.61 * r * Math.sin(a)];
    });
    for (const channel of ["rent", "buy"] as const) {
      const [link] = areaLinks([[...ring, ring[0]]], { channel, propertyType: "any" }, ["immoscout"]);
      expect(link.url.split("shape=")[1].length).toBeLessThanOrEqual(Math.ceil((1500 * 4) / 3) + 4);
    }
  });
});

describe("Bien'ici (France)", () => {
  const pentagon: Position[] = [[4.82, 45.75], [4.86, 45.745], [4.875, 45.765], [4.85, 45.785], [4.815, 45.772], [4.82, 45.75]];
  test("the area as a polyline, latitude first, with a camera on its middle; rent and buy", () => {
    const [rent] = areaLinks([pentagon], { channel: "rent", propertyType: "any" }, ["bienici"]);
    const u = new URL(rent.url);
    expect(u.pathname).toBe("/recherche/location/zone-recherchee");
    const pts = polyline.decode(u.searchParams.get("limite")!);
    expect(pts[0]).toEqual(pts[pts.length - 1]);
    expect(pts).toContainEqual([45.75, 4.82]);
    const [zoom, lon, lat] = u.searchParams.get("camera")!.split("_").map(Number);
    expect(zoom).toBeGreaterThanOrEqual(11);
    expect(zoom).toBeLessThanOrEqual(14);
    expect(lon).toBeCloseTo(4.845, 3);
    expect(lat).toBeCloseTo(45.765, 3);
    const [buy] = areaLinks([pentagon], { channel: "buy", propertyType: "any" }, ["bienici"]);
    expect(new URL(buy.url).pathname).toBe("/recherche/achat/zone-recherchee");
  });
});

describe("Imovirtual (Portugal)", () => {
  // the box of central Lisbon fetched on 2026-12-09
  const box: Position[] = [[-9.16, 38.71], [-9.13, 38.71], [-9.13, 38.73], [-9.16, 38.73], [-9.16, 38.71]];
  test("the area as a polyline, latitude first and closed, on the whole country's results; rent and buy", () => {
    const [rent] = areaLinks([box], { channel: "rent", propertyType: "any" }, ["imovirtual"]);
    expect(rent.url).toBe("https://www.imovirtual.com/pt/resultados/arrendar/apartamento/todo-o-pais?geometry=opgkF~%60%7Cv%40%3FozD_%7CB%3F%3FnzD~%7BB%3F");
    const pts = polyline.decode(new URL(rent.url).searchParams.get("geometry")!);
    expect(pts).toEqual(box.map(([lon, lat]) => [lat, lon]));
    const [buy] = areaLinks([box], { channel: "buy", propertyType: "houses" }, ["imovirtual"]);
    expect(new URL(buy.url).pathname).toBe("/pt/resultados/comprar/moradia/todo-o-pais");
  });

  test("a big area is simplified to fit the budget", () => {
    const ring: Position[] = Array.from({ length: 2000 }, (_, i) => {
      const a = (i / 2000) * 2 * Math.PI;
      const r = 0.05 * (1 + 0.2 * Math.sin(17 * a));
      return [-9.14 + r * Math.cos(a), 38.72 + 0.78 * r * Math.sin(a)];
    });
    const [link] = areaLinks([[...ring, ring[0]]], { channel: "rent", propertyType: "any" }, ["imovirtual"]);
    expect(link.url.split("geometry=")[1].length).toBeLessThanOrEqual(1500);
  });
});

describe("Otodom (Poland)", () => {
  // the box of central Warsaw fetched on 2026-12-10
  const box: Position[] = [[20.99, 52.225], [21.03, 52.225], [21.03, 52.245], [20.99, 52.245], [20.99, 52.225]];
  test("the area as a polyline, latitude first and closed, on the whole country's results; rent and buy", () => {
    const [rent] = areaLinks([box], { channel: "rent", propertyType: "any" }, ["otodom"]);
    const url = new URL(rent.url);
    expect(url.origin + url.pathname).toBe("https://www.otodom.pl/pl/wyniki/wynajem/mieszkanie/cala-polska");
    expect(polyline.decode(url.searchParams.get("geometry")!)).toEqual(box.map(([lon, lat]) => [lat, lon]));
    const [buy] = areaLinks([box], { channel: "buy", propertyType: "houses" }, ["otodom"]);
    expect(new URL(buy.url).pathname).toBe("/pl/wyniki/sprzedaz/dom/cala-polska");
  });

  test("a big area is simplified to fit the budget", () => {
    const ring: Position[] = Array.from({ length: 2000 }, (_, i) => {
      const a = (i / 2000) * 2 * Math.PI;
      const r = 0.05 * (1 + 0.2 * Math.sin(17 * a));
      return [21.0 + r * Math.cos(a), 52.23 + 0.62 * r * Math.sin(a)];
    });
    const [link] = areaLinks([[...ring, ring[0]]], { channel: "rent", propertyType: "any" }, ["otodom"]);
    expect(link.url.split("geometry=")[1].length).toBeLessThanOrEqual(1500);
  });
});

describe("Idealista (Italy)", () => {
  // the box of central Milan fetched on 2026-12-10 ("607 case in affitto nella tua zona disegnata")
  const box: Position[] = [[9.18, 45.47], [9.2, 45.47], [9.2, 45.46], [9.18, 45.46], [9.18, 45.47]];
  test("the area as ((polyline)), latitude first and closed, on the drawn-area path; rent and buy", () => {
    const [rent] = areaLinks([box], { channel: "rent", propertyType: "any" }, ["idealista"]);
    expect(rent.url).toBe("https://www.idealista.it/aree/affitto-case/?shape=%28%28ozotG_~_w%40%3F_%7CBn%7D%40%3F%3F~%7BBo%7D%40%3F%29%29");
    const shape = new URL(rent.url).searchParams.get("shape")!;
    expect(shape.startsWith("((") && shape.endsWith("))")).toBe(true);
    expect(polyline.decode(shape.slice(2, -2))).toEqual(box.map(([lon, lat]) => [lat, lon]));
    const [buy] = areaLinks([box], { channel: "buy", propertyType: "houses" }, ["idealista"]);
    expect(new URL(buy.url).pathname).toBe("/aree/vendita-case/");
  });

  test("a big area is simplified to under the 251-point ring checked on the site", () => {
    const ring: Position[] = Array.from({ length: 2000 }, (_, i) => {
      const a = (i / 2000) * 2 * Math.PI;
      const r = 0.05 * (1 + 0.2 * Math.sin(17 * a));
      return [9.19 + r * Math.cos(a), 45.46 + 0.7 * r * Math.sin(a)];
    });
    const [link] = areaLinks([[...ring, ring[0]]], { channel: "rent", propertyType: "any" }, ["idealista"]);
    expect(link.url.split("shape=")[1].length).toBeLessThanOrEqual(1272);
  });
});

describe("Subito (Italy) rough links", () => {
  test("a point and a radius in metres, rounded up to a step", () => {
    // 0.96 km from the middle to the corners: 1 km; a box twice as wide, 1.7 km: 2 km
    const box: Position[] = [[9.18, 45.46], [9.2, 45.46], [9.2, 45.47], [9.18, 45.47], [9.18, 45.46]];
    const url = roughLink("https://www.subito.it/annunci-locali/affitto/appartamenti/?rad={km:1,2,3,5,10,20,50,100}000&lat={lat}&lon={lon}", [box]);
    expect(url).toBe("https://www.subito.it/annunci-locali/affitto/appartamenti/?rad=1000&lat=45.465&lon=9.19");
    const wide: Position[] = [[9.17, 45.46], [9.21, 45.46], [9.21, 45.47], [9.17, 45.47], [9.17, 45.46]];
    expect(roughLink("https://www.subito.it/x/?rad={km:1,2,3,5,10,20,50,100}000", [wide])).toBe("https://www.subito.it/x/?rad=2000");
  });
});
