import { useEffect, useMemo, useRef, useState } from "react";
import { COUNTRIES, partsOf, REGIONS } from "../config";
import { browserTimeZone, countryOf, guessRegion, orderRegions, type RegionEntry } from "../data/region";
import { useApp } from "../state/store";
import { Flag } from "./Flag";
import { Icon } from "./Icon";
import { countryHover, lit } from "./OverviewMap";

/**
 * The countries, in the regions' order: a country split into regions (the USA) is one entry
 * holding them; a country that is one region (Great Britain) is that region.
 */
export function groupRegions(ordered: RegionEntry[]): { country: string | null; regions: RegionEntry[] }[] {
  const out: { country: string | null; regions: RegionEntry[] }[] = [];
  for (const r of ordered) {
    const c = r.id.includes("-") && COUNTRIES[countryOf(r.id)] ? countryOf(r.id) : null;
    const same = c ? out.find((g) => g.country === c) : undefined;
    if (same) same.regions.push(r);
    else out.push({ country: c, regions: [r] });
  }
  return out;
}

/** A country with more regions than this gets a box to find one by name (the USA's states). */
export const FIND_FROM = 9;

const typedText = (typed: string) => typed.trim().toLowerCase().replace(/\s+/g, " ");
/** Typed letters start the text, or one of its words. */
const starts = (q: string, text: string) => {
  const t = text.toLowerCase();
  return t.startsWith(q) || t.split(/[\s,]+/).some((w) => w.startsWith(q));
};

/** The regions a few typed letters mean: the start of any word of the name, or a state's two letters. */
export function matchRegions(rows: RegionEntry[], typed: string): RegionEntry[] {
  const q = typedText(typed);
  if (!q) return rows;
  return rows.filter((r) => starts(q, r.name) || (q.length === 2 && r.id.split("-")[1] === q));
}

/**
 * The countries a few typed letters mean, once there are many (29 on 2026-12-13): by name, by the
 * line under it ("England" finds Great Britain), or, for a country split into regions, by any of
 * its regions ("Texas" finds the United States).
 */
export function matchGroups(groups: { country: string | null; regions: RegionEntry[] }[], typed: string) {
  const q = typedText(typed);
  if (!q) return groups;
  return groups.filter((g) =>
    g.country
      ? starts(q, COUNTRIES[g.country].name) || matchRegions(g.regions, typed).length > 0
      : g.regions.some((r) => starts(q, r.name) || starts(q, REGIONS[r.id]?.blurb ?? "")),
  );
}

/**
 * "Where are you looking?", in the same two levels as the map beside it on a desktop: first the
 * countries, the likeliest first (guessed from the browser's time zone, with no network call);
 * pressing a country split into regions (the USA) shows its regions, with a way back. Pressing a
 * region moves on, like step 1. This is the way for a keyboard, a screen reader and a phone.
 */
