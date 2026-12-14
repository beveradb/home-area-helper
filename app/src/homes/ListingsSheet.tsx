import type { RegionManifest } from "@homearea/engine";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { HomesFallback } from "../components/HomesFallback";
import { PortalLinks } from "../components/HomesSheet";
import { Icon } from "../components/Icon";
import { Sheet } from "../components/Sheet";
import { LISTINGS_URL, TURNSTILE_SITE_KEY } from "../config";
import { useMapInstance } from "../map/instance";
import { isPending, useApp, useWords } from "../state/store";
import { homesIn, type Phrases } from "../words";
import { ListingsClient, safeUrl } from "./client";
import { HomesController, type HomesState } from "./controller";
import { FilterChips, FilterNotes, FilterPanel } from "./FilterPanel";
import { activeCount, effective, sourceFor, withLegacy } from "./filters";
import { baitText, detailsOf, factsOf, homeName, priceText, saysText, sortHomes, viewLabel } from "./format";
import { bboxOf, fitsInOneRequest, zoomByFor } from "./geometry";
import { HomePins } from "./pins";
import { HomesStatus, statusWords } from "./Status";
import { HumanCheck } from "./turnstile";
import type { Listing, ListingFilters } from "./types";
import { track } from "../analytics";
import { AlertForm } from "../alerts/AlertForm";

/** Rows of the list shown at first, and added by each "Show more". */
const LIST_STEP = 20;

/**
 * One listings service per address, kept for the life of the page: its session outlasts the
 * sheet, so the human check is passed once, not once per area.
 */
interface Service {
  client: ListingsClient;
  check: HumanCheck;
  onChecking: ((on: boolean) => void) | null;
}
const services = new Map<string, Service>();
/**
 * Someone has pressed "Show homes" since the page loaded, and has not pressed "Hide homes"
 * since. While it holds, homes load for each area opened without asking again (the sheet says
 * so). Never stored: each visit starts private.
 */
let asked = false;

function serviceFor(url: string): Service {
  let s = services.get(url);
  if (!s) {
    const check = new HumanCheck(TURNSTILE_SITE_KEY);
    const made: Service = {
      check,
      onChecking: null,
      client: new ListingsClient({
        url,
        humanCheck: async () => {
          made.onChecking?.(true);
          try {
            return await check.token();
          } finally {
            made.onChecking?.(false);
          }
        },
      }),
    };
    services.set(url, (s = made));
  }
  return s;
}

/** For tests: forget that homes were asked for, and every session. */
export function resetHomes(): void {
  asked = false;
  services.clear();
}

const PHONE = "(max-width: 899px)";
function usePhone(): boolean {
  const [phone, setPhone] = useState(() => typeof matchMedia === "function" && matchMedia(PHONE).matches);
  useEffect(() => {
    if (typeof matchMedia !== "function") return;
    const m = matchMedia(PHONE);
    const on = () => setPhone(m.matches);
    m.addEventListener("change", on);
    return () => m.removeEventListener("change", on);
  }, []);
  return phone;
}

const reduced = (): boolean => typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;

const IDLE: HomesState = { status: { kind: "idle" }, homes: [], inView: [], truncated: false, incomplete: false, attribution: null };

function Photo({ home }: { home: Listing }) {
  const [failed, setFailed] = useState(false);
  const src = safeUrl(home.photo);
  if (!src || failed) return null;
  // straight from the source's own image host, which is told nothing about where it is shown
  return <img className="home-photo" src={src} alt={home.address ? `Photo of ${home.address}` : ""} width={120} height={90} loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={() => setFailed(true)} />;
}

