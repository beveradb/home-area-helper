import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { HumanCheck } from "./turnstile";

const SCRIPT = "https://challenges.test/api.js";
const scripts = () => [...document.head.querySelectorAll<HTMLScriptElement>(`script[src="${SCRIPT}"]`)];

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  vi.useRealTimers();
  scripts().forEach((s) => s.remove());
  delete window.turnstile;
});

function mounted() {
  const check = new HumanCheck("site-key", SCRIPT);
  check.mount(document.createElement("div"));
  return check;
}

// the script is loaded once per page, so the order matters here: the load that works comes last
test("a blocked script fails at once, as before", async () => {
  const check = mounted();
  const p = check.token().catch((e: unknown) => e);
  await vi.advanceTimersByTimeAsync(0);
  scripts()[0].dispatchEvent(new Event("error"));
  expect(await p).toMatchObject({ kind: "check", code: "script" });
  expect(vi.getTimerCount()).toBe(0);
});

test("a script that never loads ends as a failed check, and the next try starts a new one", async () => {
  const check = mounted();
  let outcome: unknown = "pending";
  check.token().then(
    (t) => (outcome = t),
    (e: unknown) => (outcome = e),
  );
  await vi.advanceTimersByTimeAsync(0);
  expect(scripts()).toHaveLength(1); // asked for, and (in jsdom) never answered
  await vi.advanceTimersByTimeAsync(44_900);
  expect(outcome).toBe("pending");
  await vi.advanceTimersByTimeAsync(200);
  expect(outcome).toMatchObject({ name: "HomesError", kind: "check", code: "script" });
  expect(scripts()).toHaveLength(0);
  expect(vi.getTimerCount()).toBe(0);

  // "Try again": a new script, which this time arrives
  const again = check.token();
  await vi.advanceTimersByTimeAsync(0);
  expect(scripts()).toHaveLength(1);
  const render = vi.fn((_el: HTMLElement, o: Record<string, unknown>) => {
    (o.callback as (t: string) => void)("token-1");
    return "w";
  });
  window.turnstile = { render, reset: vi.fn(), remove: vi.fn() };
  scripts()[0].dispatchEvent(new Event("load"));
  await expect(again).resolves.toBe("token-1");
  await vi.advanceTimersByTimeAsync(120_000); // the first try's clock is not still running
  expect(vi.getTimerCount()).toBe(0);
});
