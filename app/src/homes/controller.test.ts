import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { HomesError, type LookupResult } from "./client";
import { DEBOUNCE_MS, HomesController, type HomesState, MAX_HELD } from "./controller";
import type { BBox, Listing, LookupRequest } from "./types";

const REGION: BBox = [-83.9, 31.6, -78, 35.7];
const square = (w: number, s: number, e: number, n: number) => [[w, s], [e, s], [e, n], [w, n], [w, s]];
const AREA = [square(-80.0, 32.7, -79.9, 32.8)];
const VIEW: BBox = [-79.99, 32.71, -79.91, 32.79];
const home = (id: string, lon = -79.95, lat = 32.75): Listing => ({ id, lat, lon, url: `https://www.redfin.com/${id}`, source: "redfin" });
const result = (listings: Listing[], more: Partial<LookupResult> = {}): LookupResult => ({ source: "redfin", fetchedAt: "", cached: true, partial: false, incomplete: false, truncated: false, fields: [], attribution: { text: "Listings via Redfin", url: "https://www.redfin.com" }, listings, ...more });

type Lookup = (req: LookupRequest, opts: { signal?: AbortSignal; onProgress?(l: Listing[]): void }) => Promise<LookupResult>;

function setup(lookup: Lookup) {
  const states: HomesState[] = [];
  const spy = vi.fn(lookup);
  const ctl = new HomesController({ lookup: spy, region: "us-sc", regionBBox: REGION, emit: (s) => states.push(s) });
  ctl.setArea(AREA);
  ctl.setQuery("buy", {});
  ctl.setView(VIEW);
  return { ctl, spy, states, last: () => states.at(-1)! };
}
const tick = (ms: number) => vi.advanceTimersByTimeAsync(ms);

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

test("nothing is asked until it is started, however the map moves", async () => {
  const { ctl, spy } = setup(async () => result([]));
  ctl.setView([-79.98, 32.72, -79.92, 32.78]);
  await tick(5000);
  expect(spy).not.toHaveBeenCalled();
});

test("starting asks at once, for the area clipped to the view, with only the four fields", async () => {
  const { ctl, spy, last } = setup(async () => result([home("a"), home("b")]));
  ctl.setQuery("buy", { maxPrice: 900000, minBeds: undefined });
  ctl.start();
  await tick(0);
  expect(spy).toHaveBeenCalledTimes(1);
  const req = spy.mock.calls[0][0];
  expect(Object.keys(req).sort()).toEqual(["channel", "filters", "polygon", "region"]);
  expect(req).toMatchObject({ region: "us-sc", channel: "buy", filters: { maxPrice: 900000 } });
  expect(req.polygon.coordinates[0]).toEqual(expect.arrayContaining([[-79.99, 32.71], [-79.91, 32.79]]));
  expect(last()).toMatchObject({ status: { kind: "ready" }, attribution: { text: "Listings via Redfin" } });
  expect(last().inView).toHaveLength(2);
});

test("with no filters set, the request carries no filters at all", async () => {
  const { ctl, spy } = setup(async () => result([]));
  ctl.start();
  await tick(0);
  expect(Object.keys(spy.mock.calls[0][0]).sort()).toEqual(["channel", "polygon", "region"]);
});

test("a moved map asks again only after the pause, and never while it is still moving", async () => {
  const { ctl, spy } = setup(async () => result([]));
  ctl.start();
  await tick(0);
  ctl.setView([-79.97, 32.73, -79.9, 32.8]);
  await tick(DEBOUNCE_MS - 50);
  expect(spy).toHaveBeenCalledTimes(1);
  ctl.moving(); // dragging again before the pause is over
  await tick(2000);
  expect(spy).toHaveBeenCalledTimes(1);
  ctl.setView([-79.96, 32.74, -79.9, 32.81]);
  await tick(DEBOUNCE_MS);
  expect(spy).toHaveBeenCalledTimes(2);
});

