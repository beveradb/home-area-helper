import { HONOURS_HOLES, type Mode, type PortalId, portalLinks, type PropertyPrefs } from "@homearea/engine";
import { useMemo, useState } from "react";
import { MODE_COLOURS } from "../map/style";
import { useApp } from "../state/store";

const PORTAL_NAMES: Record<PortalId, string> = { zoopla: "Zoopla", rightmove: "Rightmove", onthemarket: "OnTheMarket" };

function km2(v: number, imperial: boolean): string {
  const x = imperial ? v / 2.58999 : v;
  return `${x.toFixed(x < 1 ? 2 : 1)} ${imperial ? "sq miles" : "km²"}`;
}

function numOrUndef(v: string): number | undefined {
  const n = Number(v);
  return v.trim() && Number.isFinite(n) && n > 0 ? n : undefined;
}

function PropertyForm({ prefs }: { prefs: PropertyPrefs }) {
  const setPrefs = useApp((s) => s.setPrefs);
  const rent = prefs.channel === "rent";
  return (
    <div className="prop-form">
      <div className="seg" role="radiogroup" aria-label="Rent or buy">
        {(["rent", "buy"] as const).map((c) => (
          <button key={c} role="radio" aria-checked={prefs.channel === c} className={prefs.channel === c ? "on" : ""} onClick={() => setPrefs({ channel: c })}>
            {c === "rent" ? "Rent" : "Buy"}
          </button>
        ))}
      </div>
      <label>
        Type
        <select value={prefs.propertyType} onChange={(e) => setPrefs({ propertyType: e.target.value as PropertyPrefs["propertyType"] })}>
          <option value="any">Any</option>
          <option value="houses">Houses</option>
          <option value="flats">Flats</option>
        </select>
      </label>
      <label>
        Beds
        <span className="pair">
          <input inputMode="numeric" placeholder="min" value={prefs.minBeds ?? ""} onChange={(e) => setPrefs({ minBeds: numOrUndef(e.target.value) })} aria-label="Minimum bedrooms" />
          <input inputMode="numeric" placeholder="max" value={prefs.maxBeds ?? ""} onChange={(e) => setPrefs({ maxBeds: numOrUndef(e.target.value) })} aria-label="Maximum bedrooms" />
        </span>
      </label>
      <label>
        {rent ? "£ per month" : "Price £"}
        <span className="pair">
          <input inputMode="numeric" placeholder="min" value={prefs.minPrice ?? ""} onChange={(e) => setPrefs({ minPrice: numOrUndef(e.target.value) })} aria-label="Minimum price" />
          <input inputMode="numeric" placeholder="max" value={prefs.maxPrice ?? ""} onChange={(e) => setPrefs({ maxPrice: numOrUndef(e.target.value) })} aria-label="Maximum price" />
        </span>
      </label>
      <label className="check">
        <input type="checkbox" checked={!!prefs.includeShared} onChange={(e) => setPrefs({ includeShared: e.target.checked })} />
        Include shared ownership{rent ? " and house shares" : ""}
      </label>
      <label className="check">
        <input type="checkbox" checked={!!prefs.includeRetirement} onChange={(e) => setPrefs({ includeRetirement: e.target.checked })} />
        Include retirement homes
      </label>
    </div>
  );
}

function PropertyLinks() {
  const result = useApp((s) => s.result);
  const prefs = useApp((s) => s.search.prefs);
  const manifest = useApp((s) => s.manifest);
  const imperial = manifest?.units === "imperial";
  const links = useMemo(() => (result ? portalLinks(result.result, prefs, manifest?.portals) : []), [result, prefs, manifest]);
  if (!links.length) return null;
  const parts = [...new Set(links.map((l) => l.part))];
  const total = links[0].parts;
  const renderPart = (p: number) => {
        const ls = links.filter((l) => l.part === p);
    return (
          <div key={p} className="link-part">
            {total > 1 && (
              <p className="part-label">
                Area {p} of {total}, {km2(ls[0].areaKm2, imperial)}
              </p>
            )}
            <div className="link-row">
              {ls.map((l) => (
                <a key={l.portal} className="portal" href={l.url} target="_blank" rel="noopener noreferrer">
                  {PORTAL_NAMES[l.portal]}
                </a>
              ))}
            </div>
          </div>
        );
  };
  return (
    <div className="links">
      {parts.slice(0, 3).map(renderPart)}
      {parts.length > 3 && (
        <details className="more-parts">
          <summary>Links for {parts.length - 3} smaller areas</summary>
          {parts.slice(3).map(renderPart)}
        </details>
      )}
      {total > parts.length && <p className="hint">The {total - parts.length} smallest areas have no links; widen your search to merge them.</p>}
      <p className="hint">
        Each link opens that site's map search with this area drawn in. Save the search there to get alerts for new listings.
      </p>
      {result!.result.coordinates.some((p) => p.length > 1) && links.some((l) => !HONOURS_HOLES[l.portal]) && (
        <p className="hint warn">
          Your area has neighbourhoods cut out of it. Zoopla and OnTheMarket leave them out; Rightmove can't, so its
          results may include them.
        </p>
      )}
    </div>
  );
}

