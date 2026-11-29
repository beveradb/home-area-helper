import { useEffect, useId, useRef, useState } from "react";
import type { PlaceResult } from "../geocode";
import { useApp } from "../state/store";

interface Props {
  label: string;
  /** current text (a target's or area's label) */
  value: string;
  placed: boolean;
  onPick(r: PlaceResult): void;
  onFocus?(): void;
  hint?: string;
}

/** Combobox: postcode or place name, with suggestions from the static gazetteer. */
export function PlaceSearch({ label, value, placed, onPick, onFocus, hint }: Props) {
  const geocoder = useApp((s) => s.geocoder);
  const [text, setText] = useState(value);
  const [results, setResults] = useState<PlaceResult[]>([]);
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
      const r = q.length >= 2 ? await geocoder.search(q) : [];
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

  return (
    <div className="place-search">
      <label htmlFor={`${listId}-input`} className="field-label">
        {label}
      </label>
      <input
        id={`${listId}-input`}
        role="combobox"
        aria-expanded={open && results.length > 0}
        aria-controls={listId}
        aria-autocomplete="list"
        autoComplete="off"
        placeholder="Postcode, town, station or place"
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
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setHi((h) => Math.min(h + 1, results.length - 1));
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setHi((h) => Math.max(h - 1, 0));
          } else if (e.key === "Enter" && results[hi]) {
            e.preventDefault();
            pick(results[hi]);
          } else if (e.key === "Escape") setOpen(false);
        }}
      />
      {open && results.length > 0 && (
        <ul id={listId} role="listbox" className="suggestions">
          {results.map((r, i) => (
            <li
              key={`${r.label}-${r.at.join()}`}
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
        </ul>
      )}
      {!placed && hint && <p className="hint">{hint}</p>}
    </div>
  );
}