test("a request overtaken by a newer one is cancelled, and its answer is not shown", async () => {
  const signals: AbortSignal[] = [];
  let n = 0;
  const { ctl, last } = setup((_req, opts) => {
    signals.push(opts.signal!);
    const mine = ++n;
    return new Promise((resolve) => setTimeout(() => resolve(result([home(mine === 1 ? "old" : "new")])), mine === 1 ? 5000 : 100));
  });
  ctl.start();
  await tick(0);
  ctl.setQuery("rent", {});
  expect(signals[0].aborted).toBe(true);
  await tick(DEBOUNCE_MS + 6000);
  expect(last().homes.map((h) => h.id)).toEqual(["new"]);
});

test("zooming in after a whole answer asks nothing new; changing a filter does", async () => {
  const { ctl, spy, last } = setup(async () => result([home("a", -79.95, 32.75), home("b", -79.985, 32.715)]));
  ctl.start();
  await tick(0);
  ctl.setView([-79.97, 32.73, -79.93, 32.77]);
  await tick(DEBOUNCE_MS);
  expect(spy).toHaveBeenCalledTimes(1);
  expect(last().status.kind).toBe("ready");
  expect(last().inView.map((h) => h.id)).toEqual(["a"]); // the count follows the view
  ctl.setQuery("buy", { minBeds: 3 });
  expect(last().homes).toEqual([]);
  await tick(DEBOUNCE_MS);
  expect(spy).toHaveBeenCalledTimes(2);
});

test("a truncated answer is not taken as covering the view", async () => {
  const { ctl, spy, last } = setup(async () => result([home("a")], { truncated: true }));
  ctl.start();
  await tick(0);
  expect(last()).toMatchObject({ status: { kind: "ready" }, truncated: true });
  ctl.setView([-79.97, 32.73, -79.93, 32.77]);
  await tick(DEBOUNCE_MS);
  expect(spy).toHaveBeenCalledTimes(2);
});

test("homes outside the area are never shown, whatever the service returns", async () => {
  const { ctl, last } = setup(async () => result([home("in"), home("out", -79.85, 32.75), home("nan", Number.NaN, 32.75)]));
  ctl.start();
  await tick(0);
  expect(last().homes.map((h) => h.id)).toEqual(["in"]);
});

test("a view too wide for one request asks nothing and says to zoom in", async () => {
  const states: HomesState[] = [];
  const spy = vi.fn(async () => result([]));
  const ctl = new HomesController({ lookup: spy, region: "us-sc", regionBBox: REGION, emit: (s) => states.push(s) });
  ctl.setArea([square(-80.4, 32.5, -79.8, 33.1)]);
  ctl.setView([-80.5, 32.4, -79.7, 33.2]);
  ctl.start();
  await tick(0);
  expect(spy).not.toHaveBeenCalled();
  expect(states.at(-1)!.status).toMatchObject({ kind: "zoom", fitsArea: false });
  // zoomed in on a corner of it: now it asks
  ctl.setView([-79.9, 33.0, -79.75, 33.15]);
  await tick(DEBOUNCE_MS);
  expect(spy).toHaveBeenCalledTimes(1);
});

test("the service saying too_wide is the same prompt, and an area out of view is said plainly", async () => {
  const wide = setup(async () => {
    throw new HomesError("too_wide");
  });
  wide.ctl.start();
  await tick(0);
  expect(wide.last().status.kind).toBe("zoom");
  const away = setup(async () => result([]));
  away.ctl.setView([-79.5, 32.7, -79.4, 32.8]);
  away.ctl.start();
  await tick(0);
  expect(away.spy).not.toHaveBeenCalled();
  expect(away.last().status.kind).toBe("away");
});

