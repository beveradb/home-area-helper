import type { RegionManifest } from "@homearea/engine";
import { afterEach, describe, expect, it } from "vitest";
import { earlyRegion } from "./store";

const at = (url: string) => history.replaceState(null, "", url);
const m = {} as RegionManifest;

describe("earlyRegion: the region the first screen names before its data is in", () => {
  afterEach(() => at("/"));

  it("is the address's region on a first load", () => {
    at("/gb");
    expect(earlyRegion({ manifest: null, regionError: null, regionId: null })).toBe("gb");
    expect(earlyRegion({ manifest: null, regionError: null, regionId: "gb" })).toBe("gb");
  });

  it("is nothing once the data is in, or when it failed", () => {
    at("/gb");
    expect(earlyRegion({ manifest: m, regionError: null, regionId: "gb" })).toBeNull();
    expect(earlyRegion({ manifest: null, regionError: "no", regionId: "gb" })).toBeNull();
  });

  it("is nothing while another region loads (a change of region, an Undo): the address still names the old one", () => {
    at("/gb");
    expect(earlyRegion({ manifest: null, regionError: null, regionId: "us-sc" })).toBeNull();
  });

  it("is nothing when the address names no region", () => {
    at("/");
    expect(earlyRegion({ manifest: null, regionError: null, regionId: null })).toBeNull();
    at("/us/zz");
    expect(earlyRegion({ manifest: null, regionError: null, regionId: null })).toBeNull();
  });
});
