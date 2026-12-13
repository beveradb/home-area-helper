import type { LngLat } from "@homearea/engine";
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { formatPoint, inRegion } from "../coords";
import { type FoundElsewhere, regionAt, searchElsewhere } from "../data/elsewhere";
import type { PlaceResult } from "../geocode";
import { useApp, useWords } from "../state/store";
import { Flag } from "./Flag";
import { ReportLink } from "../feedback/ReportLink";

interface Props {
  label: string;
  /** current text (a target's or area's label) */
  value: string;
  placed: boolean;
  onPick(r: PlaceResult): void;
  /**
   * What the place is for: when it's found in another region, it moves there in this role.
   * "check" (looking a spot up on the answer's map) stays in this region.
   */
  role: "target" | "area" | "check";
  onFocus?(): void;
  hint?: string;
  /** extra hint shown only where the map is on screen beside the form */
  mapHint?: string;
  placeholder?: string;
}

/** One row of the list: a place here, a place in another region, or "where I am". */
type Item =
  | { type: "here"; r: PlaceResult }
  | { type: "move"; r: PlaceResult; regionId: string; regionName: string }
  | { type: "locate" };

/** Where the person is already searching, so nearer matches rank first: their other places, else a zoomed-in map. */
function useAround(): LngLat | undefined {
  const search = useApp((s) => s.search);
  const view = useApp((s) => s.viewBBox);
  return useMemo(() => {
    const placed = search.targets.find((t) => t.at)?.at ?? (search.area?.kind === "circle" ? search.area.at : null);
    if (placed) return placed;
    if (view && view[2] - view[0] < 1.5) return [(view[0] + view[2]) / 2, (view[1] + view[3]) / 2];
    return undefined;
  }, [search, view]);
}


/**
 * Combobox: anything someone might copy from a map app (an address, a place's name, a postcode
 * or ZIP code, coordinates, a link, a Plus Code), with suggestions from the region's own files.
 */
