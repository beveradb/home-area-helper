import { ALL_MODES, type CityCriterion, type CityTown, type Mode, type RegionManifest, STATION_ACCESS, type StationAccess } from "@homearea/engine";
import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import { Icon } from "../components/Icon";
import { PlaceSearch } from "../components/PlaceSearch";
import { useApp } from "../state/store";
import { arrivalWindow, clock, DEFAULT_MINUTES, listWords, MINUTE_CHOICES, modeLabel, stationModes } from "../words";
import { hasCities } from "./data";
import { type CityJourney, blockingFilter, leftOut, matchTowns, misses, PEOPLE_LEVELS, sortTowns, townAtPoint, townNames, unknown } from "./filter";
import { useCities } from "./state";
import { facts, filterName, leftOutText, level, people, townsFit } from "./words";

/** Shown without opening "More filters": the ones most people start from, where the region has them. */
const UP_FRONT = ["coffee", "price", "gigabit", "walkable"];
const FIRST = 40;
const TRANSIT: Mode[] = ["bus", "coach", "train", "transit"];

function Choice({ label, value, onChange, children }: { label: string; value: string | number; onChange(v: string): void; children: React.ReactNode }) {
  return (
    <label className="inline-field">
      {label}
      <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)}>
        {children}
      </select>
    </label>
  );
}

function CriterionChoice({ c }: { c: CityCriterion }) {
  const v = useCities((s) => s.filters.values[c.id] ?? 0);
  const setValue = useCities((s) => s.setValue);
  return (
    <Choice label={c.label} value={v} onChange={(x) => setValue(c.id, Number(x))}>
      <option value={0}>Any</option>
      {c.levels.map((l) => (
        <option key={l} value={l}>
          {level(c, l)}
        </option>
      ))}
    </Choice>
  );
}

/** Which type of home the prices are for, where the region has prices by type. */
function HomeTypeChoice() {
  const prices = useCities((s) => s.prices);
  const homeType = useCities((s) => s.homeType);
  const setHomeType = useCities((s) => s.setHomeType);
  if (!prices) return null;
  return (
    <Choice label="Type of home" value={homeType ?? ""} onChange={(v) => setHomeType(v || null)}>
      <option value="">Any type</option>
      {prices.types.map((t) => (
        <option key={t.id} value={t.id}>
          {t.label}
        </option>
      ))}
    </Choice>
  );
}

function Journey({ manifest }: { manifest: RegionManifest }) {
  const journey = useCities((s) => s.filters.journey);
  const setJourney = useCities((s) => s.setJourney);
  const status = useCities((s) => s.journeyStatus);
  const error = useCities((s) => s.journeyError);
  const modes = ALL_MODES.filter((m) => manifest.modes[m]?.enabled);
  const first: Mode = (["train", "transit", "drive"] as Mode[]).find((m) => modes.includes(m)) ?? modes[0];
  const trip = manifest.locale === "en-US" ? "trip" : "journey";
  // taken away, the search starts afresh; picking a place must not, or the keyboard would lose it
  const [cleared, setCleared] = useState(0);
  return (
    <div className="city-journey">
      <PlaceSearch
        key={cleared}
        label="Near enough to somewhere you need to get to?"
        value={journey?.label ?? ""}
        placed={!!journey}
        role="check"
        onPick={(r) => void setJourney({ mode: first, minutes: DEFAULT_MINUTES[first] ?? 60, ...journey, label: r.label, at: r.at })}
      />
      {journey && (
        <>
          <div className="city-grid">
            <Choice label="Travelling" value={journey.mode} onChange={(m) => void setJourney({ ...journey, mode: m as Mode })}>
              {modes.map((m) => (
                <option key={m} value={m}>
                  {modeLabel(m, manifest)}
                </option>
              ))}
            </Choice>
            <Choice label="For at most" value={journey.minutes} onChange={(m) => void setJourney({ ...journey, minutes: Number(m) })}>
              {MINUTE_CHOICES.map((m) => (
                <option key={m} value={m}>
                  {m} min
                </option>
              ))}
            </Choice>
            {stationModes(manifest).includes(journey.mode) && (
              <Choice label="Getting to the station" value={journey.toStation ?? "walk"} onChange={(h) => void setJourney({ ...journey, toStation: h as StationAccess })}>
                <option value="walk">On foot</option>
                {manifest.modes.cycle?.enabled && <option value="cycle">By bike, up to {STATION_ACCESS.cycle.capS / 60} min</option>}
                {manifest.modes.drive?.enabled && <option value="drive">By car, up to {STATION_ACCESS.drive.capS / 60} min</option>}
              </Choice>
            )}
          </div>
          {stationModes(manifest).includes(journey.mode) && journey.toStation === "drive" && <p className="hint">We can’t tell whether a station has parking, or space in it.</p>}
          <p className={status === "error" ? "hint warn" : "hint"} role="status">
            {status === "running"
              ? `Working out the ${trip}s…`
              : status === "error"
                ? `${error} The list isn’t limited by this ${trip}.`
                : `From the best spot within ${manifest.units === "imperial" ? "half a mile" : "800 m"} of each town’s middle, ${TRANSIT.includes(journey.mode) ? `the quickest ${trip} that gets in between ${arrivalWindow(manifest)}` : `arriving by ${clock(manifest.arriveBy, manifest.locale)}`} on a weekday.`}
          </p>
          <div className="btn-row">
            {status === "error" && (
              <button className="btn" onClick={() => void setJourney(journey)}>
                Try again
              </button>
            )}
            <button
              className="btn"
              onClick={() => {
                setCleared(cleared + 1);
                void setJourney(null);
              }}
            >
              Remove this {trip}
            </button>
          </div>
        </>
      )}
    </div>
  );
}

