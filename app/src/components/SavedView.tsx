import { useState } from "react";
import { canRun, useApp, useWords } from "../state/store";
import { Icon } from "./Icon";

export function SavedView() {
  // each region has its own list; before a region is chosen there is nothing to list
  const region = useApp((s) => s.regionId);
  const all = useApp((s) => s.saved);
  const saved = all.filter((s) => s.region === region);
  const search = useApp((s) => s.search);
  const load = useApp((s) => s.load);
  const save = useApp((s) => s.save);
  const remove = useApp((s) => s.removeSavedWithUndo);
  const suggested = search.targets.filter((t) => t.at).map((t) => t.label).join(" + ") || (search.area?.kind === "circle" ? search.area.label : "") || "My search";
  const [name, setName] = useState<string | null>(null);
  const [justSaved, setJustSaved] = useState(false);
  const runnable = canRun(search);
  const w = useWords();
  return (
    <div className="steps">
      <h2 className="view-title">Saved searches</h2>
      {runnable && (
        <form
          className="card save-form"
          onSubmit={(e) => {
            e.preventDefault();
            save((name ?? suggested).trim());
            setName(null);
            setJustSaved(true);
            setTimeout(() => setJustSaved(false), 2500);
          }}
        >
          <label className="field-label" htmlFor="save-name">
            Save the current search as
          </label>
          <div className="editor-row">
            <input id="save-name" type="text" value={name ?? suggested} maxLength={80} onChange={(e) => setName(e.target.value)} />
            <button className="btn primary" type="submit">
              Save
            </button>
          </div>
          <p className="hint" role="status">
            {justSaved ? "Saved on this device." : "Saved on this device only. Use “Copy link” on the Areas tab to share it."}
          </p>
        </form>
      )}
      {saved.length === 0 ? (
        <p className="lede">{runnable ? "Nothing saved yet." : "Nothing saved yet. Run a search and you can keep it here."}</p>
      ) : (
        <ul className="area-list">
          {saved.map((s) => (
            <li key={s.id} className="area">
              <button className="area-main" onClick={() => void load(s.search, { run: true, undoable: true })}>
                <b>{s.name}</b>
                <small>Saved {new Date(s.savedAt).toLocaleDateString(w.locale)}</small>
              </button>
              <button className="icon-btn" aria-label={`Delete ${s.name}`} onClick={() => remove(s.id)}>
                <Icon name="bin" />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
