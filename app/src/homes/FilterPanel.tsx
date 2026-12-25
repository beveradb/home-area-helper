import type { PropertyPrefs } from "@homearea/engine";
import { type JSX, useId, useState } from "react";
import { Icon } from "../components/Icon";
import { useApp, useWords } from "../state/store";
import { activeCount, choicesFor, effective, entriesFor, entry, type Entry, type FilterValue, type More, SECTIONS, withLegacy } from "./filters";
import { priceLabel } from "./format";
import type { Channel } from "./types";

const numOrUndef = (v: string): number | undefined => {
  const n = Number(v.replace(/[^\d.]/g, ""));
  return v.trim() && Number.isFinite(n) ? Math.round(n) : undefined;
};

/** The filter set after one change, with the old preferences the portal links still read kept in step. */
export function changed(prefs: PropertyPrefs, source: string | null, id: string, value: FilterValue | undefined): Partial<PropertyPrefs> {
  const more: More = withLegacy(prefs, source);
  const e = entry(id);
  const isDefault = !!(source && e?.default?.[source]);
  if (value === undefined || (value === "either" && !isDefault)) delete more[id];
  else more[id] = value;
  const patch: Partial<PropertyPrefs> = { more, propertyType: "any" };
  if (source === "rightmove") {
    const eff = effective(more, source, prefs.channel);
    const types = String(eff.propertyTypes ?? "").split(",").filter(Boolean);
    const houses = ["detached", "semi-detached", "terraced", "bungalow"];
    patch.propertyType = types.length && types.every((t) => t === "flat") ? "flats" : types.length && types.every((t) => houses.includes(t)) ? "houses" : "any";
    // the one shared kind each channel has: house shares to rent, shared ownership to buy
    patch.includeShared = (prefs.channel === "rent" ? eff.houseShare : eff.sharedOwnership) !== "hide";
    patch.includeRetirement = eff.retirement !== "hide";
  }
  return patch;
}

/**
 * Every filter back to the region's defaults, rent or buy kept: bedrooms, price, kind of home and the
 * rest. The defaults (students hidden, for one) come back with them.
 */
export function cleared(): Partial<PropertyPrefs> {
  return { minBeds: undefined, maxBeds: undefined, minPrice: undefined, maxPrice: undefined, keywords: undefined, ...clearedMore() };
}

/** Only the filters beyond bedrooms and price (the phone's chips) back to the defaults. */
export function clearedMore(): Partial<PropertyPrefs> {
  return { more: {}, propertyType: "any", includeShared: undefined, includeRetirement: undefined };
}

/** Clear, with a way back: every loss can be undone (Andrew, 2026-12-09). */
function clearWithUndo(patch: Partial<PropertyPrefs>) {
  const { search, setPrefs } = useApp.getState();
  const before = search.prefs;
  setPrefs(patch);
  const undo = () => {
    useApp.getState().setPrefs({ ...cleared(), ...before });
    useApp.setState({ notice: null });
  };
  useApp.setState({ notice: { text: "Filters cleared.", undo } });
}

/** Anything chosen beyond rent or buy and the defaults. */
export function anyFilterSet(prefs: PropertyPrefs, source: string | null, channel: Channel): boolean {
  const more = withLegacy(prefs, source);
  return prefs.minBeds != null || prefs.maxBeds != null || prefs.minPrice != null || prefs.maxPrice != null || !!more.types || activeCount(more, source, channel) > 0;
}

/** "Hiding student housing, possible bait homes", but "Hiding house shares, retirement homes". */
export function hidingLine(labels: string[]): string {
  const words = labels.map((l) => l.toLowerCase()).join(", ");
  return words ? `Hiding ${words}${/\bhomes$/.test(words) ? "" : " homes"}` : "";
}

/** Words for what a section has set: "Hiding students, income-restricted, 55+", "Dogs allowed, Pool". */
export function sectionSummary(entries: Entry[], eff: More, channel: Channel): string {
  const parts: string[] = [];
  const hidden: string[] = [];
  const only: string[] = [];
  for (const e of entries) {
    const v = eff[e.id];
    if (v === undefined) continue;
    if (e.kind === "category") (v === "hide" ? hidden : only).push(e.label.toLowerCase());
    else if (e.kind === "flag") parts.push(e.label);
    else if (e.kind === "types") parts.push(choicesFor(e, channel).filter(([c]) => String(v).split(",").includes(String(c))).map(([, l]) => l).join(", "));
    else if (e.kind === "min" || e.kind === "max") parts.push(`${e.label.replace(/, (at least|at most)$/, "")} ${e.kind === "min" ? "≥" : "≤"} ${choicesFor(e, channel).find(([c]) => c === v)?.[1] ?? v}`);
    else parts.push(`${e.label}: ${v}`);
  }
  if (only.length) parts.unshift(`Only ${only.join(", ")}`);
  if (hidden.length) parts.unshift(`Hiding ${hidden.join(", ")}`);
  return parts.join(" · ");
}