export function RegionStep() {
  const regions = useApp((s) => s.regions);
  const current = useApp((s) => (s.manifest ? s.regionId : null));
  const hasSearch = useApp((s) => s.regionAsk?.from === "change" && (s.search.targets.some((t) => t.at) || !!s.search.area));
  const choose = useApp((s) => s.chooseRegion);
  const ordered = useMemo(() => (regions ? orderRegions(regions, guessRegion(regions, browserTimeZone())) : []), [regions]);
  const groups = useMemo(() => groupRegions(ordered), [ordered]);
  const now = regions?.find((r) => r.id === current)?.name;
  const changing = useApp((s) => s.regionAsk?.from === "change");
  const hover = useApp((s) => s.regionHover);
  // on a first visit the pitch above this card has already said what the site is for
  // within the questions the pitch above has said what the site is for
  const inQuestions = useApp((s) => s.wizard.active);
  const setLevel = useApp((s) => s.setRegionLevel);
  const wanted = useApp((s) => s.regionLevel);
  // a country's regions, if it has any here (a level with none shows the countries)
  const inside = groups.find((g) => g.country && g.country === wanted);
  const level = inside ? wanted : null;
  // a long list (the USA's states) can be narrowed by typing
  const [typed, setTyped] = useState("");
  const finding = inside ? inside.regions.length >= FIND_FROM : groups.length >= FIND_FROM;
  const shown = inside ? (finding ? matchRegions(inside.regions, typed) : inside.regions) : [];
  const shownGroups = !inside && finding ? matchGroups(groups, typed) : groups;
  const none = finding && !!typed.trim() && (inside ? !shown.length : !shownGroups.length);
  // Enter takes the first row left: a region, or a country's regions
  const takeFirst = () => {
    if (inside) {
      if (shown.length) void choose(shown[0].id);
      return;
    }
    const g = shownGroups[0];
    if (!g) return;
    if (!g.country) return void choose(g.regions[0].id);
    // typed a region's name, not the country's: that region when it is the only one; else the
    // country's own list, with what was typed carried into its box
    if (!starts(typedText(typed), COUNTRIES[g.country].name)) {
      const one = matchRegions(g.regions, typed);
      if (one.length === 1) return void choose(one[0].id);
      carry.current = typed;
    }
    go(g.country, true);
  };
  // a country opened from what was typed ("texas") keeps it, to find the region in it
  const carry = useRef("");
  useEffect(() => {
    setTyped(carry.current);
    carry.current = "";
  }, [level]);
  const options = useRef<HTMLDivElement>(null);
  // where the keyboard goes after the level changes from the list: the first row, or back to the country
  const focusNext = useRef<string | null>(null);

  // pressing a row closes the question with the pointer still on it: no mouseleave or blur comes
  useEffect(() => () => useApp.setState({ regionHover: null }), []);
  useEffect(() => {
    const sel = focusNext.current;
    focusNext.current = null;
    if (sel) options.current?.closest("section")?.querySelector<HTMLElement>(sel)?.focus({ preventScroll: sel === "h2" });
  }, [level]);
  // `keys`: from a keyboard (a click with no pointer, or Escape), so the focus goes to the first
  // row, or back to the country; otherwise to the new heading, which says where you are without
  // lighting a row's shape on the map (the pressed button is gone, and focus mustn't fall to the page)
  const go = (to: string | null, keys = false) => {
    focusNext.current = keys ? (to ? ".option" : `[data-country="${level}"]`) : "h2";
    setLevel(to);
  };
  // Escape: changing region, it keeps the one you have, like "Keep …"; otherwise it goes back to
  // the countries (a sheet open over it takes Escape first)
  useEffect(() => {
    if (!(changing && current) && !level) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape" || e.defaultPrevented || document.querySelector("dialog[open]")) return;
      if (changing && current) void choose(current);
      else go(null, true);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [changing, current, choose, level]);

  const hoverOn = (id: string) => ({
    onMouseEnter: () => useApp.setState({ regionHover: id }),
    onMouseLeave: () => useApp.setState({ regionHover: null }),
    onFocus: () => useApp.setState({ regionHover: id }),
    onBlur: () => useApp.setState({ regionHover: null }),
  });
  const nowTag = (
    <span className="now-tag" id="region-now">
      Now
    </span>
  );
  const regionRow = (r: RegionEntry, blurb: boolean) => (
    <button
      key={r.id}
      className="option region-option"
      data-hover={lit(hover, r.id) ? "1" : undefined}
      onClick={() => void choose(r.id)}
      {...hoverOn(r.id)}
      aria-describedby={changing && r.id === current ? "region-now" : undefined}
    >
      <Flag region={r.id} width={36} />
      <span>
        {r.name}
        {blurb && REGIONS[r.id]?.blurb && <small>{REGIONS[r.id].blurb}</small>}
      </span>
      {changing && r.id === current && nowTag}
      <Icon name="next" />
    </button>
  );
  const countryName = level ? `${COUNTRIES[level].the ? "the " : ""}${COUNTRIES[level].name}` : null;

  return (
    <section className="card">
      <h2 tabIndex={-1}>{countryName ? `Where in ${countryName}?` : "Where are you looking?"}</h2>
      {now && hasSearch ? (
        <p className="lede">You’re looking in {now} now. Choosing somewhere else clears your search.</p>
      ) : level ? (
        <p className="lede">We have maps of these {COUNTRIES[level].part}s so far.</p>
      ) : (
        <p className="lede">{inQuestions ? "We have maps for these places so far." : "Choose where you’re house-hunting. We have maps for these places so far."}</p>
      )}
      {level && (
        <button className="back-countries" onClick={(e) => go(null, e.detail === 0)}>
          <Icon name="back" />
          All countries
        </button>
      )}
      {finding && (
        <div className="find-region">
          <label className="field-label" htmlFor="find-region">
            {level ? `Find a ${COUNTRIES[level].part}` : "Find a country"}
          </label>
          <input
            id="find-region"
            type="text"
            value={typed}
            autoComplete="off"
            autoCapitalize="words"
            spellCheck={false}
            enterKeyHint="go"
            onChange={(e) => setTyped(e.target.value)}
            onKeyDown={(e) => {
              // Enter takes the first one left; Escape clears what was typed before it means "back"
              if (e.key === "Enter" && typed.trim()) takeFirst();
              else if (e.key === "Escape" && typed) {
                e.preventDefault();
                setTyped("");
              }
            }}
          />
        </div>
      )}
      {none && (
        <p className="find-none" role="status">
          {level ? `No map of a ${COUNTRIES[level].part} called “${typed.trim()}” yet.` : `No map of “${typed.trim()}” yet.`}
        </p>
      )}
      <div className="options" ref={options}>
        {inside
          ? shown.map((r) => regionRow(r, false))
          : shownGroups.map(({ country, regions: rows }) => {
              if (!country) return rows.map((r) => regionRow(r, true));
              const here = changing && !!current && countryOf(current) === country && current.includes("-");
              return (
                <button
                  key={country}
                  className="option region-option"
                  data-country={country}
                  data-hover={hover && rows.some((r) => lit(hover, r.id)) ? "1" : undefined}
                  onClick={(e) => go(country, e.detail === 0)}
                  {...hoverOn(countryHover(country))}
                  aria-describedby={here ? "region-now" : undefined}
                >
                  <Flag region={country} width={36} />
                  <span>
                    {COUNTRIES[country].name}
                    <small>Maps of {partsOf(country, rows.length)}</small>
                  </span>
                  {here && nowTag}
                  <Icon name="next" />
                </button>
              );
            })}
      </div>
      {/* opened to change region: a way back that changes nothing */}
      {changing && now && current && (
        <button className="btn wide keep-region" onClick={() => void choose(current)}>
          Keep {now}
        </button>
      )}
    </section>
  );
}
