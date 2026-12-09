import { describe, expect, it } from "vitest";
import { initialBounds } from "./initialView";

describe("where a region's map opens", () => {
  it("is the whole region's box", () => {
    // Canada: Vancouver and Halifax both in view, not just the Windsor-Quebec corridor
    expect(initialBounds({ bbox: [-141.01, 41.68, -52.62, 83.11] })).toEqual([[-141.01, 41.68], [-52.62, 83.11]]);
  });

  it("is the region's own area when it has one, not the box around it", () => {
    const area: [number, number][] = [[-84.3, 33.8], [-75.4, 33.8], [-75.4, 36.6], [-84.3, 36.6], [-84.3, 33.8]];
    expect(initialBounds({ bbox: [-85, 33, -75, 37.5], area })).toEqual([[-84.3, 33.8], [-75.4, 36.6]]);
  });
});