function Row({ e, value, channel, set }: { e: Entry; value: FilterValue | undefined; channel: Channel; set(v: FilterValue | undefined): void }) {
  const id = useId();
  const hint = e.hint && <span className="hint">{e.hint}</span>;
  switch (e.kind) {
    case "flag":
      return (
        <div className="filter-row">
          <label className="check">
            <input type="checkbox" checked={value === true} onChange={(ev) => set(ev.target.checked ? true : undefined)} />
            {e.label}
          </label>
          {hint}
        </div>
      );
    case "category": {
      const v = (value as string | undefined) ?? "either";
      return (
        <fieldset className="filter-row category">
          <legend>{e.label}</legend>
          <div className="seg">
            {(["only", "either", "hide"] as const).map((o) => (
              <label key={o} className="pill">
                <input type="radio" name={id} checked={v === o} onChange={() => set(o)} />
                <span>{{ only: "Only", either: "Either", hide: "Hide" }[o]}</span>
              </label>
            ))}
          </div>
          {hint}
        </fieldset>
      );
    }
    case "types": {
      const on = new Set(String(value ?? "").split(",").filter(Boolean));
      const toggle = (c: string) => {
        const next = new Set(on);
        if (next.has(c)) next.delete(c);
        else next.add(c);
        set(next.size ? [...next].join(",") : undefined);
      };
      return (
        <fieldset className="filter-row">
          <legend>{e.label}</legend>
          <div className="pills">
            {choicesFor(e, channel).map(([c, label]) => (
              <label key={String(c)} className="pill">
                <input type="checkbox" checked={on.has(String(c))} onChange={() => toggle(String(c))} />
                <span>{label}</span>
              </label>
            ))}
          </div>
          {hint}
        </fieldset>
      );
    }
    case "min":
    case "max":
      return (
        <label className="filter-row inline-field">
          {e.label}
          <select name={e.id} value={value === undefined ? "" : String(value)} onChange={(ev) => set(ev.target.value === "" ? undefined : Number(ev.target.value))}>
            <option value="">Any</option>
            {choicesFor(e, channel).map(([c, label]) => (
              <option key={String(c)} value={String(c)}>
                {label}
              </option>
            ))}
          </select>
          {hint}
        </label>
      );
    case "date":
      return (
        <label className="filter-row inline-field">
          {e.label}
          <input type="date" name={e.id} value={(value as string | undefined) ?? ""} onChange={(ev) => set(ev.target.value || undefined)} />
          {hint}
        </label>
      );
    case "text":
      return (
        <label className="filter-row inline-field">
          {e.label}
          <input type="text" name={e.id} maxLength={100} value={(value as string | undefined) ?? ""} onChange={(ev) => set(ev.target.value.trim() ? ev.target.value : undefined)} autoComplete="off" />
          {hint}
        </label>
      );
  }
}

/**
 * Everything but rent or buy, folded under the one thing to press on a phone (Andrew, 2026-12-13).
 * Says how many choices are set, and opens itself when any is.
 */
export function FoldedFilters({ prefs, channels, source }: { prefs: PropertyPrefs; channels?: readonly Channel[]; source: string | null }) {
  const more = withLegacy(prefs, source);
  const channel = !channels || channels.includes(prefs.channel) ? prefs.channel : channels[0];
  const set =
    activeCount(more, source, channel) +
    (prefs.minBeds != null || prefs.maxBeds != null ? 1 : 0) +
    (prefs.minPrice != null || prefs.maxPrice != null ? 1 : 0) +
    (more.types ? 1 : 0);
  // opened by what was already set, then left to the person: clearing the last choice mustn't fold it shut
  const [opens] = useState(set > 0);
  return (
    <details className="more homes-filters" open={opens || undefined}>
      <summary>
        <span>Filters{set > 0 ? ` · ${set} on` : ""}</span>
        <span className="hint">Bedrooms, price, type and more</span>
      </summary>
      <FilterPanel prefs={prefs} channels={channels} source={source} part="rest" />
    </details>
  );
}

/**
 * What someone is looking for: renting or buying, price and bedrooms, the kind of home, and
 * behind "More filters" everything else the region's listings can be filtered by, in sections.
 * Built from the catalogue, so a region shows only what its source can apply.
 */