function TownRow({ town, lines, name }: { town: CityTown; lines: string[]; name: string }) {
  const selected = useCities((s) => s.selected);
  const select = useCities((s) => s.select);
  const findAreas = useCities((s) => s.findAreas);
  const on = selected?.id === town.id;
  const el = useRef<HTMLLIElement>(null);
  useEffect(() => {
    if (on && selected?.from === "map") el.current?.scrollIntoView?.({ block: "nearest" });
  }, [on, selected]);
  return (
    <li className={`area town${on ? " on" : ""}`} ref={el}>
      <button className="town-main" aria-pressed={on} onClick={() => select(on ? null : town.id)}>
        <b>{name}</b>
        {lines.map((l) => (
          <small key={l}>{l}</small>
        ))}
      </button>
      <button className="btn" onClick={() => findAreas(town)} aria-label={`Find areas in ${name}`}>
        Find areas here
      </button>
    </li>
  );
}

/** One town, by any name it goes by: shown whether or not it fits, with what it misses. */
function LookUp({ manifest, sort, names }: { manifest: RegionManifest; sort: string; names: Record<string, string> }) {
  const { file, filters, minutes } = useCities();
  const select = useCities((s) => s.select);
  const [looked, setLooked] = useState<{ label: string; town: CityTown | null } | null>(null);
  const [cleared, setCleared] = useState(0);
  if (!file) return null;
  const { town } = looked ?? { town: null };
  const missing = town ? misses(file, filters, minutes, town) : [];
  const blank = town ? unknown(file, filters, town) : [];
  return (
    <div className="town-lookup">
      <PlaceSearch
        key={cleared}
        label="Looking for one town?"
        value={looked?.label ?? ""}
        placed={!!looked}
        role="check"
        onPick={(r) => {
          const found = townAtPoint(file, r.at);
          setLooked({ label: r.label, town: found });
          if (found) select(found.id);
        }}
      />
      {looked && (
        <section aria-label="The town you looked up">
          {town ? (
            <>
              {missing.length > 0 && <p className="hint">Doesn’t fit {listWords(missing.map((id) => `“${filterName(id, filters, file.criteria, manifest.locale)}”`))}.</p>}
              {blank.length > 0 && <p className="hint">Not in the list: there’s no figure here for {listWords(blank.map((id) => (file.criteria.find((c) => c.id === id)?.label ?? id).toLowerCase()))}.</p>}
              <ul className="area-list">
                <TownRow town={town} name={names[town.id]} lines={facts(town, filters, file.criteria, minutes, sort, manifest.locale)} />
              </ul>
            </>
          ) : (
            <p className="hint">There’s no town of 5,000 people or more near {looked.label}.</p>
          )}
          <button
            className="btn"
            onClick={() => {
              setCleared(cleared + 1);
              setLooked(null);
            }}
          >
            Clear
          </button>
        </section>
      )}
    </div>
  );
}

