import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { track } from "../analytics";
import { TURNSTILE_SITE_KEY } from "../config";
import { HumanCheck } from "../homes/turnstile";
import type { Channel, ListingFilters, LookupRequest } from "../homes/types";
import { useApp } from "../state/store";
import { encodeSearch } from "../state/url";
import type { Phrases } from "../words";
import { alertRegions, type CreateResult, createAlert, dateWords, type RegionSlots, resendLink, searchSummary } from "./client";
import "./alerts.css";

/** One answer per service for the life of the page: which regions offer alerts, and whether one is free. */
const slotsBy = new Map<string, Promise<Record<string, RegionSlots>>>();
export const slotsFor = (service: string, load = alertRegions) => {
  let p = slotsBy.get(service);
  if (!p) slotsBy.set(service, (p = load(service)));
  return p;
};
export const forgetSlots = () => slotsBy.clear();

const FAILED: Record<Exclude<CreateResult, { ok: true }>["why"], string> = {
  full: "",
  exists: "This email already has an alert: one per address.",
  rate: "That’s a lot of alerts from here in a short time. Try again tomorrow.",
  check: "Couldn’t check that you’re a person. If you use a content blocker, allow this site, then try again.",
  unavailable: "Couldn’t set the alert just now. Try again in a few minutes.",
  bad_email: "That doesn’t look like an email address.",
  unsupported: "Email alerts aren’t available here.",
  too_big: "This area is too big for an alert. Zoom in on the part you want, then try again.",
  bad: "Couldn’t set that alert. Try again.",
  offline: "Couldn’t reach the server. Check your connection and try again.",
};

/** The full line: said instead of the button when every slot here is taken. */
export const fullWords = (freesOn?: string) =>
  freesOn ? `All email alerts here are taken; one frees on ${dateWords(freesOn)}.` : "All email alerts here are taken for now.";

export interface AlertFormProps {
  service: string;
  region: string;
  channel: Channel;
  filters: ListingFilters;
  w: Phrases;
  /** the area to watch, asked when the form opens and when it is sent (the view may have moved) */
  area: () => { request: LookupRequest; whole: boolean } | null;
  /** for tests */
  load?: typeof alertRegions;
  send?: typeof createAlert;
  resend?: typeof resendLink;
  check?: () => HumanCheck;
}

/**
 * "Email me new homes here": under the homes once they show. Says what will be kept and for how long,
 * asks for an email, and sends a confirm link (listings alerts.py). Not shown where alerts aren't offered.
 */
export function AlertForm({ service, region, channel, filters, w, area, load, send = createAlert, resend = resendLink, check }: AlertFormProps) {
  const [slots, setSlots] = useState<RegionSlots | null | undefined>(undefined);
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [challenge, setChallenge] = useState(false);
  const [result, setResult] = useState<CreateResult | null>(null);
  const [resent, setResent] = useState(false);
  const [where, setWhere] = useState<{ request: LookupRequest; whole: boolean } | null>(null);
  const counted = useRef<string | null>(null);
  const human = useMemo(() => (check ? check() : new HumanCheck(TURNSTILE_SITE_KEY, undefined, "alerts")), [check]);
  const mount = useCallback((el: HTMLDivElement | null) => human.mount(el), [human]);
  useEffect(() => {
    human.onInteractive = setChallenge;
    return () => {
      human.onInteractive = null;
      human.mount(null);
    };
  }, [human]);

  useEffect(() => {
    let live = true;
    void slotsFor(service, load).then((all) => live && setSlots(all[region] ?? null));
    return () => {
      live = false;
    };
  }, [service, region, load]);

  const full = slots && !slots.available ? slots : result && !result.ok && result.why === "full" ? { available: false, freesOn: result.freesOn } : null;
  useEffect(() => {
    if (!slots) return;
    const kind = full ? "alert-full" : "alert-offered";
    if (counted.current === kind) return;
    counted.current = kind;
    track(kind, region);
  }, [slots, full, region]);

  if (!slots) return null;
  if (full) return <p className="hint alert-full">{fullWords(full.freesOn)}</p>;

  const money = (n: number) => `${w.currency}${Math.round(n).toLocaleString(w.locale)}`;
  const summary = searchSummary(channel, filters, money);

  const token = async (): Promise<string | null> => {
    try {
      return await human.token();
    } catch {
      return null;
    }
  };

  const submit = async () => {
    const now = area();
    setWhere(now);
    if (!now || busy) return;
    setBusy(true);
    setResult(null);
    const t = await token();
    if (!t) {
      setBusy(false);
      setResult({ ok: false, why: "check" });
      return;
    }
    const link = location.origin === "https://homearea.info" ? `${location.origin}${location.pathname}#${encodeSearch(useApp.getState().search, region)}` : undefined;
    const r = await send(service, { turnstileToken: t, email, request: now.request, ...(link ? { link } : {}) });
    setBusy(false);
    setResult(r);
    if (r.ok) track("alert-set", region);
  };

  const sendLink = async () => {
    setBusy(true);
    const t = await token();
    if (t) await resend(service, { turnstileToken: t, email });
    setBusy(false);
    setResent(!!t);
  };

  if (!open)
    return (
      <button
        className="btn wide alert-open"
        onClick={() => {
          setWhere(area());
          setOpen(true);
        }}
      >
        Email me new homes here
      </button>
    );

  if (result?.ok)
    return (
      <div className="alert-form" role="status">
        <p className="alert-done">Check your email to confirm. Nothing is sent until you do.</p>
        <p className="hint">The link in it works for 48 hours.</p>
      </div>
    );

  const ready = /\S+@\S+\.\S+/.test(email.trim()) && !!where && !busy;
  return (
    <form
      className="alert-form"
      onSubmit={(e) => {
        e.preventDefault();
        void submit();
      }}
    >
      <p className="alert-title">Email me new homes</p>
      <p>Once a day, only when there’s something new. For 30 days; one click in any email keeps it going.</p>
      <p className="alert-search">
        {summary}
        {where && !where.whole ? " · the part of this area on the map" : ""}
      </p>
      {!where && <p className="hint warn">This area is too big for an alert. Zoom in on the part you want.</p>}
      <label className="field">
        <span className="field-label">Your email</span>
        <input type="email" autoComplete="email" required value={email} maxLength={254} onChange={(e) => setEmail(e.target.value)} />
      </label>
      <div className="human-check" ref={mount} hidden={!challenge} />
      {result && !result.ok && (
        <div role="alert">
          <p className="hint warn">{FAILED[result.why]}</p>
          {result.why === "exists" &&
            (resent ? (
              <p className="hint">If that address has an alert, its link is on the way.</p>
            ) : (
              <button type="button" className="btn" disabled={busy} onClick={() => void sendLink()}>
                Email me its link
              </button>
            ))}
        </div>
      )}
      <button className="btn primary wide" type="submit" disabled={!ready}>
        {busy ? "Sending…" : "Send confirm link"}
      </button>
      <p className="hint">
        We keep your email and this search on our server only while the alert runs, then delete both. Postmark sends the emails. No account, no cookies.
      </p>
      <button type="button" className="link" onClick={() => setOpen(false)}>
        Not now
      </button>
    </form>
  );
}
