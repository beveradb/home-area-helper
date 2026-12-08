import { describe, expect, test, vi } from "vitest";
import { cleanListing, cleanNotes, HomesError, ListingsClient, MAX_REPEATS, PARTIAL_PAUSE_MS, safeUrl } from "./client";
import type { LookupRequest } from "./types";

const REQ: LookupRequest = { region: "us-sc", channel: "buy", polygon: { type: "Polygon", coordinates: [[[-79.95, 32.77], [-79.93, 32.77], [-79.93, 32.79], [-79.95, 32.77]]] } };
const listing = (id: string) => ({ id, lat: 32.78, lon: -79.94, url: `https://www.redfin.com/${id}`, source: "redfin" });
const answer = (ids: string[], more: Record<string, unknown> = {}) => ({ source: "redfin", fetchedAt: "now", cached: false, partial: false, incomplete: false, truncated: false, fields: [], attribution: { text: "Listings via Redfin", url: "https://www.redfin.com" }, listings: ids.map(listing), ...more });
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

interface Call {
  path: string;
  body: Record<string, unknown>;
  auth: string | null;
  init: RequestInit;
}

/** A service that answers from a script: one function per request, in order. */
function service(script: ((c: Call) => Response | Promise<Response>)[]) {
  const calls: Call[] = [];
  const fetch = vi.fn(async (url: string | URL | Request, init?: RequestInit) => {
    const call = { path: new URL(String(url)).pathname, body: JSON.parse(String(init?.body)), auth: new Headers(init?.headers).get("Authorization"), init: init! };
    calls.push(call);
    const next = script[calls.length - 1];
    if (!next) throw new Error(`unexpected request ${calls.length}: ${call.path}`);
    return next(call);
  });
  return { fetch: fetch as unknown as typeof globalThis.fetch, calls };
}

const session = (token = "s1", expiresAt = 2_000_000) => () => json(200, { token, expiresAt, lookupsLeft: 30 });

function client(script: Parameters<typeof service>[0], opts: { now?: () => number; online?: () => boolean; sleep?: (ms: number, signal?: AbortSignal) => Promise<void> } = {}) {
  const svc = service(script);
  let n = 0;
  const humanCheck = vi.fn(async () => `turnstile-${++n}`);
  const c = new ListingsClient({ url: "https://listings.test", fetch: svc.fetch, humanCheck, now: opts.now ?? (() => 1_000_000_000), online: opts.online, sleep: opts.sleep ?? (async () => undefined) });
  return { c, humanCheck, calls: svc.calls };
}

describe("the first lookup", () => {
  test("passes the human check, opens a session, then asks with it", async () => {
    const { c, calls, humanCheck } = client([session(), () => json(200, answer(["a", "b"]))]);
    const res = await c.lookup(REQ);
    expect(res.listings.map((l) => l.id)).toEqual(["a", "b"]);
    expect(calls.map((x) => x.path)).toEqual(["/v1/session", "/v1/listings"]);
    expect(calls[0].body).toEqual({ turnstileToken: "turnstile-1" });
    expect(calls[1].auth).toBe("Bearer s1");
    expect(humanCheck).toHaveBeenCalledTimes(1);
  });

  test("sends only the region, the channel, the polygon and the filters, with no cookies or referrer", async () => {
    const { c, calls } = client([session(), () => json(200, answer([]))]);
    await c.lookup({ ...REQ, filters: { maxPrice: 900000, minBeds: 2 } });
    expect(Object.keys(calls[1].body).sort()).toEqual(["channel", "filters", "polygon", "region"]);
    expect(calls[1].body.filters).toEqual({ maxPrice: 900000, minBeds: 2 });
    expect(calls[1].init.credentials).toBe("omit");
    expect(calls[1].init.referrerPolicy).toBe("no-referrer");
  });

  test("the session is reused: one human check for many lookups, even two at once", async () => {
    const { c, calls, humanCheck } = client([session(), () => json(200, answer(["a"])), () => json(200, answer(["b"])), () => json(200, answer(["c"]))]);
    await Promise.all([c.lookup(REQ), c.lookup(REQ)]);
    await c.lookup(REQ);
    expect(humanCheck).toHaveBeenCalledTimes(1);
    expect(calls.filter((x) => x.path === "/v1/session")).toHaveLength(1);
  });
});