/** Towns side by side (City Finder): what matters to you, the towns that have it, and on to the areas of one. */
export function CitiesView({ manifest }: { manifest: RegionManifest }) {
  const { file, status, filters, minutes, journeyStatus, sort, selected, prices, homeType } = useCities();
  const load = useCities((s) => s.load);
  // the towns on screen are always this region's: Undo, or a region changed from here, brings another's
  const base = useCities((s) => s.base);
  const regionBase = useApp((s) => s.regionBase);
  useEffect(() => {
    if (regionBase && base !== regionBase) void useCities.getState().open({ replace: true });
  }, [base, regionBase]);
  const setPeople = useCities((s) => s.setPeople);
  const setValue = useCities((s) => s.setValue);
  const setJourney = useCities((s) => s.setJourney);
  const setSort = useCities((s) => s.setSort);
  const clearFilters = useCities((s) => s.clearFilters);
  const regionName = useApp((s) => s.regions?.find((r) => r.id === s.regionId)?.name) ?? manifest.name;
  const [all, setAll] = useState(false);
  const towns = useMemo(() => (file ? sortTowns(matchTowns(file, filters, minutes), sort, file, minutes) : []), [file, filters, minutes, sort]);
  const names = useMemo(() => (file ? townNames(file) : {}), [file]);
  const without = useMemo(() => (file ? leftOut(file, filters, minutes) : []), [file, filters, minutes]);
  const title = <h2 className="view-title">Compare towns in {regionName}</h2>;

  if (status === "error")
    return (
      <div className="areas" role="alert">
        {title}
        <p className="lede">The towns didn’t load. Check your connection and try again.</p>
        <button className="btn primary wide" onClick={() => void load()}>
          Try again
        </button>
      </div>
    );
  if (!file || base !== regionBase)
    return (
      <div className="areas">
        {title}
        <p className="lede">Loading the towns…</p>
      </div>
    );

  const up = UP_FRONT.map((id) => file.criteria.find((c) => c.id === id)).filter((c): c is CityCriterion => !!c);
  const more = file.criteria.filter((c) => !up.includes(c));
  const moreOn = more.filter((c) => (filters.values[c.id] ?? 0) > 0).length;
  const anyOn = !!homeType || !!filters.journey || filters.people > 0 || Object.values(filters.values).some((v) => v > 0);
  const block = towns.length ? null : blockingFilter(file, filters, minutes);
  const drop = (id: string) => (id === "people" ? setPeople(0) : id === "journey" ? void setJourney(null) : setValue(id, 0));
  // a town chosen on the map is in the list even when it would be below "Show all"
  const at = selected ? towns.findIndex((t) => t.id === selected.id) : -1;
  const shown = all || at >= FIRST ? towns : towns.slice(0, FIRST);

  return (
    <div className="areas cities">
      {title}
      <p className="lede">Choose what matters to you. Leave the rest on “Any”.</p>
      <section className="card" aria-label="What matters to you">
        <Journey manifest={manifest} />
        <div className="city-grid">
          <Choice label="Size" value={filters.people} onChange={(v) => setPeople(Number(v))}>
            <option value={0}>Any</option>
            {PEOPLE_LEVELS.map((n) => (
              <option key={n} value={n}>
                {people(n)} or more
              </option>
            ))}
          </Choice>
          {up.map((c) => (
            <Fragment key={c.id}>
              {c.id === prices?.of && <HomeTypeChoice />}
              <CriterionChoice c={c} />
            </Fragment>
          ))}
        </div>
        <details className="more">
          <summary>More to compare{moreOn ? ` (${moreOn} on)` : ""}</summary>
          <div className="city-grid">
            {more.map((c) => (
              <CriterionChoice key={c.id} c={c} />
            ))}
          </div>
        </details>
        {/* a measure's caution belongs where it is used (DESIGN.md, "Neighbourhood criteria") */}
        {(filters.values.better ?? 0) > 0 && <p className="hint">{file.criteria.find((c) => c.id === "better")?.how}</p>}
        {file.missing.length > 0 && (
          <p className="hint">
            Not available in {regionName}: {listWords(file.missing.map((m) => m.label.toLowerCase()))}.
          </p>
        )}
        {anyOn && (
          <button className="btn" onClick={clearFilters}>
            Set all back to Any
          </button>
        )}
      </section>

      <LookUp manifest={manifest} sort={sort} names={names} />
      <div className="town-head">
        <div role="status">
          <h3>{journeyStatus === "running" ? "Working it out…" : townsFit(towns.length)}</h3>
        </div>
        {towns.length > 1 && (
          <label className="town-sort">
            Order
            <select aria-label="Order of the towns" value={sort} onChange={(e) => setSort(e.target.value)}>
              <option value="people">Most people</option>
              {filters.journey && <option value="journey">Shortest {manifest.locale === "en-US" ? "trip" : "journey"}</option>}
              {file.criteria.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.kind === "money" ? `Lowest ${c.label.toLowerCase()}` : `Most ${c.label.toLowerCase()}`}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>
      {journeyStatus !== "running" &&
        without.map((x) => (
          <p key={x.id} className="hint">
            {leftOutText(x.id, x.towns, file.criteria)}
          </p>
        ))}
      {towns.length === 0 &&
        (block ? (
          <button className="btn" onClick={() => drop(block.id)}>
            Drop “{filterName(block.id, filters, file.criteria, manifest.locale)}” to see {block.towns === 1 ? "1 town" : `${block.towns} towns`}
          </button>
        ) : (
          <p className="lede">No single choice is in the way: set a few back to “Any”.</p>
        ))}
      <ul className="area-list">
        {shown.map((t) => (
          <TownRow key={t.id} town={t} name={names[t.id]} lines={facts(t, filters, file.criteria, minutes, sort, manifest.locale)} />
        ))}
      </ul>
      {shown.length < towns.length && (
        <button className="btn" onClick={() => setAll(true)}>
          Show all {towns.length.toLocaleString("en-GB")}
        </button>
      )}
      <details className="more">
        <summary>How these are counted</summary>
        <p className="hint">Towns are places of 5,000 people or more. Where towns have grown together, each has the streets nearest to it. Populations are for a town’s built-up area, so they can differ from the official count. A town that runs over the line into a neighbouring region is counted whole; one that meets another country stops at the border.</p>
        <dl className="counted">
          {file.criteria.map((c) => (
            <div key={c.id}>
              <dt>{c.label}</dt>
              <dd>{c.how}</dd>
            </div>
          ))}
        </dl>
        <ul className="town-sources">
          {file.attribution.map((a) => (
            <li key={a.text}>
              {a.url ? (
                <a href={a.url} target="_blank" rel="noreferrer">
                  {a.text}
                </a>
              ) : (
                a.text
              )}
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

/** The region versions known to have towns: the first screen asks once, however often it is shown. */
const offered = new Set<string>();

/**
 * The way in. Nothing where the region has no towns to compare. `door`: on the first screen beside
 * the first question, for people who don't know which town yet; `hint`: a line where someone is
 * about to name a town; `journey`: under a commute search's areas, taking the journey along.
 */
export function CompareTowns({ manifest, base, as, journey }: { manifest: RegionManifest; base: string | null; as: "door" | "hint" | "journey"; journey?: CityJourney }) {
  // shown from the start unless the manifest says otherwise (every region has towns since 2026-12-17),
  // so the first question doesn't jump down when the answer comes; taken away if it is no
  const [has, setHas] = useState(manifest.cities ? manifest.cities.count > 0 : true);
  const open = useCities((s) => s.open);
  const setJourney = useCities((s) => s.setJourney);
  useEffect(() => {
    let live = true;
    if (base && !offered.has(base))
      void hasCities(base, manifest).then((h) => {
        if (h) offered.add(base);
        if (live) setHas(h);
      });
    return () => {
      live = false;
    };
  }, [base, manifest]);
  if (!has) return null;
  if (as === "door")
    return (
      <button className="option door" onClick={() => void open()}>
        <span>
          Not sure which town yet?
          <small>Compare towns: the journey, the size and what’s in them</small>
        </span>
        <Icon name="next" />
      </button>
    );
  if (as === "hint")
    return (
      <p className="hint">
        Not sure which town?{" "}
        <button className="link" onClick={() => void open()}>
          Compare towns
        </button>
      </p>
    );
  return (
    <p className="hint">
      Not sure which town?{" "}
      <button className="link" onClick={() => void open().then(() => journey && setJourney(journey))}>
        Compare the towns within this journey
      </button>
    </p>
  );
}