export function PlaceSearch({ label, value, placed, onPick, role, onFocus, hint, mapHint, placeholder }: Props) {
  const w = useWords();
  const geocoder = useApp((s) => s.geocoder);
  const regions = useApp((s) => s.regions);
  const regionId = useApp((s) => s.regionId);
  const moveToRegion = useApp((s) => s.moveToRegion);
  const around = useAround();
  const canLocate = typeof navigator !== "undefined" && "geolocation" in navigator;
  const manifestName = useApp((s) => s.manifest?.name);
  const manifest = useApp((s) => s.manifest);
  const regionName = regions?.find((r) => r.id === regionId)?.name ?? manifestName ?? "this area";
  const [text, setText] = useState(value);
  // the results and the text they answer: while they differ, a search is under way
  const [found, setFound] = useState<{ q: string; results: PlaceResult[]; elsewhere: FoundElsewhere[] } | null>(null);
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const [locating, setLocating] = useState<string | null>(null);
  // left with words typed but nothing chosen: the search still uses the old place, so say so
  const [unchosen, setUnchosen] = useState(false);
  const listId = useId();
  const seq = useRef(0);
  // the location request that's still wanted: typing or Escape cancels it, so a late answer
  // can't replace what the person typed meanwhile
  const locateSeq = useRef(0);

  useEffect(() => setText(value), [value]);

  const q = text.trim();
  useEffect(() => {
    if (!geocoder || !open || q.length < 2) {
      seq.current++; // a search still on its way answers text that's gone: drop it
      return;
    }
    const n = ++seq.current;
    const h = setTimeout(async () => {
      const results = await geocoder.search(q, around).catch(() => []);
      // nothing here: perhaps it's in another region (only the first few words typed are skipped)
      const elsewhere =
        role !== "check" && !results.length && regions && regions.length > 1 && q.length >= 3 ? await searchElsewhere(regions, regionId, q, 3, () => n === seq.current).catch(() => []) : [];
      if (n === seq.current) {
        setFound({ q, results, elsewhere });
        setHi(0);
      }
    }, 120);
    return () => clearTimeout(h);
  }, [q, geocoder, open, around, regions, regionId, role]);

  const edited = q !== value.trim();
  const current = found && found.q === q ? found : null;
  const searching = edited && q.length >= 2 && !current;
  // while the next answer comes, the last one stays up if it found anything (no flicker), but
  // never a stale "nothing found"
  const shown = current ?? (searching && found && (found.results.some((r) => !r.note) || found.elsewhere.length) ? found : null);

  // the rows that can be chosen, in order
  const items: Item[] = [];
  if (!q && canLocate) items.push({ type: "locate" });
  if (shown) {
    for (const r of shown.results) {
      if (r.note) continue;
      if (r.outside) {
        const other = regions && role !== "check" ? regionAt(regions, r.at, regionId) : undefined;
        if (other) items.push({ type: "move", r, regionId: other.id, regionName: other.name });
        continue;
      }
      items.push({ type: "here", r });
    }
    for (const f of shown.elsewhere) for (const r of f.results) items.push({ type: "move", r, regionId: f.region.id, regionName: f.region.name });
  }
  const notes = shown?.results.filter((r) => r.note) ?? [];
  const offMap = shown?.results.filter((r) => r.outside && !(regions && role !== "check" && regionAt(regions, r.at, regionId))) ?? [];
  const nothing = !!current && !items.length && !notes.length && !offMap.length;
  const showList = open && (q ? edited && q.length >= 2 : canLocate);

  // rows still showing from the last query can be seen but not chosen until this one answers
  const stale = !!shown && shown !== current;
  const choose = (item: Item) => {
    if (item.type === "locate") return locate();
    if (stale) return;
    setOpen(false);
    setUnchosen(false);
    if (item.type === "move" && role !== "check") {
      setText(item.r.label);
      void moveToRegion(item.regionId, { label: item.r.label, at: item.r.at }, role);
      return;
    }
    onPick(item.r);
    setText(item.r.label);
  };

  function locate() {
    const n = ++locateSeq.current;
    setLocating("Finding where you are…");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        if (n !== locateSeq.current) return;
        setLocating(null);
        const at: LngLat = [Math.round(pos.coords.longitude * 1e5) / 1e5, Math.round(pos.coords.latitude * 1e5) / 1e5];
        // here: used at once (a second tap on the coordinates was easy to miss on a phone)
        if (manifest && inRegion(at, manifest)) {
          setOpen(false);
          setUnchosen(false);
          setText(formatPoint(at));
          onPick({ label: formatPoint(at), detail: "Where you are now", kind: "point", at });
          return;
        }
        // elsewhere: through the same path as typed coordinates, so another region is offered
        setText(formatPoint(at));
        setOpen(true);
      },
      (err) => n === locateSeq.current && setLocating(err.code === err.PERMISSION_DENIED ? "Location is turned off for this site. You can type a place instead." : "Couldn’t find where you are. Try typing a place."),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 300000 },
    );
  }

  const optionId = (i: number) => `${listId}-o${i}`;

  return (
    <div className="place-search">
      <label htmlFor={`${listId}-input`} className="field-label">
        {label}
      </label>
      <input
        id={`${listId}-input`}
        role="combobox"
        aria-expanded={showList}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showList && items[hi] ? optionId(hi) : undefined}
        aria-describedby={`${listId}-hint`}
        autoComplete="off"
        spellCheck={false}
        enterKeyHint="search"
        placeholder={placeholder ?? w.placePlaceholder}
        value={text}
        onFocus={() => {
          onFocus?.();
          setOpen(true);
          setUnchosen(false);
          // "Use where I am now" is offered, not pre-chosen: Enter in an empty box does nothing
          if (!q) setHi(-1);
        }}
        onBlur={() =>
          setTimeout(() => {
            setOpen(false);
            setUnchosen(document.activeElement?.id !== `${listId}-input` && !!text.trim() && text.trim() !== value.trim());
          }, 150)
        }
        onChange={(e) => {
          setText(e.target.value);
          // emptied: "Use where I am now" is offered again, not chosen
          if (!e.target.value.trim()) setHi(-1);
          locateSeq.current++;
          setLocating(null);
          setUnchosen(false);
          setOpen(true);
        }}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setOpen(true);
            setHi((h) => Math.min(h + 1, items.length - 1));
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setHi((h) => Math.max(h - 1, 0));
          } else if (e.key === "Enter" && showList && items[hi] && (!stale || items[hi].type === "locate")) {
            e.preventDefault();
            choose(items[hi]);
          } else if (e.key === "Escape") {
            setOpen(false);
            locateSeq.current++;
            setLocating(null);
          }
        }}
      />
      {showList && (
        // nothing matched: the list holds only that line, and sits in the page rather than over it,
        // so "Tell us what you searched for" under it can be seen and pressed
        <ul id={listId} role="listbox" className={`suggestions${!searching && nothing ? " settled" : ""}`} aria-label={`${label} suggestions`} aria-busy={searching}>
          {items.flatMap((item, i) => {
            const prev = items[i - 1];
            const groupStart = item.type === "move" && !(prev?.type === "move" && prev.regionId === item.regionId);
            return [
              groupStart && item.type === "move" ? (
                <li key={`group-${item.regionId}`} role="presentation" className="s-group">
                  <Flag region={item.regionId} width={21} />
                  <span>
                    Not in {regionName}. In {item.regionName}, and choosing one moves your search there:
                  </span>
                </li>
              ) : null,
              <li
                key={item.type === "locate" ? "locate" : `${item.type}-${item.r.label}-${item.r.at.join()}`}
                id={optionId(i)}
                role="option"
                aria-selected={i === hi}
                aria-disabled={stale && item.type !== "locate" ? true : undefined}
                className={[i === hi ? "hi" : "", stale && item.type !== "locate" ? "stale" : ""].filter(Boolean).join(" ")}
                onMouseDown={(e) => {
                  e.preventDefault();
                  choose(item);
                }}
              >
                {item.type === "locate" ? (
                  <>
                    <span className="s-label">Use where I am now</span>
                    <span className="s-detail">Your browser will ask first</span>
                  </>
                ) : (
                  <>
                    <span className="s-label">{item.r.label}</span>
                    <span className="s-detail">{item.r.detail}</span>
                    {item.type === "move" && <span className="s-move">Switch to {item.regionName}</span>}
                  </>
                )}
              </li>,
            ];
          })}
          {notes.map((r) => (
            <li key={r.label} className="none" role="option" aria-selected={false} aria-disabled>
              <span className="s-label">{r.label}</span>
              <span className="s-detail">{r.detail}</span>
            </li>
          ))}
          {offMap.map((r) => (
            <li key={`off-${r.at.join()}`} className="none" role="option" aria-selected={false} aria-disabled>
              <span className="s-label">{r.label}</span>
              <span className="s-detail">That’s outside the places we have maps for.</span>
            </li>
          ))}
          {searching && !items.length && (
            <li className="none" role="option" aria-selected={false} aria-disabled>
              Searching…
            </li>
          )}
          {!searching && nothing && (
            <li className="none" role="option" aria-selected={false} aria-disabled>
              {w.noPlaces(regionName)}
            </li>
          )}
        </ul>
      )}
      {showList && !searching && nothing && (
        <ReportLink page="search" label="Tell us what you searched for" doing="Place search: nothing matched" offer={{ query: q }} />
      )}
      {/* what the list is doing, said once to screen readers (the rows themselves aren't announced) */}
      <p className="sr-only" role="status">
        {showList ? (searching ? "Searching" : nothing ? w.noPlaces(regionName) : items.length ? `${items.length} ${items.length === 1 ? "match" : "matches"}` : "") : ""}
      </p>
      {unchosen && (
        <p className="hint warn" role="status">
          {placed ? `Not changed: still “${value}”. Choose “${text.trim()}” from the list to use it.` : "Choose a place from the list to use it."}
        </p>
      )}
      {locating && (
        <p className="hint" role="status">
          {locating}
        </p>
      )}
      <p className="hint" id={`${listId}-hint`} hidden={placed || !hint}>
        {hint}
        {mapHint && <span className="desk-only"> {mapHint}</span>}
      </p>
    </div>
  );
}