describe("a session that has run out", () => {
  test("refused mid-use: one new session, quietly, and the request is asked again once", async () => {
    const { c, calls, humanCheck } = client([session("old"), () => json(401, { error: "session" }), session("new"), () => json(200, answer(["a"]))]);
    const res = await c.lookup(REQ);
    expect(res.listings).toHaveLength(1);
    expect(calls.map((x) => x.auth)).toEqual([null, "Bearer old", null, "Bearer new"]);
    expect(calls[2].body).toEqual({ turnstileToken: "turnstile-2" }); // a fresh token, not the used one
    expect(humanCheck).toHaveBeenCalledTimes(2);
  });

  test("refused again after renewing: no loop, homes are unavailable", async () => {
    const { c, calls } = client([session("old"), () => json(401, { error: "session" }), session("new"), () => json(401, { error: "session" })]);
    await expect(c.lookup(REQ)).rejects.toMatchObject({ kind: "unavailable", code: "session" });
    expect(calls).toHaveLength(4);
  });

  test("known to be past its time: renewed before asking", async () => {
    let now = 1_000_000_000;
    const { c, calls } = client([session("s1", 1_000_100), () => json(200, answer([])), session("s2", 1_002_000), () => json(200, answer([]))], { now: () => now });
    await c.lookup(REQ);
    now += 95_000; // within 15 s of the end
    await c.lookup(REQ);
    expect(calls.map((x) => x.auth)).toEqual([null, "Bearer s1", null, "Bearer s2"]);
  });
});

describe("partial answers", () => {
  test("the same request is repeated until it is whole, and the homes add up", async () => {
    const seen: number[] = [];
    const { c, calls } = client([session(), () => json(200, answer(["a"], { partial: true, incomplete: true })), () => json(200, answer(["a", "b"], { partial: true, incomplete: true })), () => json(200, answer(["a", "b", "c"]))]);
    const res = await c.lookup(REQ, { onProgress: (l) => seen.push(l.length) });
    expect(res.listings.map((l) => l.id)).toEqual(["a", "b", "c"]);
    expect(res).toMatchObject({ partial: false, incomplete: false });
    expect(seen).toEqual([1, 2]);
    expect(calls.slice(1).every((x) => JSON.stringify(x.body) === JSON.stringify(REQ))).toBe(true);
  });

  test("it stops after four repeats and says some homes couldn't be loaded", async () => {
    const always = () => json(200, answer(["a"], { partial: true, incomplete: true }));
    const { c, calls } = client([session(), ...Array.from({ length: MAX_REPEATS + 1 }, () => always)]);
    const res = await c.lookup(REQ);
    expect(calls.filter((x) => x.path === "/v1/listings")).toHaveLength(MAX_REPEATS + 1);
    expect(res).toMatchObject({ partial: false, incomplete: true });
  });

  test("truncated on any round stays truncated", async () => {
    const { c } = client([session(), () => json(200, answer(["a"], { partial: true, truncated: true })), () => json(200, answer(["b"]))]);
    expect((await c.lookup(REQ)).truncated).toBe(true);
  });
});

describe("between the repeats of a partial answer", () => {
  test("there is a short pause before each repeat, and none after the last answer", async () => {
    const order: string[] = [];
    const sleep = vi.fn(async (ms: number, _signal?: AbortSignal) => void order.push(`sleep ${ms}`));
    const part = () => (order.push("ask"), json(200, answer(["a"], { partial: true })));
    const { c } = client([session(), part, part, () => (order.push("ask"), json(200, answer(["a", "b"])))], { sleep });
    const abort = new AbortController();
    await c.lookup(REQ, { signal: abort.signal });
    expect(PARTIAL_PAUSE_MS).toBe(400);
    expect(order).toEqual(["ask", "sleep 400", "ask", "sleep 400", "ask"]);
    expect(sleep.mock.calls.every((x) => x[1] === abort.signal)).toBe(true);
  });

  test("a lookup cancelled during the pause asks nothing more", async () => {
    vi.useFakeTimers();
    try {
      const svc = service([session(), () => json(200, answer(["a"], { partial: true }))]);
      // the real pause, on the real (faked) clock
      const c = new ListingsClient({ url: "https://listings.test", fetch: svc.fetch, humanCheck: async () => "t", now: () => 1_000_000_000 });
      const abort = new AbortController();
      const done = c.lookup(REQ, { signal: abort.signal }).catch((e: unknown) => e);
      await vi.advanceTimersByTimeAsync(PARTIAL_PAUSE_MS - 100);
      expect(svc.calls).toHaveLength(2); // still pausing
      abort.abort();
      expect(await done).toMatchObject({ name: "AbortError" });
      await vi.advanceTimersByTimeAsync(5000);
      expect(svc.calls).toHaveLength(2);
      expect(vi.getTimerCount()).toBe(0);
    } finally {
      vi.useRealTimers();
    }
  });
});