function Legend() {
  const result = useApp((s) => s.result);
  const hidden = useApp((s) => s.hiddenLayers);
  const toggle = useApp((s) => s.toggleLayer);
  const manifest = useApp((s) => s.manifest);
  if (!result || !manifest) return null;
  const modes = [...new Set(result.targets.flatMap((t) => Object.keys(t.modes)))] as Mode[];
  const anyExcluded = !!result.excluded?.coordinates.length;
  const items: { id: string; label: string; swatch: string }[] = [
    { id: "result", label: "Your search area", swatch: "hatch" },
    ...modes.map((m) => ({ id: `mode-${m}`, label: `${manifest.modes[m].label} reach`, swatch: MODE_COLOURS[m] })),
    ...(result.extent ? [{ id: "extent", label: "Where you chose to look", swatch: "extent" }] : []),
    ...(anyExcluded
      ? [{ id: "excluded", label: result.targets.length ? "Within reach, but ruled out by your filters" : "Ruled out by your filters", swatch: "excluded" }]
      : []),
  ];
  return (
    <ul className="legend" aria-label="Map layers">
      {items.map((i) => (
        <li key={i.id}>
          <label>
            <input type="checkbox" checked={!hidden[i.id]} onChange={() => toggle(i.id)} />
            <span className={`sw sw-${i.swatch.startsWith("#") ? "line" : i.swatch}`} style={i.swatch.startsWith("#") ? { borderColor: i.swatch } : undefined} aria-hidden />
            {i.label}
          </label>
        </li>
      ))}
    </ul>
  );
}

export function Results() {
  const status = useApp((s) => s.status);
  const result = useApp((s) => s.result);
  const error = useApp((s) => s.error);
  const manifest = useApp((s) => s.manifest);
  const shareUrl = useApp((s) => s.shareUrl);
  const save = useApp((s) => s.save);
  const prefs = useApp((s) => s.search.prefs);
  const [copied, setCopied] = useState(false);
  const imperial = manifest?.units === "imperial";

  if (status === "error" && error)
    return (
      <div className="results" role="alert">
        <p className="error">{error}</p>
      </div>
    );
  if (!result) return null;
  const warnings = [...new Set([...result.targets.flatMap((t) => t.warnings), ...(result.warnings ?? [])])];

  return (
    <div className="results" aria-live="polite">
      <h2 className="results-title">
        {result.parts ? (
          <>
            {km2(result.areaKm2, imperial)}
            <span className="sub"> in {result.parts === 1 ? "one area" : `${result.parts} separate areas`}</span>
          </>
        ) : (
          "No matching area"
        )}
      </h2>
      {result.emptyBecause && <p className="error">{result.emptyBecause}</p>}
      {warnings.map((w) => (
        <p key={w} className="hint warn">
          {w}
        </p>
      ))}
      <Legend />
      {result.parts > 0 && (
        <>
          <h3 className="section-title">Search for homes in this area</h3>
          <PropertyForm prefs={prefs} />
          <PropertyLinks />
        </>
      )}
      <div className="actions">
        <button
          className="btn"
          onClick={async () => {
            await navigator.clipboard?.writeText(shareUrl());
            setCopied(true);
            setTimeout(() => setCopied(false), 2000);
          }}
        >
          {copied ? "Link copied" : "Copy link to this search"}
        </button>
        <button
          className="btn"
          onClick={() => {
            const area = useApp.getState().search.area;
            const name = prompt("Name this search", result.targets.map((t) => t.label).join(" + ") || area?.label || "My search");
            if (name !== null) save(name);
          }}
        >
          Save search
        </button>
      </div>
      <p className="hint subtle">
        Worked out in your browser in {(result.stats.ms / 1000).toFixed(1)} s.
      </p>
    </div>
  );
}
