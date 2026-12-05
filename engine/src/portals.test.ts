import { describe, expect, test } from "vitest";
import { rightmoveOnly } from "./homeFilters";
import { type PropertyPrefs, rightmoveUrl } from "./portals";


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
