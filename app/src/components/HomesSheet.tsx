import { areaLinks, HONOURS_HOLES, type PortalId, type PropertyPrefs } from "@homearea/engine";
import { useMemo } from "react";
import { useApp, useWords } from "../state/store";
import { areaSize, homesIn } from "../words";
import { Icon } from "./Icon";
import { Sheet } from "./Sheet";

const PORTAL_NAMES: Record<PortalId, string> = { zoopla: "Zoopla", rightmove: "Rightmove", onthemarket: "OnTheMarket" };

function numOrUndef(v: string): number | undefined {
  const n = Number(v);
  return v.trim() && Number.isFinite(n) && n > 0 ? n : undefined;
}

/**
 * What you're looking for. `channels` limits rent and buy to what a region's listings offer
 * (one channel: no question); `simple` leaves out what only the British portals understand.
 */
export function PropertyForm({ prefs, channels = ["rent", "buy"], simple = false }: { prefs: PropertyPrefs; channels?: readonly ("rent" | "buy")[]; simple?: boolean }) {
  const setPrefs = useApp((s) => s.setPrefs);
  const channel = channels.includes(prefs.channel) ? prefs.channel : channels[0];
  const rent = channel === "rent";
  const w = useWords();
  return (
    <div className="prop-form">
      {channels.length > 1 && (
        <fieldset className="level">
          <legend>Renting or buying?</legend>
          <div className="pills">
            {(["rent", "buy"] as const)
              .filter((c) => channels.includes(c))
              .map((c) => (
                <label key={c} className="pill">
                  <input type="radio" name="channel" checked={channel === c} onChange={() => setPrefs({ channel: c })} />
                  <span>{c === "rent" ? "Rent" : "Buy"}</span>
                </label>
              ))}
          </div>
        </fieldset>
      )}
      <div className="grid2">
        {!simple && (
          <label>
            Type
            <select value={prefs.propertyType} onChange={(e) => setPrefs({ propertyType: e.target.value as PropertyPrefs["propertyType"] })}>
              <option value="any">Any</option>
              <option value="houses">Houses</option>
              <option value="flats">{w.flats}</option>
            </select>
          </label>
        )}
        <label className={simple ? "span2" : undefined}>
          Bedrooms
          <span className="pair">
            <input inputMode="numeric" placeholder="min" value={prefs.minBeds ?? ""} onChange={(e) => setPrefs({ minBeds: numOrUndef(e.target.value) })} aria-label="Minimum bedrooms" name="minBeds" autoComplete="off" />
            <input inputMode="numeric" placeholder="max" value={prefs.maxBeds ?? ""} onChange={(e) => setPrefs({ maxBeds: numOrUndef(e.target.value) })} aria-label="Maximum bedrooms" name="maxBeds" autoComplete="off" />
          </span>
        </label>
        <label className="span2">
          {rent ? `Rent, ${w.currency} per month` : `Price, ${w.currency}`}
          <span className="pair">
            <input inputMode="numeric" placeholder="min" value={prefs.minPrice ?? ""} onChange={(e) => setPrefs({ minPrice: numOrUndef(e.target.value) })} aria-label="Minimum price" name="minPrice" autoComplete="off" />
            <input inputMode="numeric" placeholder="max" value={prefs.maxPrice ?? ""} onChange={(e) => setPrefs({ maxPrice: numOrUndef(e.target.value) })} aria-label="Maximum price" name="maxPrice" autoComplete="off" />
          </span>
        </label>
      </div>
      {!simple && (
        <div className="checks">
          <label className="check">
            <input type="checkbox" checked={!!prefs.includeShared} onChange={(e) => setPrefs({ includeShared: e.target.checked })} />
            Include shared ownership{rent ? " and house shares" : ""}
          </label>
          <label className="check">
            <input type="checkbox" checked={!!prefs.includeRetirement} onChange={(e) => setPrefs({ includeRetirement: e.target.checked })} />
            Include retirement homes
          </label>
        </div>
      )}
    </div>
  );
}

/** The property sites an area can be handed to, with its outline drawn in. */
export function PortalLinks({ index }: { index: number }) {
  const rings = useApp((s) => s.result?.result.coordinates[index]);
  const prefs = useApp((s) => s.search.prefs);
  // the manifest lists portal ids as plain strings; ids without a builder yield no link
  const portals = useApp((s) => s.manifest?.portals) as PortalId[] | undefined;
  const links = useMemo(() => (rings ? areaLinks(rings, prefs, portals) : []), [rings, prefs, portals]);
  const holes = (rings?.length ?? 0) > 1;
  const size = useApp((s) => s.result?.areas.find((a) => a.index === index)?.areaKm2);
  const imperial = useApp((s) => s.manifest?.units === "imperial");
  return (
    <>
      <h3>Search this area{size ? ` (${areaSize(size, imperial)})` : ""} on</h3>
      {links.length ? (
        <div className="portal-row">
          {links.map((l) => (
            <a key={l.portal} className="btn primary wide" href={l.url} target="_blank" rel="noopener noreferrer">
              {PORTAL_NAMES[l.portal]} <Icon name="out" size={18} />
            </a>
          ))}
        </div>
      ) : (
        <p className="hint warn">This area’s outline is too intricate to send to a property site. Loosen the search a little to smooth it.</p>
      )}
      <p className="hint">Each opens that site’s map search with this area drawn in. Save the search there to get alerts for new listings.</p>
      {holes && links.some((l) => !HONOURS_HOLES[l.portal]) && (
        <p className="hint warn">This area has patches cut out of it. Zoopla and OnTheMarket leave them out; Rightmove can’t, so its results may include them.</p>
      )}
    </>
  );
}

/** Homes in one area: what you're looking for (asked once, remembered), then the portal links. */
export function HomesSheet({ index, onClose }: { index: number; onClose(): void }) {
  const name = useApp((s) => s.areaNames[index]) ?? "this area";
  const prefs = useApp((s) => s.search.prefs);
  return (
    <Sheet title={homesIn(name)} onClose={onClose}>
      <PropertyForm prefs={prefs} />
      <PortalLinks index={index} />
    </Sheet>
  );
}
