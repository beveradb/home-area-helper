import { afterEach, beforeEach, expect, test } from "vitest";
import { countedPath, GOATCOUNTER, referrerOrigin, resetAnalytics, shouldCount, startAnalytics, track } from "./analytics";

let sent: URL[] = [];
const known = (p: string) => ["/gb", "/us/sc"].includes(p);

beforeEach(() => {
  sent = [];
  resetAnalytics();
});
afterEach(() => resetAnalytics());

const start = () => startAnalytics(known, { force: true, transport: (u) => sent.push(new URL(u)) });
const params = (u: URL) => Object.fromEntries([...u.searchParams].filter(([k]) => k !== "rnd"));

test("counts only on homearea.info, and never in a browser under automation", () => {
  expect(shouldCount({ hostname: "homearea.info" }, { webdriver: false })).toBe(true);
  expect(shouldCount({ hostname: "homearea.info" }, { webdriver: true })).toBe(false);
  expect(shouldCount({ hostname: "localhost" }, { webdriver: false })).toBe(false);
  expect(shouldCount({ hostname: "abc123.homearea.pages.dev" }, { webdriver: false })).toBe(false);
  // jsdom is not homearea.info: nothing is sent without `force`
  startAnalytics(known, { transport: (u) => sent.push(new URL(u)) });
  track("search", "gb");
  expect(sent).toEqual([]);
});

test("nothing is sent before counting starts", () => {
  track("listing", "gb");
  expect(sent).toEqual([]);
});

test("a page view sends the region's address, the referring site and the screen width; never the search", () => {
  history.replaceState(null, "", "/us/sc?utm=x#s=eyJ2IjozfQ");
  start();
  expect(sent).toHaveLength(1);
  expect(sent[0].origin + sent[0].pathname).toBe(GOATCOUNTER);
  const p = params(sent[0]);
  expect(p.p).toBe("/us/sc");
  expect(Object.keys(p).sort()).toEqual(["p", "s"]); // jsdom has no referrer
  expect(sent[0].href).not.toContain("eyJ2");
  expect(sent[0].href).not.toContain("utm");
  history.replaceState(null, "", "/");
});

test("addresses the site doesn't have are counted as /other, and the referrer as an origin only", () => {
  expect(countedPath("/gb/", known)).toBe("/gb");
  expect(countedPath("/", known)).toBe("/");
  expect(countedPath("/somebody@example.com", known)).toBe("/other");
  expect(referrerOrigin("https://www.google.com/search?q=flats+near+me", "https://homearea.info")).toBe("https://www.google.com");
  expect(referrerOrigin("https://homearea.info/gb#s=abc", "https://homearea.info")).toBe("");
  expect(referrerOrigin("", "https://homearea.info")).toBe("");
});

test("events are a name and an id, sent once per page load, except clicks", () => {
  start();
  sent = [];
  track("search", "us-sc");
  track("search", "us-sc");
  track("search", "gb");
  track("listing", "gb");
  track("listing", "gb");
  expect(sent.map((u) => params(u))).toEqual([
    { p: "search/us-sc", t: "search/us-sc", e: "true" },
    { p: "search/gb", t: "search/gb", e: "true" },
    { p: "listing/gb", t: "listing/gb", e: "true" },
    { p: "listing/gb", t: "listing/gb", e: "true" },
  ]);
});

test("a detail that isn't an id is dropped, never sent", () => {
  start();
  sent = [];
  track("region", "10 Downing Street, London");
  track("help", null);
  expect(sent.map((u) => params(u).p)).toEqual(["region", "help"]);
});

test("script errors are counted by kind once, never their text", () => {
  start();
  sent = [];
  dispatchEvent(new ErrorEvent("error", { message: "secret at 51.5,-0.1" }));
  dispatchEvent(new ErrorEvent("error", { message: "again" }));
  expect(sent.map((u) => params(u).p)).toEqual(["error/script"]);
  expect(sent[0].href).not.toContain("secret");
});