describe("links that are not https", () => {
  test("safeUrl gives back only an https address", () => {
    expect(safeUrl("https://www.redfin.com/a?b=1")).toBe("https://www.redfin.com/a?b=1");
    for (const bad of ["javascript:alert(1)", "data:text/html,<script>alert(1)</script>", "http://www.redfin.com/a", "//www.redfin.com/a", "/home/1", "not a url", "https://", " ", "", null, undefined, 7, {}, ["https://a.test"]]) expect(safeUrl(bad)).toBeNull();
  });

  test("a listing whose link is not https is dropped", async () => {
    const urls = ["javascript:alert(1)", "data:text/html,hi", "http://www.redfin.com/b", "ht!tp://nope", undefined, "https://www.redfin.com/ok"];
    const listings = urls.map((url, i) => ({ ...listing(`l${i}`), url }));
    const seen: string[][] = [];
    const { c } = client([session(), () => json(200, answer([], { listings, partial: true })), () => json(200, answer([], { listings }))]);
    const res = await c.lookup(REQ, { onProgress: (l) => seen.push(l.map((x) => x.id)) });
    expect(res.listings.map((l) => l.id)).toEqual(["l5"]);
    expect(seen).toEqual([["l5"]]); // nor is it shown while more is being fetched
  });

  test("a photo that is not https is removed, and its listing kept", async () => {
    const photos = ["http://img.test/a.jpg", "javascript:alert(1)", "data:image/png;base64,AAAA", "nope", "https://img.test/ok.jpg"];
    const listings = photos.map((photo, i) => ({ ...listing(`p${i}`), photo }));
    const { c } = client([session(), () => json(200, answer([], { listings }))]);
    const res = await c.lookup(REQ);
    expect(res.listings.map((l) => l.id)).toEqual(["p0", "p1", "p2", "p3", "p4"]);
    expect(res.listings.map((l) => l.photo)).toEqual([undefined, undefined, undefined, undefined, "https://img.test/ok.jpg"]);
    expect(res.listings.slice(0, 4).every((l) => !("photo" in l))).toBe(true);
  });

  test("the credit keeps its words but loses a link that is not https", async () => {
    const { c } = client([session(), () => json(200, answer(["a"], { attribution: { text: "Listings via Redfin", url: "javascript:alert(1)" } })), () => json(200, answer(["a"]))]);
    expect((await c.lookup(REQ)).attribution).toEqual({ text: "Listings via Redfin", url: "" });
    expect((await c.lookup(REQ)).attribution).toEqual({ text: "Listings via Redfin", url: "https://www.redfin.com" });
  });

  test("things that are not listings at all are dropped", async () => {
    const { c } = client([session(), () => json(200, answer([], { listings: [null, "x", 3, { url: "https://www.redfin.com/noid" }, listing("ok")] }))]);
    expect((await c.lookup(REQ)).listings.map((l) => l.id)).toEqual(["ok"]);
  });
});

