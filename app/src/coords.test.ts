import { describe, expect, test } from "vitest";
import { decodePlusCode, encodePlusCode, inRegion, inRing, osgbToWgs84, parsePlace, recoverPlusCode } from "./coords";

const at = (text: string) => {
  const p = parsePlace(text);
  return p?.kind === "point" ? p.at : p;
};

describe("coordinates as people copy them", () => {
  test("decimal pairs: Google's right-click, with or without a comma, signs or letters", () => {
    expect(at("33.99886, -81.02447")).toEqual([-81.02447, 33.99886]);
    expect(at("33.99886 -81.02447")).toEqual([-81.02447, 33.99886]);
    expect(at("(33.99886,-81.02447)")).toEqual([-81.02447, 33.99886]);
    expect(at("33.99886° N, 81.02447° W")).toEqual([-81.02447, 33.99886]);
    expect(at("51.5074 N 0.1278 W")).toEqual([-0.1278, 51.5074]);
  });

  test("written longitude first: swapped when only that order makes sense, else both offered", () => {
    expect(at("-120.5, 45.1")).toEqual([-120.5, 45.1]); // -120.5 can't be a latitude
    // -81 could be either: both are offered so the region's box can decide (see geocode.ts)
    expect(parsePlace("-81.02447, 33.99886")).toMatchObject({ kind: "point", at: [33.99886, -81.02447], alt: [-81.02447, 33.99886] });
  });

  test("degrees, minutes and seconds", () => {
    expect(at(`33°59'55.9"N 81°01'28.4"W`)).toEqual([-81.024556, 33.998861]);
    expect(at("51° 30′ 26″ N, 0° 7′ 39″ W")).toEqual([-0.1275, 51.507222]);
  });

  test("ordinary text is not coordinates", () => {
    for (const t of ["1620 College St", "12 34", "29401", "Welsh Humanities", "PE1 1QL", "B1 1AA", "M1"]) expect(parsePlace(t)).toBeNull();
  });
});

describe("map links", () => {
  test("a Google place link: the pin, not the map's centre, and the place's name", () => {
    const url = "https://www.google.com/maps/place/Welsh+Humanities+Building/@33.9988,-81.0250,17z/data=!3m1!4b1!4m6!3m5!1s0x0:0x0!8m2!3d33.99886!4d-81.02447!16s";
    expect(parsePlace(url)).toEqual({ kind: "point", at: [-81.02447, 33.99886], label: "Welsh Humanities Building" });
  });

  test("Google search and query links, Apple, OpenStreetMap, Bing and geo:", () => {
    expect(at("https://www.google.com/maps/search/33.99886,+-81.02447?entry=ttu")).toEqual([-81.02447, 33.99886]);
    expect(at("https://www.google.com/maps?q=33.99886,-81.02447")).toEqual([-81.02447, 33.99886]);
    expect(at("https://maps.apple.com/?ll=33.99886,-81.02447&q=Dropped%20Pin")).toEqual([-81.02447, 33.99886]);
    expect(at("https://www.openstreetmap.org/#map=17/33.99886/-81.02447")).toEqual([-81.02447, 33.99886]);
    expect(at("https://www.openstreetmap.org/?mlat=33.99886&mlon=-81.02447#map=17/34/-81")).toEqual([-81.02447, 33.99886]);
    expect(at("https://www.bing.com/maps?cp=33.99886~-81.02447&lvl=17")).toEqual([-81.02447, 33.99886]);
    expect(at("geo:33.99886,-81.02447?z=17")).toEqual([-81.02447, 33.99886]);
  });

  test("a link naming a place without a point searches for the name", () => {
    expect(parsePlace("https://www.google.com/maps/search/?api=1&query=Riverbanks+Zoo")).toEqual({ kind: "text", text: "Riverbanks Zoo" });
  });

  test("short links can't be followed without asking Google", () => {
    expect(parsePlace("https://maps.app.goo.gl/AbCdEf123")).toEqual({ kind: "short-link" });
    expect(parsePlace("goo.gl/maps/xyz")).toEqual({ kind: "short-link" });
  });

  test("links to other sites are just text", () => {
    expect(parsePlace("https://example.com/?q=33.9,-81.0")).toBeNull();
  });
});

