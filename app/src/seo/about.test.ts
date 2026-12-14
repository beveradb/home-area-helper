import { describe, expect, it } from "vitest";
import { REGIONS } from "../config";
import { loadMethodology } from "../methodology";
import { aboutRegion, inName, type RegionFacts } from "./about";
import snapshot from "./regions.json";

const facts = snapshot as Record<string, RegionFacts>;

describe("aboutRegion", () => {
  it.each(Object.keys(REGIONS))("%s: says what the score, travel times and homes are, in plain words", async (id) => {
    const f = facts[id];
    const about = aboutRegion(f, await loadMethodology(id, f.name));
    if (process.env.PRINT_ABOUT) console.log(`\n${id}: ${about.heading}\n${about.parts.map((p) => `  ${p.label}: ${p.text}`).join("\n")}`);
    expect(about.heading).toBe(`About the data in ${inName(f.name)}`);
    const labels = about.parts.map((p) => p.label);
    expect(labels[1]).toBe("Travel times");
    expect(labels).toContain("Homes"); // no region ships without a way to find homes
    for (const p of about.parts) {
      expect(p.text).not.toMatch(/undefined|null|NaN|\$\{/);
      expect(p.text).toMatch(/^([A-Z]|homearea\.info)/);
      expect(p.text).toMatch(/[.)]$/);
      // describe places, never rank them
      expect(p.text).not.toMatch(/\b(best|worst|safest|nicest)\b/i);
    }
  });

  const base: RegionFacts = { name: "Testland", locale: "en-GB", units: "metric", arriveBy: "09:00", walkability: true, modes: ["walk", "cycle", "drive"], portals: [], listings: [], homeLinks: [] };

  it("lists the ways of travelling a region has, and says roads come from OpenStreetMap", () => {
    expect(aboutRegion(base, null).parts[0].text).toBe("On foot, by bike and by car, to arrive by 09:00 on a weekday. Roads and paths come from OpenStreetMap.");
    const us = aboutRegion({ ...base, locale: "en-US", modes: ["walk", "drive", "bus", "coach", "train", "transit"] }, null).parts[0].text;
    expect(us).toMatch(/^On foot, by car and by bus, intercity bus or train, to arrive by 9 am on a weekday\./);
  });

  it("says where homes come from: the map, the portals, or rough links", () => {
    const homes = (f: Partial<RegionFacts>) => aboutRegion({ ...base, ...f }, null).parts.find((p) => p.label === "Homes")?.text;
    expect(homes({ listings: ["buy", "rent"] })).toBe("Homes for sale and to rent are shown on the map inside each area.");
    expect(homes({ listings: ["rent"], portals: ["funda"] })).toBe("Homes to rent are shown on the map inside each area, and each area links to Funda with its outline drawn in.");
    expect(homes({ portals: ["zoopla", "rightmove", "onthemarket"] })).toBe("Each area links to Zoopla, Rightmove and OnTheMarket with its outline drawn in, to see the homes for sale and to rent there.");
    expect(homes({ homeLinks: ["Igloo: homes to rent", "Igloo: homes for sale"] })).toBe("Each area links to Igloo for the homes around it.");
    expect(homes({})).toBeUndefined();
  });

  it("says “the Netherlands”", () => {
    expect(inName("Netherlands")).toBe("the Netherlands");
    expect(inName("Great Britain")).toBe("Great Britain");
  });
});

describe("regions.json (the pages' snapshot of the live data)", () => {
  it("lists the same regions as REGIONS: run `npm run region-snapshot` after adding one", () => {
    expect(Object.keys(facts).sort()).toEqual(Object.keys(REGIONS).sort());
  });
});
