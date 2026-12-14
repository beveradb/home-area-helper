import { useEffect, useRef, useState } from "react";
import { track } from "../analytics";
import { LISTINGS_URL } from "../config";
import NAMES from "../seo/names.json";
import { type Action, type AlertState, actOnAlert, dateWords, type PageResult, parseFragment, searchSummary, viewAlert } from "./client";
import "./alerts.css";

/** The listings service: an override (development, e2e), else production's. */
export const alertService = () => LISTINGS_URL ?? "https://listings.homearea.info";

const NOT_FOUND = "This alert has ended, or the link is out of date.";
const FAILED: Record<Exclude<PageResult, { ok: true }>["why"], string> = {
  ended: NOT_FOUND,
  rate: "That’s a lot of requests from here in a short time. Try again in a minute.",
  offline: "Couldn’t reach the server. Check your connection and try again.",
  unavailable: "Couldn’t reach the alert just now. Try again in a few minutes.",
};

/** The area's outline, drawn flat (longitude scaled by latitude), to recognise it by. */
export function shapePath(rings: number[][][], size = 200): { d: string; w: number; h: number } {
  const pts = rings.flat();
  const lats = pts.map((p) => p[1]);
  const mid = ((Math.min(...lats) + Math.max(...lats)) / 2) * (Math.PI / 180);
  const xy = (p: number[]) => [p[0] * Math.cos(mid), -p[1]];
  const all = pts.map(xy);
  const [x0, y0] = [Math.min(...all.map((p) => p[0])), Math.min(...all.map((p) => p[1]))];
  const span = Math.max(Math.max(...all.map((p) => p[0])) - x0, Math.max(...all.map((p) => p[1])) - y0) || 1;
  const k = size / span;
  const d = rings
    .map((r) => r.map((p, i) => { const [x, y] = xy(p); return `${i ? "L" : "M"}${((x - x0) * k).toFixed(1)} ${((y - y0) * k).toFixed(1)}`; }).join("") + "Z")
    .join("");
  const w = Math.max(...all.map((p) => (p[0] - x0) * k));
  const h = Math.max(...all.map((p) => (p[1] - y0) * k));
  return { d, w: Math.max(w, 1), h: Math.max(h, 1) };
}

type Done = "confirm" | "keep" | "delete" | null;

/**
 * homearea.info/alerts#<token>: an alert's page, from the links in its emails. Opening it changes nothing
 * (mail scanners open links); each change is a button press.
 */
export function AlertPage({ hash = typeof location === "undefined" ? "" : location.hash, service = alertService(), view = viewAlert, act = actOnAlert }: {
  hash?: string;
  service?: string;
  view?: typeof viewAlert;
  act?: typeof actOnAlert;
}) {
  const parsed = parseFragment(hash);
  const [state, setState] = useState<AlertState | null>(null);
  const [error, setError] = useState<string | null>(parsed ? null : NOT_FOUND);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState<Done>(null);
  const focus = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!parsed) return;
    let live = true;
    void view(service, parsed.token).then((r) => {
      if (!live) return;
      if (r.ok && r.state.status !== "deleted") setState(r.state as AlertState);
      else setError(r.ok ? NOT_FOUND : FAILED[r.why]);
    });
    return () => {
      live = false;
    };
    // the token is the page's whole input
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [parsed?.token, service, view]);

  useEffect(() => {
    focus.current?.focus();
  }, [state]);

  const run = async (action: Action) => {
    if (!parsed || busy) return;
    setBusy(true);
    const r = await act(service, parsed.token, action);
    setBusy(false);
    if (!r.ok) return setError(FAILED[r.why]);
    if (r.state.status === "deleted") setState(null);
    else setState(r.state as AlertState);
    setDone(action);
    const region = state?.region ?? null;
    track(action === "confirm" ? "alert-confirmed" : action === "keep" ? "alert-kept" : "alert-stopped", region);
  };

  const home = (
    <a className="link" href="/">
      Back to homearea.info
    </a>
  );

  if (done === "delete")
    return (
      <main className="alert-page">
        <h1>Alert stopped</h1>
        <p>We’ve deleted your email address and this search. You won’t hear from us about it again.</p>
        {home}
      </main>
    );
  if (error)
    return (
      <main className="alert-page">
        <h1>Your home alert</h1>
        <p>{error}</p>
        {home}
      </main>
    );
  if (!state)
    return (
      <main className="alert-page" aria-busy="true">
        <h1>Your home alert</h1>
        <p className="hint">Loading…</p>
      </main>
    );

  const name = (NAMES as Record<string, string>)[state.region] ?? state.region;
  const money = (n: number) => {
    try {
      return new Intl.NumberFormat("en-GB", { style: "currency", currency: state.currency || "USD", currencyDisplay: "narrowSymbol", maximumFractionDigits: 0 }).format(n);
    } catch {
      return Math.round(n).toLocaleString("en-GB");
    }
  };
  const shape = shapePath(state.polygon.coordinates);
  const until = dateWords(state.expires);
  const intent = parsed?.intent ?? null;
  const pending = state.status === "pending";
  return (
    <main className="alert-page">
      <h1>Your home alert</h1>
      {done === "confirm" && <p role="status" className="alert-done">Confirmed. The first email comes when a new home that fits is listed.</p>}
      {done === "keep" && <p role="status" className="alert-done">Kept until {until}.</p>}
      <p>{pending ? "Not confirmed yet: nothing is sent until you confirm." : `Active until ${until}. One email a day, only when there’s something new.`}</p>
      <p className="alert-search">
        {searchSummary(state.channel, state.filters, money)} · {name}
      </p>
      <svg className="alert-shape" viewBox={`-4 -4 ${shape.w + 8} ${shape.h + 8}`} role="img" aria-label="The area this alert watches">
        <path d={shape.d} fillRule="evenodd" />
      </svg>
      {state.link && (
        <a className="link" href={state.link}>
          See this search on the map
        </a>
      )}
      <p className="hint">Emails go to {state.email}.</p>
      <div className="actions">
        {pending ? (
          <button ref={intent !== "stop" ? focus : undefined} className="btn primary wide" disabled={busy} onClick={() => void run("confirm")}>
            Confirm the alert
          </button>
        ) : (
          <button ref={intent === "keep" ? focus : undefined} className="btn primary wide" disabled={busy || done === "keep"} onClick={() => void run("keep")}>
            Keep it for 30 more days
          </button>
        )}
        <button ref={intent === "stop" ? focus : undefined} className="btn wide" disabled={busy} onClick={() => void run("delete")}>
          Stop and delete
        </button>
      </div>
      {home}
    </main>
  );
}

export default AlertPage;