describe("Plus Codes", () => {
  test("the reference library's example: 47.365590, 8.524997 is 8FVC9G8F+6X", () => {
    expect(encodePlusCode([8.524997, 47.36559])).toBe("8FVC9G8F+6X");
    const [lng, lat] = decodePlusCode("8FVC9G8F+6X")!;
    expect(lat).toBeCloseTo(47.3655625, 5); // the middle of its 1/8000-degree square
    expect(lng).toBeCloseTo(8.5249375, 5);
    expect(decodePlusCode("8FVC9G8F+6XQ")).not.toEqual(decodePlusCode("8FVC9G8F+6X")); // an 11th character narrows it
    expect(at("8FVC9G8F+6X")).toEqual(decodePlusCode("8FVC9G8F+6X"));
  });

  test("encoding and decoding agree", () => {
    const code = encodePlusCode([-81.02447, 33.99886]);
    expect(code).toMatch(/^[23456789CFGHJMPQRVWX]{8}\+[23456789CFGHJMPQRVWX]{2}$/);
    const [lng, lat] = decodePlusCode(code)!;
    expect(Math.abs(lng + 81.02447)).toBeLessThan(0.0002);
    expect(Math.abs(lat - 33.99886)).toBeLessThan(0.0002);
  });

  test("a short code is completed from a place near it", () => {
    const full = encodePlusCode([-81.02447, 33.99886]);
    const short = full.slice(4);
    expect(parsePlace(`${short} Columbia, South Carolina`)).toEqual({ kind: "short-plus-code", code: short, locality: "Columbia South Carolina" });
    const [lng, lat] = recoverPlusCode(short, [-81.2, 34.1])!; // a reference ~20 km away
    expect(Math.abs(lng + 81.02447)).toBeLessThan(0.0002);
    expect(Math.abs(lat - 33.99886)).toBeLessThan(0.0002);
  });
});

describe("edge cases (from review)", () => {
  test("an impossible full code is not a place", () => {
    expect(decodePlusCode("XXXXXXXX+XX")).toBeNull();
    expect(decodePlusCode("8F00VC00+")).toBeNull(); // padding only at the end
    expect(decodePlusCode("8FVC0000+")).not.toBeNull();
  });

  test("short codes may drop two, four or six characters", () => {
    expect(parsePlace("8F+6X Zurich")).toEqual({ kind: "short-plus-code", code: "8F+6X", locality: "Zurich" });
    const [lng, lat] = recoverPlusCode("8F+6X", [8.52, 47.36])!;
    expect(lat).toBeCloseTo(47.3655625, 4);
    expect(lng).toBeCloseTo(8.5249375, 4);
  });

  test("a Google place link without its pin searches the name, not the map's centre", () => {
    expect(parsePlace("https://www.google.com/maps/place/Riverbanks+Zoo/@34.1,-81.2,12z")).toEqual({ kind: "text", text: "Riverbanks Zoo" });
    expect(at("https://www.google.com/maps/@34.1,-81.2,12z")).toEqual([-81.2, 34.1]); // no name: the centre is all there is
  });

  test("a query value with a percent sign is read once, not decoded twice", () => {
    expect(parsePlace("https://www.google.com/maps/search/?api=1&query=100%25%20Pure")).toEqual({ kind: "text", text: "100% Pure" });
  });
});

describe("edge cases (second review)", () => {
  test("whole-number pairs with a comma, signs or not", () => {
    expect(parsePlace("34, -81")).toMatchObject({ kind: "point", at: [-81, 34] });
    expect(parsePlace("34,81")).toMatchObject({ kind: "point" });
    expect(parsePlace("12 34")).toBeNull();
  });

  test("only real map sites, and their own short links", () => {
    expect(parsePlace("https://notgoogle.example/?q=33.9,-81.0")).toBeNull();
    expect(parsePlace("https://maps.app.goo.gl.example/x")).toBeNull();
    expect(parsePlace("https://www.google.co.uk/maps?q=51.5,-0.12")).toMatchObject({ kind: "point", at: [-0.12, 51.5] });
    expect(parsePlace("https://maps.app.goo.gl/x")).toEqual({ kind: "short-link" });
  });

  test("a geo: link that names its place in q", () => {
    expect(parsePlace("geo:0,0?q=34,-81(Columbia)")).toEqual({ kind: "point", at: [-81, 34], label: "Columbia" });
    expect(parsePlace("geo:0,0?q=1620+College+St")).toEqual({ kind: "text", text: "1620 College St" });
  });
});

