import { expect, test } from "vitest";
import { contractRequests } from "./contract";
import { entriesFor } from "./filters";

test("a default and an every-filter request per channel, built as the app builds them", () => {
  const reqs = contractRequests({ id: "us-tx", listings: { url: "x", channels: ["buy", "rent"] } }, [-97.74, 30.29]);
  expect(reqs.map((r) => r.name)).toEqual(["us-tx buy, defaults", "us-tx buy, every filter", "us-tx rent, defaults", "us-tx rent, every filter"]);
  expect(reqs[2].body.filters).toEqual({ more: { student: "hide", incomeRestricted: "hide", senior: "hide", bait: "hide" } });
  const every = reqs[3].body.filters!.more!;
  expect(Object.keys(every).sort()).toEqual(entriesFor("redfin", "rent").map((e) => e.id).sort());
  expect(reqs[3].body).toMatchObject({ region: "us-tx", channel: "rent", polygon: { type: "Polygon" }, filters: { minBeds: 1, maxPrice: 900000 } });
});

test("a region without listings has nothing to check", () => {
  expect(contractRequests({ id: "gb", portals: ["rightmove"] }, [-1.5, 53.8])).toEqual([]);
});