export function FilterPanel({
  prefs,
  channels = ["rent", "buy"],
  source,
  part = "all",
}: {
  prefs: PropertyPrefs;
  channels?: readonly Channel[];
  source: string | null;
  /** the phone's Homes sheet asks rent or buy first and keeps the rest behind "Filters" (Andrew, 2026-12-13) */
  part?: "all" | "channel" | "rest";
}) {
  const setPrefs = useApp((s) => s.setPrefs);
  const w = useWords();
  const channel = channels.includes(prefs.channel) ? prefs.channel : channels[0];
  const rent = channel === "rent";
  const more = withLegacy(prefs, source);
  const eff = effective(more, source, channel);
  const all = entriesFor(source, channel);
  const set = (id: string) => (v: FilterValue | undefined) => setPrefs(changed({ ...prefs, channel }, source, id, v));
  const typeEntry = all.find((e) => e.section === "basics" && e.kind === "types");
  // "House" alone still lets in duplex and garage units: the check that keeps them out goes right under it
  const wholeHouse = String(more.types ?? "").split(",").includes("house") ? all.find((e) => e.id === "wholeHouse") : undefined;
  const sections = SECTIONS.filter(([s]) => s !== "basics")
    .map(([s, title]) => ({ s, title, entries: all.filter((e) => e.section === s && e !== wholeHouse) }))
    .filter((x) => x.entries.length);
  const on = activeCount(more, source, channel);
  // what the defaults hide, said where anyone looking for a filter will look
  const hiddenByDefault = all.filter((e) => e.kind === "category" && source && e.default?.[source] === "hide" && eff[e.id] === "hide");
  const defaultsLine = hidingLine(hiddenByDefault.map((e) => e.label));
  // a value set by default reads as set: "Hide" for students shows as chosen
  const shown = (e: Entry) => (Object.hasOwn(more, e.id) ? more[e.id] : source ? e.default?.[source] : undefined);
  const channelPills = channels.length > 1 && (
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
  );
  if (part === "channel") return channelPills || null;
  return (
    <div className="prop-form">
      {part === "all" && channelPills}
      <div className="grid2">
        <label className="span2">
          Bedrooms
          <span className="pair">
            <input inputMode="numeric" placeholder="min" value={prefs.minBeds ?? ""} onChange={(e) => setPrefs({ minBeds: numOrUndef(e.target.value) })} aria-label="Minimum bedrooms" name="minBeds" autoComplete="off" />
            <input inputMode="numeric" placeholder="max" value={prefs.maxBeds ?? ""} onChange={(e) => setPrefs({ maxBeds: numOrUndef(e.target.value) })} aria-label="Maximum bedrooms" name="maxBeds" autoComplete="off" />
          </span>
        </label>
        <label className="span2">
          {priceLabel(source, rent, w)}
          <span className="pair">
            <input inputMode="numeric" placeholder="min" value={prefs.minPrice ?? ""} onChange={(e) => setPrefs({ minPrice: numOrUndef(e.target.value) })} aria-label="Minimum price" name="minPrice" autoComplete="off" />
            <input inputMode="numeric" placeholder="max" value={prefs.maxPrice ?? ""} onChange={(e) => setPrefs({ maxPrice: numOrUndef(e.target.value) })} aria-label="Maximum price" name="maxPrice" autoComplete="off" />
          </span>
        </label>
      </div>
      {typeEntry && <Row e={typeEntry} value={more[typeEntry.id]} channel={channel} set={set(typeEntry.id)} />}
      {wholeHouse && <Row e={wholeHouse} value={shown(wholeHouse)} channel={channel} set={set(wholeHouse.id)} />}
      {sections.length > 0 && (
        <details className="more more-filters" open={on > 0 || undefined}>
          <summary>
            <span>More filters{on > 0 ? ` · ${on} on` : ""}</span>
            {defaultsLine && <span className="hint">{defaultsLine}</span>}
          </summary>
          {sections.map(({ s, title, entries }) => {
            const summary = sectionSummary(entries, eff, channel);
            return (
              <details key={s} className="filter-section">
                <summary>
                  <span className="filter-title">
                    {title}
                    <span className="filter-chevron">
                      <Icon name="down" size={18} />
                    </span>
                  </span>
                  {summary && <span className="hint">{summary}</span>}
                </summary>
                <div className="filter-rows">
                  {s === "kinds" && <p className="hint">Only: just these homes. Hide: none of them. Either: no filter.</p>}
                  {entries.map((e) => (
                    <Row key={e.id} e={e} value={shown(e)} channel={channel} set={set(e.id)} />
                  ))}
                </div>
              </details>
            );
          })}
        </details>
      )}
      {anyFilterSet(prefs, source, channel) && (
        <button className="link clear-filters" onClick={() => clearWithUndo(cleared())}>
          Clear filters
        </button>
      )}
    </div>
  );
}