// From the 2026-12-02 adversarial backlog (docs/handoff/2026-12-02-search-failures/).
describe("more ways people write a place", () => {
  const point = (text: string) => {
    const p = parsePlace(text);
    return p?.kind === "point" ? p.at : null;
  };

  test("coordinates in brackets, with decimal commas, or labelled", () => {
    expect(point("[34.00037, -81.03272]")).toEqual([-81.03272, 34.00037]);
    expect(point("51,5007 -0,1246")).toEqual([-0.1246, 51.5007]);
    expect(point("Latitude: 34.00037 Longitude: -81.03272")).toEqual([-81.03272, 34.00037]);
    expect(point("lat 34.00037 lng -81.03272")).toEqual([-81.03272, 34.00037]);
    expect(point("lng -81.03272, lat 34.00037")).toEqual([-81.03272, 34.00037]);
    // a longitude without its sign may have lost it: flagged, for the region to decide
    expect(parsePlace("34.00037, 81.03272")).toMatchObject({ bare: true });
    expect(parsePlace("34.00037, -81.03272")).not.toHaveProperty("bare");
  });

  test("OS grid references and eastings and northings", () => {
    for (const ref of ["TQ 30270 79641", "TQ302796", "TQ 302 796", "530270 179641", "530270, 179641"]) {
      const p = point(ref)!;
      expect(p[0], ref).toBeCloseTo(-0.1246, 2);
      expect(p[1], ref).toBeCloseTo(51.5007, 2);
    }
    // Ben Nevis: NN 166 712
    expect(point("NN 166 712")![1]).toBeCloseTo(56.797, 2);
    // postcode districts aren't grid squares
    expect(parsePlace("SO14")).toBeNull();
    expect(parsePlace("NE12")).toBeNull();
    // Big Ben's clock tower, 530268 179638, is at 51.50073, -0.12463 in WGS84 (the datum shift
    // from OSGB36 is about 100 m here: without it this would fail)
    const [lng, lat] = osgbToWgs84(530268, 179638)!;
    expect(Math.abs(lat - 51.50073) * 111_000).toBeLessThan(6);
    expect(Math.abs(lng + 0.12463) * 69_000).toBeLessThan(6);
    expect(osgbToWgs84(-1, 0)).toBeNull();
  });

  test("more map sites' links", () => {
    expect(point("https://www.waze.com/live-map/directions?to=ll.51.5007%2C-0.1246")).toEqual([-0.1246, 51.5007]);
    expect(parsePlace("https://share.here.com/l/34.0003,-81.0327,State%20House?z=17")).toEqual({ kind: "point", at: [-81.0327, 34.0003], label: "State House" });
    expect(point("https://wego.here.com/?map=34.0003,-81.0327,17,normal")).toEqual([-81.0327, 34.0003]);
    expect(point("https://www.google.com/maps/dir/Current+Location/34.0003,-81.0331")).toEqual([-81.0331, 34.0003]);
    expect(point("https://www.openstreetmap.org/directions?route=%3B34.00037%2C-81.03272")).toEqual([-81.03272, 34.00037]);
  });

  test("listing links are read as the address in them", () => {
    expect(parsePlace("https://www.zillow.com/homedetails/1100-Gervais-St-Columbia-SC-29201/12345678_zpid/")).toEqual({ kind: "text", text: "1100 Gervais St Columbia SC 29201" });
    expect(parsePlace("https://www.redfin.com/SC/Columbia/1100-Gervais-St-29201/home/12345678")).toEqual({ kind: "text", text: "1100 Gervais St, Columbia, SC 29201" });
    expect(parsePlace("https://www.realtor.com/realestateandhomes-detail/1100-Gervais-St_Columbia_SC_29201_M00000-00000")).toEqual({ kind: "text", text: "1100 Gervais St, Columbia, SC 29201" });
    // a listing site's other pages aren't places
    expect(parsePlace("https://www.zillow.com/columbia-sc/")).toBeNull();
  });
});

test("a listing link's flat or unit isn't part of the street or the town", () => {
  expect(parsePlace("https://www.zillow.com/homedetails/1100-Gervais-St-APT-2-Columbia-SC-29201/1_zpid/")).toEqual({ kind: "text", text: "1100 Gervais St Columbia SC 29201" });
  expect(parsePlace("https://www.realtor.com/realestateandhomes-detail/1100-Gervais-St_Apt-2_Columbia_SC_29201_M1-2")).toEqual({ kind: "text", text: "1100 Gervais St, Columbia, SC 29201" });
  expect(parsePlace("SC 2920", { grid: false })).toBeNull();
});

describe("inside a region", () => {
  // North Carolina's clip ring and its bounds (pipeline/hah/regions/us_nc.py)
  const area: [number, number][] = [
    [-82.2, 37.05], [-75.2, 37.05], [-75.2, 35.0], [-76.2, 34.2], [-77.6, 33.4], [-79.0, 33.4], [-80.0, 34.3], [-81.3, 34.35],
    [-82.6, 34.6], [-83.3, 34.5], [-84.9, 34.5], [-84.9, 35.5], [-84.2, 36.0], [-83.2, 36.6], [-82.2, 37.05],
  ];
  const bbox: [number, number, number, number] = [-84.9, 33.4, -75.2, 37.05];

  test("a ring holds a point by the even-odd rule, closed or not", () => {
    const square: [number, number][] = [[0, 0], [2, 0], [2, 2], [0, 2]];
    for (const ring of [square, [...square, square[0]]]) {
      expect(inRing([1, 1], ring)).toBe(true);
      expect(inRing([3, 1], ring)).toBe(false);
      expect(inRing([1, -0.1], ring)).toBe(false);
    }
    expect(inRing([1, 1], [])).toBe(false);
  });

  test("with an area: inside the box and inside the ring", () => {
    const nc = { bbox, area };
    expect(inRegion([-80.8431, 35.2271], nc)).toBe(true); // Charlotte
    expect(inRegion([-83.9207, 35.9606], nc)).toBe(true); // Knoxville
    expect(inRegion([-84.388, 33.749], nc)).toBe(false); // Atlanta: in the box, outside the ring
    expect(inRegion([-81.0348, 34.0007], nc)).toBe(false); // Columbia SC: the same
    expect(inRegion([-0.12, 51.5], nc)).toBe(false); // London: outside the box
  });

  test("without an area: the box, as before", () => {
    expect(inRegion([-84.388, 33.749], { bbox })).toBe(true);
    expect(inRegion([-84.388, 33.749], { bbox, area: undefined })).toBe(true);
    expect(inRegion([-0.12, 51.5], { bbox })).toBe(false);
  });
});