/** One home: whatever the listing gave, and the one way on to it. */
export function HomeCard({ home, w, spot, onClose, onStep }: { home: Listing; w: Phrases; spot: { i: number; of: number } | null; onClose(): void; onStep(by: number): void }) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => ref.current?.focus({ preventScroll: true }), [home.id]);
  const price = priceText(home, w);
  const facts = factsOf(home, w);
  const details = detailsOf(home, w);
  const says = saysText(home);
  const bait = baitText(home);
  return (
    <section className="home-card" ref={ref} tabIndex={-1} aria-label={homeName(home, w)}>
      <div className="home-top">
        <Photo key={home.id} home={home} />
        <div className="home-facts">
          <h3>{price ?? home.address ?? "Home"}</h3>
          {facts.length > 0 && <p className="facts">{facts.join(" · ")}</p>}
          {price && home.address && <p>{home.address}</p>}
          {details.length > 0 && <p>{details.join(" · ")}</p>}
          {says.length > 0 && <p>{says.join(" · ")}</p>}
        </div>
      </div>
      {bait && <p className="hint warn">{bait}</p>}
      {spot && (
        <div className="home-spot">
          <button className="icon-btn" onClick={() => onStep(-1)} aria-label="Previous home here">
            <Icon name="back" />
          </button>
          <span>
            Home {spot.i + 1} of {spot.of} at this spot
          </span>
          <button className="icon-btn" onClick={() => onStep(1)} aria-label="Next home here">
            <Icon name="next" />
          </button>
        </div>
      )}
      <div className="home-actions">
        <button className="btn" onClick={onClose}>
          All homes
        </button>
        <a className="btn primary" href={safeUrl(home.url) ?? undefined} target="_blank" rel="noopener noreferrer" onClick={() => track("listing", useApp.getState().regionId)}>
          {viewLabel(home)} <Icon name="out" size={18} />
        </a>
      </div>
    </section>
  );
}

export function HomeList({ homes, w, onHot }: { homes: Listing[]; w: Phrases; onHot(id: string | null): void }) {
  const [shown, setShown] = useState(LIST_STEP);
  const sorted = useMemo(() => sortHomes(homes), [homes]);
  if (!sorted.length) return null;
  return (
    <div className="home-list-wrap">
      <ul className="home-list" aria-label="Homes in view, cheapest first">
        {sorted.slice(0, shown).map((h) => {
          const price = priceText(h, w);
          const facts = factsOf(h, w);
          return (
            <li key={h.id}>
              <a href={safeUrl(h.url) ?? undefined} target="_blank" rel="noopener noreferrer" onClick={() => track("listing", useApp.getState().regionId)} onMouseEnter={() => onHot(h.id)} onMouseLeave={() => onHot(null)} onFocus={() => onHot(h.id)} onBlur={() => onHot(null)}>
                <span>
                  <b>{price ?? h.address ?? "Home"}</b>
                  <small>{[h.tags?.includes("bait") ? "Possible bait" : null, ...facts, price ? h.address : null].filter(Boolean).join(" · ")}</small>
                </span>
                <Icon name="out" size={18} />
              </a>
            </li>
          );
        })}
      </ul>
      {sorted.length > shown && (
        <button className="btn" onClick={() => setShown(shown + LIST_STEP)}>
          Show {Math.min(LIST_STEP, sorted.length - shown)} more
        </button>
      )}
    </div>
  );
}

/**
 * Homes in one area, on the map. Nothing is asked of any server until "Show homes" is pressed;
 * closing the sheet, by its close icon or by "Hide homes", takes the pins away and stops every
 * request. "Hide homes" also withdraws the go-ahead, so the next area asks before it loads.
 */
