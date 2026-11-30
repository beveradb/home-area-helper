import { useEffect, useId, useRef, useState } from "react";
import type { PlaceResult } from "../geocode";
import { useApp, useWords } from "../state/store";

interface Props {
  label: string;
  /** current text (a target's or area's label) */
  value: string;
  placed: boolean;
  onPick(r: PlaceResult): void;
  onFocus?(): void;
  hint?: string;
  /** extra hint shown only where the map is on screen beside the form */
  mapHint?: string;
  placeholder?: string;
}

/** Combobox: postcode (or ZIP code) or place name, with suggestions from the static gazetteer. */
export function PlaceSearch({ label, value, placed, onPick, onFocus, hint, mapHint, placeholder }: Props) {
  const w = useWords();
  const geocoder = useApp((s) => s.geocoder);
  const [text, setText] = useState(value);
  const [results, setResults] = useState<PlaceResult[] | null>(null);
  const [open, setOpen] = useState(false);
  const [hi, setHi] = useState(0);
  const listId = useId();
  const seq = useRef(0);

  useEffect(() => setText(value), [value]);

  useEffect(() => {
    if (!geocoder || !open) return;
    const q = text.trim();
    const n = ++seq.current;
    const h = setTimeout(async () => {
      const r = q.length >= 2 ? await geocoder.search(q).catch(() => []) : null;
      if (n === seq.current) {
        setResults(r);
        setHi(0);
      }
    }, 120);
    return () => clearTimeout(h);
  }, [text, geocoder, open]);

  const pick = (r: PlaceResult) => {
    onPick(r);
    setText(r.label);
    setOpen(false);
  };
  const edited = text.trim() !== value.trim();
  const showList = open && results !== null && edited;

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
        aria-activedescendant={showList && results![hi] ? `${listId}-o${hi}` : undefined}
        autoComplete="off"
        spellCheck={false}
        enterKeyHint="search"
        placeholder={placeholder ?? w.placePlaceholder}
        value={text}
        onFocus={() => {
          onFocus?.();
          setOpen(true);
        }}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onChange={(e) => {
          setText(e.target.value);
          setOpen(true);
        }}
        onKeyDown={(e) => {
          const n = results?.length ?? 0;
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setHi((h) => Math.min(h + 1, n - 1));
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setHi((h) => Math.max(h - 1, 0));
          } else if (e.key === "Enter" && results?.[hi]) {
            e.preventDefault();
            pick(results[hi]);
          } else if (e.key === "Escape") setOpen(false);
        }}
      />
      {showList && (
        <ul id={listId} role="listbox" className="suggestions" aria-label={`${label} suggestions`}>
          {results!.map((r, i) => (
            <li
              key={`${r.label}-${r.at.join()}`}
              id={`${listId}-o${i}`}
              role="option"
              aria-selected={i === hi}
              className={i === hi ? "hi" : ""}
              onMouseDown={(e) => {
                e.preventDefault();
                pick(r);
              }}
            >
              <span className="s-label">{r.label}</span>
              <span className="s-detail">{r.detail}</span>
            </li>
          ))}
          {results!.length === 0 && (
            <li className="none" role="option" aria-selected={false} aria-disabled>
              {w.noPlaces}
            </li>
          )}
        </ul>
      )}
      {!placed && hint && (
        <p className="hint">
          {hint}
          {mapHint && <span className="desk-only"> {mapHint}</span>}
        </p>
      )}
    </div>
  );
}