describe("what a refusal means to the person", () => {
  const cases: [number, Record<string, unknown>, Partial<HomesError>][] = [
    [429, { error: "rate", retryAfter: 40 }, { kind: "limit", retryAfter: 40 }],
    [429, { error: "quota", retryAfter: 1500 }, { kind: "limit", retryAfter: 1500 }],
    [503, { error: "unavailable", retryAfter: 600 }, { kind: "unavailable" }],
    [400, { error: "too_wide" }, { kind: "too_wide" }],
    [400, { error: "outside_region" }, { kind: "unavailable", code: "outside_region" }],
    [400, { error: "bad_request" }, { kind: "unavailable" }],
    [404, { error: "unknown_region" }, { kind: "unavailable" }],
    [400, { error: "no_client_ip" }, { kind: "unavailable" }],
    [502, {}, { kind: "unavailable", code: "http_502" }],
  ];
  for (const [status, body, want] of cases)
    test(`${status} ${String(body.error ?? "")}`, async () => {
      const { c } = client([session(), () => json(status, body)]);
      await expect(c.lookup(REQ)).rejects.toMatchObject(want);
    });

  test("busy: waits and asks once more", async () => {
    const { c, calls } = client([session(), () => json(503, { error: "busy", retryAfter: 5 }), () => json(200, answer(["a"]))]);
    expect((await c.lookup(REQ)).listings).toHaveLength(1);
    expect(calls).toHaveLength(3);
  });

  test("the network failing is 'offline' when the browser says so, otherwise 'unavailable'", async () => {
    const down = () => {
      throw new TypeError("Failed to fetch");
    };
    await expect(client([down], { online: () => false }).c.lookup(REQ)).rejects.toMatchObject({ kind: "offline" });
    await expect(client([down], { online: () => true }).c.lookup(REQ)).rejects.toMatchObject({ kind: "unavailable" });
  });

  test("a refused human check is tried once more with a new token, then reported", async () => {
    const ok = client([() => json(401, { error: "turnstile" }), session(), () => json(200, answer(["a"]))]);
    expect((await ok.c.lookup(REQ)).listings).toHaveLength(1);
    expect(ok.humanCheck).toHaveBeenCalledTimes(2);
    const bad = client([() => json(401, { error: "turnstile" }), () => json(401, { error: "turnstile" })]);
    await expect(bad.c.lookup(REQ)).rejects.toMatchObject({ kind: "check" });
  });

  test("too many sessions is a limit, and the check being unreachable is 'unavailable'", async () => {
    await expect(client([() => json(429, { error: "rate", retryAfter: 300 })]).c.lookup(REQ)).rejects.toMatchObject({ kind: "limit", retryAfter: 300 });
    await expect(client([() => json(503, { error: "verify_unavailable" })]).c.lookup(REQ)).rejects.toMatchObject({ kind: "unavailable" });
  });
});

test("a cancelled lookup stops with an AbortError and asks nothing more", async () => {
  const abort = new AbortController();
  const { c, calls } = client([
    session(),
    (call) =>
      new Promise<Response>((_, reject) => {
        call.init.signal?.addEventListener("abort", () => reject(new DOMException("Aborted", "AbortError")));
        abort.abort();
      }),
  ]);
  await expect(c.lookup(REQ, { signal: abort.signal })).rejects.toMatchObject({ name: "AbortError" });
  expect(calls).toHaveLength(2);
});

test("a lookup overtaken during the human check doesn't waste the check: the next lookup uses its session", async () => {
  const abort = new AbortController();
  let pass!: (token: string) => void;
  const svc = service([session(), () => json(200, answer(["a"]))]);
  const humanCheck = vi.fn(() => new Promise<string>((resolve) => (pass = resolve)));
  const c = new ListingsClient({ url: "https://listings.test", fetch: svc.fetch, humanCheck, now: () => 1_000_000_000 });
  const first = c.lookup(REQ, { signal: abort.signal });
  const second = c.lookup(REQ);
  abort.abort(); // the map moved while the check was still running
  pass("turnstile-1");
  await expect(first).rejects.toMatchObject({ name: "AbortError" });
  expect((await second).listings).toHaveLength(1);
  expect(humanCheck).toHaveBeenCalledTimes(1);
  expect(svc.calls.map((x) => x.path)).toEqual(["/v1/session", "/v1/listings"]);
});

describe("filters in answers", () => {
  test("tags and the new fields are kept only when well formed", () => {
    const base = { id: "a", lat: 1, lon: 2, url: "https://www.redfin.com/a", source: "redfin" };
    expect(cleanListing({ ...base, tags: ["house", 3, "x".repeat(50)], hoa: 120, availableFrom: "2026-12-20", stories: "2" })).toMatchObject({ tags: ["house"], hoa: 120, availableFrom: "2026-12-20" });
    expect(cleanListing({ ...base, tags: "house", availableFrom: "soon" })).not.toHaveProperty("tags");
    expect(cleanListing({ ...base, availableFrom: "soon" })).not.toHaveProperty("availableFrom");
    // a rent by the month or by the week (New Zealand); any other period is dropped
    expect(cleanListing({ ...base, pricePeriod: "week" })).toMatchObject({ pricePeriod: "week" });
    expect(cleanListing({ ...base, pricePeriod: "month" })).toMatchObject({ pricePeriod: "month" });
    expect(cleanListing({ ...base, pricePeriod: "year" })).not.toHaveProperty("pricePeriod");
  });
  test("notes name known filters only", () => {
    expect(cleanNotes({ without: { student: 12, nope: 3, dogs: -1, types: 1.5 }, unchecked: ["dogs", "nope", 4], lookupsLeft: 7.4 })).toEqual({ without: { student: 12 }, unchecked: ["dogs"], lookupsLeft: 7 });
    expect(cleanNotes({ without: [1], unchecked: "dogs" })).toEqual({});
  });
});
