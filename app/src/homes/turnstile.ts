/**
 * Cloudflare Turnstile, the check that a person (not a script) is asking for homes. Its script
 * is fetched the first time a token is needed and never before. The widget lives in an element
 * the Homes sheet provides, and shows itself only if it needs the person to do something.
 */

import { HomesError } from "./client";
import { track } from "../analytics";
import { useApp } from "../state/store";

interface TurnstileApi {
  render(el: HTMLElement, opts: Record<string, unknown>): string;
  reset(id: string): void;
  remove(id: string): void;
}

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

export const TURNSTILE_SCRIPT = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
/** A check that takes longer than this, or asks the person to do something, is counted (`homes-check-slow`). */
export const SLOW_MS = 10_000;
/** With no answer and nothing for the person to do after this long, the check (or the loading of its script) has failed. */
const TIMEOUT_MS = 45_000;

let loading: Promise<TurnstileApi> | null = null;

/**
 * Turnstile's script, fetched once. A request that is refused fails at once; one that is
 * neither answered nor refused (a stalled connection, a blocker that swallows it) fails after
 * the same wait the check itself gets, so the sheet always ends up somewhere with "Try again".
 */
function loadScript(src: string, timeoutMs = TIMEOUT_MS): Promise<TurnstileApi> {
  if (window.turnstile) return Promise.resolve(window.turnstile);
  loading ??= new Promise<TurnstileApi>((resolve, reject) => {
    const s = document.createElement("script");
    const fail = (why: string) => {
      clearTimeout(timer);
      s.onload = s.onerror = null;
      s.remove(); // the next try asks afresh
      reject(new Error(why));
    };
    const timer = setTimeout(() => fail("turnstile script timed out"), timeoutMs);
    s.src = src;
    s.async = true;
    s.onload = () => {
      if (!window.turnstile) return fail("turnstile missing");
      clearTimeout(timer);
      resolve(window.turnstile);
    };
    s.onerror = () => fail("turnstile script blocked");
    document.head.appendChild(s);
  }).catch((e) => {
    loading = null; // a later press may try again
    throw e;
  });
  return loading;
}

export class HumanCheck {
  private el: HTMLElement | null = null;
  private widget: string | null = null;
  private api: TurnstileApi | null = null;
  private waiting: { resolve(token: string): void; reject(e: unknown): void } | null = null;
  private timer: ReturnType<typeof setTimeout> | undefined;
  /** told when the widget needs the person (true) and when it is done with them (false) */
  onInteractive: ((needed: boolean) => void) | null = null;
  /** when the current request for a token began, and whether the widget asked the person to do something */
  private startedAt = 0;
  private asked = false;

  constructor(
    private readonly siteKey: string,
    private readonly scriptUrl = TURNSTILE_SCRIPT,
    /** what the check is for: a slow one before homes is counted (analytics.ts); the feedback form's isn't */
    private readonly purpose: "homes" | "feedback" | "alerts" = "homes",
    private readonly now: () => number = () => Date.now(),
  ) {}

  /** Where the widget may draw itself. Null when the sheet has gone. */
  mount(el: HTMLElement | null): void {
    if (el === this.el) return;
    this.drop(new DOMException("Aborted", "AbortError"));
    this.el = el;
  }

  private drop(reason: unknown): void {
    clearTimeout(this.timer);
    if (this.widget && this.api) {
      try {
        this.api.remove(this.widget);
      } catch {
        // already gone with its element
      }
    }
    this.widget = null;
    this.onInteractive?.(false);
    const w = this.waiting;
    this.waiting = null;
    w?.reject(reason);
  }

  private settle(token: string | null, why = "failed"): void {
    clearTimeout(this.timer);
    const w = this.waiting;
    this.waiting = null;
    if (!w) return;
    // does the check lose people before they see any homes? (Andrew, 2026-12-13: count it, no contents)
    if (this.purpose === "homes" && (this.asked || this.now() - this.startedAt > SLOW_MS)) track("homes-check-slow", useApp.getState().regionId);
    if (token) return w.resolve(token);
    // a widget that failed is thrown away, so trying again starts a clean one
    if (this.widget && this.api) {
      try {
        this.api.remove(this.widget);
      } catch {
        // already gone
      }
    }
    this.widget = null;
    w.reject(new HomesError("check", undefined, why));
  }

  private arm(): void {
    clearTimeout(this.timer);
    this.timer = setTimeout(() => this.settle(null, "timeout"), TIMEOUT_MS);
  }

  /** A new token. Rejects with a `check` error if the widget can't load, fails or times out. */
  async token(signal?: AbortSignal): Promise<string> {
    if (!this.el) throw new HomesError("check", undefined, "no_place");
    if (this.waiting) this.settle(null, "superseded");
    this.startedAt = this.now();
    this.asked = false;
    let api: TurnstileApi;
    try {
      api = this.api = await loadScript(this.scriptUrl);
    } catch {
      throw new HomesError("check", undefined, "script");
    }
    const el = this.el;
    if (!el || signal?.aborted) throw new DOMException("Aborted", "AbortError");
    return new Promise<string>((resolve, reject) => {
      this.waiting = { resolve, reject };
      signal?.addEventListener("abort", () => {
        if (this.waiting?.resolve === resolve) {
          this.waiting = null;
          clearTimeout(this.timer);
          reject(new DOMException("Aborted", "AbortError"));
        }
      });
      this.arm();
      try {
        if (this.widget) api.reset(this.widget);
        else
          this.widget = api.render(el, {
            sitekey: this.siteKey,
            theme: "light",
            size: "flexible",
            appearance: "interaction-only",
            callback: (token: string) => this.settle(token),
            "error-callback": (code: unknown) => {
              this.settle(null, `error_${String(code)}`);
              return true; // handled: Turnstile need not log it
            },
            // a token nobody used ran out; the next request asks for a new one
            "expired-callback": () => undefined,
            "timeout-callback": () => {
              this.onInteractive?.(false);
              this.settle(null, "timeout");
            },
            "unsupported-callback": () => this.settle(null, "unsupported"),
            "before-interactive-callback": () => {
              this.asked = true;
              clearTimeout(this.timer); // the person is answering it; Turnstile times that itself
              this.onInteractive?.(true);
            },
            "after-interactive-callback": () => {
              this.onInteractive?.(false);
              this.arm();
            },
          });
      } catch {
        this.settle(null, "render");
      }
    });
  }
}
