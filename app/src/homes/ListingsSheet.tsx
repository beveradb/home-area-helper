import type { RegionManifest } from "@homearea/engine";
import { type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { PortalLinks, PropertyForm } from "../components/HomesSheet";
import { Icon } from "../components/Icon";
import { Sheet } from "../components/Sheet";
import { LISTINGS_URL, TURNSTILE_SITE_KEY } from "../config";
import { useMapInstance } from "../map/instance";
import { isPending, useApp, useWords } from "../state/store";
import { homesIn, type Phrases } from "../words";
import { ListingsClient } from "./client";
import { HomesController, type HomesState } from "./controller";
import { detailsOf, factsOf, homeName, homesCount, priceText, sortHomes, viewLabel, waitText } from "./format";
import { bboxOf, fitsInOneRequest, zoomByFor } from "./geometry";
import { HomePins } from "./pins";
import { HumanCheck } from "./turnstile";
import type { Listing, ListingFilters } from "./types";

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
/** Someone has pressed "Show homes" since the page loaded. Never stored: each visit starts private. */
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
        humanCheck: async (signal) => {
          made.onChecking?.(true);
          try {
            return await check.token(signal);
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
  if (!home.photo || failed || !/^https:\/\//.test(home.photo)) return null;
  // straight from the source's own image host, which is told nothing about where it is shown
  return <img className="home-photo" src={home.photo} alt={home.address ? `Photo of ${home.address}` : ""} width={120} height={90} loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={() => setFailed(true)} />;
}

/** One home: whatever the listing gave, and the one way on to it. */
function HomeCard({ home, w, spot, onClose, onStep }: { home: Listing; w: Phrases; spot: { i: number; of: number } | null; onClose(): void; onStep(by: number): void }) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => ref.current?.focus({ preventScroll: true }), [home.id]);
  const price = priceText(home, w);
  const facts = factsOf(home, w);
  const details = detailsOf(home, w);
  return (
    <section className="home-card" ref={ref} tabIndex={-1} aria-label={homeName(home, w)}>
      <div className="home-top">
        <Photo key={home.id} home={home} />
        <div className="home-facts">
          <h3>{price ?? home.address ?? "Home"}</h3>
          {facts.length > 0 && <p className="facts">{facts.join(" · ")}</p>}
          {price && home.address && <p>{home.address}</p>}
          {details.length > 0 && <p>{details.join(" · ")}</p>}
        </div>
      </div>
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
        <a className="btn primary" href={home.url} target="_blank" rel="noopener noreferrer">
          {viewLabel(home)} <Icon name="out" size={18} />
        </a>
      </div>
    </section>
  );
}

function HomeList({ homes, w, onHot }: { homes: Listing[]; w: Phrases; onHot(id: string | null): void }) {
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
              <a href={h.url} target="_blank" rel="noopener noreferrer" onMouseEnter={() => onHot(h.id)} onMouseLeave={() => onHot(null)} onFocus={() => onHot(h.id)} onBlur={() => onHot(null)}>
                <span>
                  <b>{price ?? h.address ?? "Home"}</b>
                  <small>{[...facts, price ? h.address : null].filter(Boolean).join(" · ")}</small>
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
 * closing the sheet takes the pins away and stops every request.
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

  const filters = useMemo<ListingFilters>(() => ({ minPrice: prefs.minPrice, maxPrice: prefs.maxPrice, minBeds: prefs.minBeds, maxBeds: prefs.maxBeds }), [prefs.minPrice, prefs.maxPrice, prefs.minBeds, prefs.maxBeds]);
  useEffect(() => {
    if (rings) ctl.setArea(rings);
  }, [ctl, rings]);
  useEffect(() => ctl.setQuery(channel, filters), [ctl, channel, filters]);
  useEffect(() => {
    if (view) ctl.setView(view);
  }, [ctl, view]);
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
  let title: string;
  let detail: string | null = null;
  let action: ReactNode = null;
  const again = (
    <button className="btn" onClick={() => ctl.retry()}>
      Try again
    </button>
  );
  if (checking) {
    title = "Checking you’re a person…";
    if (challenge) detail = "Please answer the check below.";
  } else if (status.kind === "loading" || status.kind === "idle") {
    title = status.kind === "loading" && status.more && n > 0 ? `${homesCount(n)} so far…` : "Finding homes…";
  } else if (status.kind === "zoom") {
    title = "Zoom in to see homes";
    detail = "Homes load for the part of this area that’s on the map.";
    action = (
      <button className="btn" onClick={zoomIn}>
        {zoomLabel}
      </button>
    );
  } else if (status.kind === "away") {
    title = "This area isn’t on the map";
    detail = "Homes load for the part of this area that’s on the map.";
    action = (
      <button className="btn" onClick={zoomIn}>
        {zoomLabel}
      </button>
    );
  } else if (status.kind === "limit") {
    title = "You’ve looked up a lot of homes";
    const left = status.until === null ? null : Math.max(0, (status.until - Date.now()) / 1000);
    detail = left === null ? "Try again later." : `Try again in ${waitText(left)}.`;
    if (left === null) action = again;
  } else if (status.kind === "unavailable") {
    title = "Homes aren’t available right now";
    detail = hasPortals ? "You can still search this area on a property site." : "Everything else still works. Try again in a little while.";
    action = again;
  } else if (status.kind === "offline") {
    title = "You’re offline";
    detail = "Homes will show when you’re back online.";
  } else if (status.kind === "check") {
    title = "We couldn’t check that you’re a person";
    detail = "If you use a content blocker, allow this site, then try again.";
    action = again;
  } else if (n === 0) {
    title = "No homes listed here right now";
    detail = `Try a wider price range, ${channel === "rent" ? "homes to buy" : "homes to rent"}, or move the map.`;
    if (!listings.channels.includes(channel === "rent" ? "buy" : "rent")) detail = "Try a wider price range, or move the map.";
  } else {
    title = `${homesCount(n)} in view`;
    if (state.truncated) detail = "Showing some of the homes here. Zoom in to see them all.";
    else if (state.incomplete) detail = "Some homes couldn’t be loaded.";
  }
  const busy = checking || status.kind === "loading" || status.kind === "idle";
  const credit = state.homes.length > 0 ? state.attribution?.text : null;

  const mapWrap = typeof document === "undefined" ? null : document.querySelector(".map-wrap");
  const onMap =
    started && mapWrap
      ? createPortal(
          busy ? (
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

  const form = <PropertyForm prefs={prefs} channels={listings.channels} simple />;
  const hide = (
    <button className="btn" onClick={onClose}>
      Hide homes
    </button>
  );
  const statusBlock = (
    <div className="homes-status">
      <div role="status" aria-live="polite">
        <p className="homes-title">{title}</p>
        {detail && <p className="hint">{detail}</p>}
      </div>
      {credit && <p className="hint">{credit}</p>}
      {action}
    </div>
  );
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
      {!started ? (
        <>
          {form}
          <p className="hint">
            Showing homes sends this area’s outline and the choices above to homearea.info’s own server, which fetches listings from property sites after a quick
            check by Cloudflare that you’re a person. Photos load from those sites. Nothing else about your search is sent, and there are no accounts.
          </p>
          <button className="btn primary wide" onClick={show}>
            Show homes
          </button>
          {portals}
        </>
      ) : phone ? (
        <>
          {card}
          {!card && statusBlock}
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
              {panel === "filters" ? form : <HomeList homes={state.inView} w={w} onHot={setHot} />}
            </div>
          )}
          {portals}
        </>
      ) : (
        <>
          {form}
          {statusBlock}
          {card}
          <HomeList homes={state.inView} w={w} onHot={setHot} />
          {portals}
          {hide}
        </>
      )}
    </Sheet>
  );
}