/** The filters set beyond the defaults, each one press from gone: the phone's summary under the count. */
export function FilterChips({ prefs, source, channel }: { prefs: PropertyPrefs; source: string | null; channel: Channel }) {
  const setPrefs = useApp((s) => s.setPrefs);
  const more = withLegacy(prefs, source);
  const eff = effective(more, source, channel);
  const ids = Object.keys(eff).filter((k) => !(source && entry(k)?.default?.[source] === eff[k]));
  if (!ids.length) return null;
  return (
    <ul className="filter-chips" aria-label="Filters on">
      {ids.map((k) => {
        const e = entry(k)!;
        const label = sectionSummary([e], eff, channel) || e.label;
        return (
          <li key={k}>
            <button className="chip" onClick={() => setPrefs(changed({ ...prefs, channel }, source, k, undefined))} aria-label={`Remove filter: ${label}`}>
              <span className="chip-text">{label}</span> <span aria-hidden>×</span>
            </button>
          </li>
        );
      })}
      {ids.length > 1 && (
        <li>
          <button className="link" onClick={() => clearWithUndo(clearedMore())}>
            Clear all
          </button>
        </li>
      )}
    </ul>
  );
}

/** "or" between the last two: "students, income-restricted or 55+". */
const orList = (xs: string[]) => (xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} or ${xs.at(-1)}`);

/**
 * What the filters did to this answer, in words, with the one thing to do about each: homes hidden by
 * default (and a way to show them), nothing left (and the filter that would bring most back), homes
 * that couldn't be checked, and few lookups left.
 */
export function FilterNotes({ prefs, source, channel, without, unchecked, lookupsLeft, count, ready }: {
  prefs: PropertyPrefs; source: string | null; channel: Channel; without?: Record<string, number>; unchecked?: string[]; lookupsLeft?: number; count: number; ready: boolean;
}) {
  const setPrefs = useApp((s) => s.setPrefs);
  const eff = effective(withLegacy(prefs, source), source, channel);
  const hiddenIds = Object.keys(without ?? {}).filter((k) => eff[k] === "hide");
  const hidden = hiddenIds.reduce((n, k) => n + (without?.[k] ?? 0), 0);
  const notes: JSX.Element[] = [];
  if (ready && hidden > 0) {
    const show = () => {
      let p: PropertyPrefs = { ...prefs, channel };
      for (const k of hiddenIds) p = { ...p, ...changed(p, source, k, "either") };
      setPrefs(p);
    };
    notes.push(
      <div key="hidden" className="filter-note">
        <p className="hint">
          {hidden.toLocaleString()} {orList(hiddenIds.map((k) => entry(k)!.label.toLowerCase()))} {hidden === 1 ? "home is" : "homes are"} hidden here.
        </p>
        <button className="btn" onClick={show}>
          Show {hidden === 1 ? "it" : "them"}
        </button>
      </div>,
    );
  }
  if (ready && count === 0) {
    const best = Object.entries(without ?? {}).filter(([k]) => eff[k] !== undefined && eff[k] !== "hide").sort((a, b) => b[1] - a[1])[0];
    if (best) {
      const e = entry(best[0])!;
      notes.push(
        <div key="without" className="filter-note">
          <p className="hint">
            Without <strong>{sectionSummary([e], eff, channel) || e.label}</strong> there would be {best[1].toLocaleString()} {best[1] === 1 ? "home" : "homes"} here.
          </p>
          <button className="btn" onClick={() => setPrefs(changed({ ...prefs, channel }, source, e.id, undefined))}>
            Remove that filter
          </button>
        </div>,
      );
    }
  }
  if (unchecked?.length) {
    notes.push(
      <p key="unchecked" className="hint">
        Some homes here couldn’t be checked for {orList(unchecked.map((k) => entry(k)?.label.toLowerCase() ?? k))}, so they’re left out.
      </p>,
    );
  }
  if (lookupsLeft !== undefined && lookupsLeft <= 5) {
    notes.push(
      <p key="left" className="hint">
        {lookupsLeft === 0 ? "No more new lookups this visit." : `A few more new lookups left this visit (${lookupsLeft}).`} Narrowing what’s already loaded doesn’t use them.
      </p>,
    );
  }
  return notes.length ? <div className="filter-notes">{notes}</div> : null;
}