test("homes arrive as they are found, and at most three pieces of an area are asked for", async () => {
  // five strips of one area in view
  const teeth: number[][] = [[-80.0, 32.7]];
  for (let i = 0; i < 5; i++) {
    const x = -80.0 + i * 0.02;
    teeth.push([x, 32.8], [x + 0.01, 32.8], [x + 0.01, 32.72]);
    if (i < 4) teeth.push([x + 0.02, 32.72]);
  }
  teeth.push([-79.91, 32.7], [-80.0, 32.7]);
  const states: HomesState[] = [];
  const spy = vi.fn<Lookup>(async (_r, opts) => {
    opts.onProgress?.([home("early", -79.995, 32.78)]);
    return result([home("early", -79.995, 32.78)]);
  });
  const ctl = new HomesController({ lookup: spy, region: "us-sc", regionBBox: REGION, emit: (s) => states.push(s) });
  ctl.setArea([teeth]);
  ctl.setView([-80.1, 32.75, -79.8, 32.9]);
  ctl.start();
  await tick(0);
  expect(spy).toHaveBeenCalledTimes(3);
  expect(states.some((s) => s.status.kind === "loading" && s.status.more && s.homes.length === 1)).toBe(true);
});

describe("when it goes wrong", () => {
  test("a short limit is waited out; a long one is said with its time", async () => {
    let fail = true;
    const { ctl, spy, last } = setup(async () => {
      if (fail) throw new HomesError("limit", 30);
      return result([home("a")]);
    });
    ctl.start();
    await tick(0);
    expect(last().status).toMatchObject({ kind: "limit" });
    fail = false;
    await tick(31_000);
    expect(spy).toHaveBeenCalledTimes(2);
    expect(last().status.kind).toBe("ready");

    const long = setup(async () => {
      throw new HomesError("limit", 1500);
    });
    long.ctl.start();
    await tick(0);
    const st = long.last().status;
    expect(st.kind === "limit" && st.until! - Date.now()).toBe(1_500_000);
    long.ctl.setView([-79.97, 32.73, -79.93, 32.77]); // moving the map doesn't ask while limited
    await tick(DEBOUNCE_MS * 3);
    expect(long.spy).toHaveBeenCalledTimes(1);
  });

  for (const kind of ["unavailable", "offline", "check"] as const)
    test(`${kind} is shown, and Try again asks again`, async () => {
      let fail = true;
      const { ctl, spy, last } = setup(async () => {
        if (fail) throw new HomesError(kind);
        return result([home("a")]);
      });
      ctl.start();
      await tick(0);
      expect(last().status.kind).toBe(kind);
      fail = false;
      ctl.retry();
      await tick(0);
      expect(spy).toHaveBeenCalledTimes(2);
      expect(last().status.kind).toBe("ready");
    });
});

test("stopping cancels what is in flight, clears the homes and asks nothing more", async () => {
  let signal: AbortSignal | undefined;
  const { ctl, spy, last } = setup((_r, opts) => {
    signal = opts.signal;
    return new Promise(() => undefined);
  });
  ctl.start();
  await tick(0);
  ctl.stop();
  expect(signal?.aborted).toBe(true);
  expect(last()).toMatchObject({ status: { kind: "idle" }, homes: [] });
  ctl.setView([-79.97, 32.73, -79.93, 32.77]);
  await tick(5000);
  expect(spy).toHaveBeenCalledTimes(1);
});

test("memory is bounded: far-away homes are dropped after a long pan", async () => {
  let call = 0;
  const { ctl, last } = setup(async () => {
    const base = call++ * 1000;
    return result(Array.from({ length: 900 }, (_, i) => home(`h${base + i}`, -79.999 + ((base + i) % 97) * 0.001, 32.701 + ((base + i) % 89) * 0.001)), { truncated: true });
  });
  ctl.start();
  await tick(0);
  for (let i = 0; i < 3; i++) {
    ctl.setView([-79.98 + i * 0.001, 32.72, -79.92, 32.78]);
    await tick(DEBOUNCE_MS);
  }
  expect(last().homes.length).toBeLessThanOrEqual(MAX_HELD);
  expect(last().homes.length).toBeGreaterThan(1000);
});

test("once the whole area has been answered, moving the map asks nothing more", async () => {
  const { ctl, spy } = setup(async () => result([home("a")]));
  ctl.setView([-80.05, 32.65, -79.85, 32.85]); // all of it in view
  ctl.start();
  await tick(0);
  ctl.setView([-79.97, 32.6, -79.8, 32.77]); // a different part
  await tick(DEBOUNCE_MS);
  expect(spy).toHaveBeenCalledTimes(1);
});
