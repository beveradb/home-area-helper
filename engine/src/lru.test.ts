import { expect, test } from "vitest";
import { LRU } from "./lru";

test("evicts least recently used", () => {
  const l = new LRU<string, number>(2);
  l.set("a", 1);
  l.set("b", 2);
  l.get("a");
  l.set("c", 3);
  expect(l.get("b")).toBeUndefined();
  expect(l.get("a")).toBe(1);
  expect(l.size).toBe(2);
});