export default function ListingsSheet({ index, manifest, onClose }: { index: number; manifest: RegionManifest; onClose(): void }) {
  const rings = useApp((s) => s.result?.result.coordinates[index]);
  const centre = useApp((s) => s.result?.areas.find((a) => a.index === index)?.centre);
  const stale = useApp((s) => isPending(s) || s.status === "running");
  const name = useApp((s) => s.areaNames[index]) ?? "this area";
  const prefs = useApp((s) => s.search.prefs);
  const view = useApp((s) => s.viewBBox);
  const w = useWords();
  const map = useMapInstance();
  const phone = usePhone();
  const listings = manifest.listings!;
  const channel = listings.channels.includes(prefs.channel) ? prefs.channel : listings.channels[0];
  const hasPortals = (manifest.portals?.length ?? 0) > 0;
  const service = useMemo(() => serviceFor(LISTINGS_URL ?? listings.url), [listings.url]);

  const [started, setStarted] = useState(asked);
  const [state, setState] = useState<HomesState>(IDLE);
  const [checking, setChecking] = useState(false);
  const [challenge, setChallenge] = useState(false);
  const [picked, setPicked] = useState<{ ids: string[]; i: number } | null>(null);
  const [panel, setPanel] = useState<"filters" | "list" | null>(null);
  const [hot, setHot] = useState<string | null>(null);
  const pins = useRef<HomePins | null>(null);

  const ctl = useMemo(
    () => new HomesController({ lookup: (req, o) => service.client.lookup(req, o), region: manifest.id, regionBBox: manifest.bbox, emit: setState }),
    [service, manifest.id, manifest.bbox],
  );
  useEffect(() => () => ctl.stop(), [ctl]);

  // the human check draws in this sheet, and tells it when it needs the person
  const mountCheck = useCallback((el: HTMLDivElement | null) => service.check.mount(el), [service]);
  useEffect(() => {
    service.onChecking = setChecking;
    service.check.onInteractive = setChallenge;
    return () => {
      service.onChecking = null;
      service.check.onInteractive = null;
    };
  }, [service]);

  // a changed search has a different answer: these homes belong to the old one
  useEffect(() => {
    if (!rings || stale) onClose();
  }, [rings, stale, onClose]);

  // the area the homes are for is the selected one, brought into view
  useEffect(() => {
    const st = useApp.getState();
    if (st.selectedArea?.index !== index) st.selectArea(index, "list");
    setPicked(null);
  }, [index]);

  const source = sourceFor(manifest);
  const moreKey = JSON.stringify(effective(withLegacy(prefs, source), source, channel));
  const filters = useMemo<ListingFilters>(
    () => ({ minPrice: prefs.minPrice, maxPrice: prefs.maxPrice, minBeds: prefs.minBeds, maxBeds: prefs.maxBeds, more: JSON.parse(moreKey) }),
    [prefs.minPrice, prefs.maxPrice, prefs.minBeds, prefs.maxBeds, moreKey],
  );
  useEffect(() => {
    if (rings) ctl.setArea(rings);
  }, [ctl, rings]);
  useEffect(() => ctl.setQuery(channel, filters), [ctl, channel, filters]);
  useEffect(() => {
    if (view) ctl.setView(view, map?.getZoom());
  }, [ctl, view, map]);
  useEffect(() => {
    if (started) ctl.start();
  }, [ctl, started]);

  // nothing is asked while the map is still being moved; coming back online asks again
  useEffect(() => {
    if (!map) return;
    const moving = () => ctl.moving();
    const online = () => ctl.retry();
    map.on("movestart", moving);
    window.addEventListener("online", online);
    return () => {
      map.off("movestart", moving);
      window.removeEventListener("online", online);
    };
  }, [map, ctl]);

  // pins
  useEffect(() => {
    if (!map) return;
    const p = new HomePins(map, { words: w, onPick: (ids) => setPicked({ ids, i: 0 }) });
    pins.current = p;
    return () => {
      p.destroy();
      pins.current = null;
    };
  }, [map, w]);
  const home = picked ? state.homes.find((h) => h.id === picked.ids[picked.i]) : undefined;
  useEffect(() => {
    pins.current?.set(state.homes, home?.id ?? null, hot);
  }, [state.homes, home, hot, map, w]);
  useEffect(() => {
    pins.current?.setCredit(state.homes.length ? state.attribution : null);
  }, [state.homes.length, state.attribution, map, w]);
  useEffect(() => {
    if (picked && !home) setPicked(null); // its home went with a new answer
  }, [picked, home]);

  const show = () => {
    asked = true;
    setStarted(true);
  };
  const closeCard = () => {
    const id = home?.id;
    setPicked(null);
    if (id) requestAnimationFrame(() => pins.current?.focus(id));
  };

  const hideHomes = () => {
    asked = false;
    onClose();
  };

  const { status } = state;
  const n = state.inView.length;
  const zoomIn = () => {
    if (!map || !rings) return;
    const box = bboxOf(rings[0]);
    const duration = reduced() ? 0 : 500;
    if (fitsInOneRequest(box)) {
      map.fitBounds([[box[0], box[1]], [box[2], box[3]]], { padding: phone ? 28 : 60, maxZoom: 15, duration });
      return;
    }
    const b = map.getBounds();
    const now: [number, number, number, number] = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()];
    // the middle of what is showing of the area; if none is, the area's own middle
    const seen = centre && centre[0] > now[0] && centre[0] < now[2] && centre[1] > now[1] && centre[1] < now[3];
    const to = status.kind === "zoom" && !seen ? status.centre : (centre ?? [(box[0] + box[2]) / 2, (box[1] + box[3]) / 2]);
    map.easeTo({ center: to, zoom: map.getZoom() + zoomByFor(now), duration });
  };
  const fitsArea = !!rings && fitsInOneRequest(bboxOf(rings[0]));
  const zoomLabel = status.kind === "away" ? "Go to this area" : fitsArea ? "Zoom to this area" : "Zoom in";

  // what to say, and the one thing to do about it
  const filtered = activeCount(withLegacy(prefs, source), source, channel) > 0 || !!filters.more?.types;
  const words = statusWords(state, { checking, challenge, channel, channels: listings.channels, hasPortals, filtered });
  const { title, busy } = words;
  const credit = state.homes.length > 0 ? state.attribution?.text : null;

  const mapWrap = typeof document === "undefined" ? null : document.querySelector(".map-wrap");
  const onMap =
    started && mapWrap
      ? createPortal(
          busy && !checking ? (
            <p className="map-status" aria-hidden>
              {n > 0 ? "Finding more homes…" : "Finding homes…"}
            </p>
          ) : status.kind === "zoom" || status.kind === "away" ? (
            <div className="map-prompt">
              <span>{title}</span>
              <button className="btn primary" onClick={zoomIn}>
                {zoomLabel}
              </button>
            </div>
          ) : null,
          mapWrap,
        )
      : null;

  const form = <FilterPanel prefs={prefs} channels={listings.channels} source={source} />;
  // what Show homes will send, said before it is pressed
  const privacy = (
    <p className="hint">
      Showing homes sends this area’s outline and the choices above to homearea.info’s own server, which fetches listings from property sites after a quick
      check by Cloudflare that you’re a person. Photos load from those sites. Nothing else about your search is sent, there are no accounts and no cookies.
    </p>
  );
  // the choices made before Show homes, beyond rent or buy: the folded "Filters" opens itself when any is set
  const setBefore =
    activeCount(withLegacy(prefs, source), source, channel) +
    (prefs.minBeds != null || prefs.maxBeds != null ? 1 : 0) +
    (prefs.minPrice != null || prefs.maxPrice != null ? 1 : 0) +
    (filters.more?.types ? 1 : 0);
  const notes = started && <FilterNotes prefs={prefs} source={source} channel={channel} without={state.without} unchecked={state.unchecked} lookupsLeft={state.lookupsLeft} count={n} ready={status.kind === "ready"} />;
  const hide = (
    <button className="btn" onClick={hideHomes}>
      Hide homes
    </button>
  );
  // the go-ahead outlasts this sheet, so the sheet keeps saying so, next to the way to take it back
  const reminder = <p className="hint homes-reminder">{w.homesReminder}</p>;
  const statusBlock = <HomesStatus words={words} credit={credit} onRetry={() => ctl.retry()} />;
  // "Email me new homes here": once homes show, where the region offers alerts (alerts/AlertForm.tsx)
  const alertForm = <AlertForm service={LISTINGS_URL ?? listings.url} region={manifest.id} channel={channel} filters={filters} w={w} area={() => ctl.alertArea()} />;
  const card = home && (
    <HomeCard
      home={home}
      w={w}
      spot={picked && picked.ids.length > 1 ? { i: picked.i, of: picked.ids.length } : null}
      onClose={closeCard}
      onStep={(by) => picked && setPicked({ ids: picked.ids, i: (picked.i + by + picked.ids.length) % picked.ids.length })}
    />
  );
  const portals = hasPortals && (status.kind === "unavailable" || !started || !phone) ? <PortalLinks index={index} /> : null;
  // the service or its sources failing: said plainly, with where to send a source and the region's rough links
  const fallback = status.kind === "unavailable" ? <HomesFallback reason="failed" index={index} /> : null;

  return (
    <Sheet
      title={homesIn(name)}
      onClose={onClose}
      variant="edit"
      className={`homes${started ? " on" : ""}`}
      foot={null}
      onEscape={() => {
        if (!home) return false;
        closeCard();
        return true;
      }}
    >
      {onMap}
      <div className="human-check" ref={mountCheck} hidden={!challenge} />
      {!started && phone ? (
        // on a phone the one thing to press comes first: rent or buy, then Show homes, with the
        // rest of the choices folded under it (Andrew, 2026-12-13: it was below the fold)
        <>
          <FilterPanel prefs={prefs} channels={listings.channels} source={source} part="channel" />
          <button className="btn primary wide" onClick={show}>
            Show homes
          </button>
          <details className="more homes-filters" open={setBefore > 0 || undefined}>
            <summary>
              <span>Filters{setBefore > 0 ? ` · ${setBefore} on` : ""}</span>
              <span className="hint">Bedrooms, price, type and more</span>
            </summary>
            <FilterPanel prefs={prefs} channels={listings.channels} source={source} part="rest" />
          </details>
          {privacy}
          {portals}
        </>
      ) : !started ? (
        <>
          {form}
          {privacy}
          <button className="btn primary wide" onClick={show}>
            Show homes
          </button>
          {portals}
        </>
      ) : phone ? (
        <>
          {card}
          {!card && statusBlock}
          {!card && fallback}
          {!card && <FilterChips prefs={prefs} source={source} channel={channel} />}
          {!card && notes}
          {!card && reminder}
          {!card && !panel && alertForm}
          {!card && (
            <div className="homes-bar">
              <button className="btn" aria-expanded={panel === "filters"} aria-controls="homes-panel" onClick={() => setPanel(panel === "filters" ? null : "filters")}>
                <Icon name="sliders" size={18} /> Filters
              </button>
              <button className="btn" aria-expanded={panel === "list"} aria-controls="homes-panel" disabled={n === 0} onClick={() => setPanel(panel === "list" ? null : "list")}>
                <Icon name="list" size={18} /> List
              </button>
              {hide}
            </div>
          )}
          {!card && panel && (
            <div id="homes-panel" className="homes-panel">
              {panel === "filters" ? (
                <>
                  {form}
                  {/* the answer stays in sight while filtering: the count, live, and the way back to the map */}
                  <div className="panel-foot">
                    <p aria-hidden>{title}</p>
                    <button className="btn" onClick={() => setPanel(null)}>
                      Done
                    </button>
                  </div>
                </>
              ) : (
                <HomeList homes={state.inView} w={w} onHot={setHot} />
              )}
            </div>
          )}
          {portals}
        </>
      ) : (
        <>
          {statusBlock}
          {fallback}
          {notes}
          {card}
          {form}
          <HomeList homes={state.inView} w={w} onHot={setHot} />
          {alertForm}
          {portals}
          {reminder}
          {hide}
        </>
      )}
    </Sheet>
  );
}
