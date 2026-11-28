import { describe, expect, test, vi } from "vitest";
import { findPostcode, Geocoder, normalise } from "./geocode";

const files: Record<string, unknown> = {
  "geocode/pc/PE1.json": { PE11QL: [-0.25, 52.575], PE11AA: [-0.24, 52.57] },
  "geocode/names/pe.json": [
    ["Peterborough", "city", -0.24, 52.57, 215700, ""],
    ["Peterborough", "station", -0.25, 52.575, 30000, "Peterborough"],
  ],
  "geocode/names/ed.json": [["Edinburgh Waverley", "station", -3.19, 55.952, 30000, "Edinburgh"]],
  "geocode/names/wa.json": [["Edinburgh Waverley", "station", -3.19, 55.952, 30000, "Edinburgh"]],
};

const fakeFetch = vi.fn(async (url: string) => {
  const path = String(url).replace("https://data.test/gb/", "");
  const body = files[path];
  return { ok: body !== undefined, json: async () => body } as Response;
}) as unknown as typeof fetch;

const geo = () => new Geocoder("https://data.test/gb", fakeFetch);

test("normalise and postcode detection", () => {
  expect(normalise("Café-Nero, St. Albans")).toBe("cafe nero st albans");
  expect(findPostcode("Peterborough railway station, pe1 1ql")).toEqual({ outward: "PE1", full: "PE11QL" });
  expect(findPostcode("Leeds")).toBeNull();
});

describe("Geocoder", () => {
  test("full postcode, outward district and names", async () => {
    const g = geo();
    expect((await g.search("PE1 1QL"))[0]).toMatchObject({ kind: "postcode", at: [-0.25, 52.575] });
    expect((await g.search("pe1"))[0]).toMatchObject({ kind: "postcode", detail: "Postcode district" });
    const names = await g.search("peter");
    expect(names.map((n) => n.kind)).toEqual(["city", "station"]);
  });

  test("word-prefix search finds a station by its second word", async () => {
    const r = await geo().search("waverley");
    expect(r[0]).toMatchObject({ label: "Edinburgh Waverley", detail: "Station, near Edinburgh" });
  });

  test("resolve prefers an embedded postcode, then falls back to name parts", async () => {
    const g = geo();
    expect(await g.resolve("Peterborough railway station, PE1 1QL")).toMatchObject({ at: [-0.25, 52.575] });
    expect(await g.resolve("Edinburgh Waverley station")).toMatchObject({ at: [-3.19, 55.952] }); // 'station' is a hint
    expect((await g.search("peterborough station"))[0].kind).toBe("station"); // hint ranks stations first
    expect(await g.resolve("Somewhere, Edinburgh Waverley")).toMatchObject({ at: [-3.19, 55.952] });
  });
});
