import { useApp } from "../state/store";

export function Saved() {
  const saved = useApp((s) => s.saved);
  const load = useApp((s) => s.load);
  const remove = useApp((s) => s.removeSaved);
  if (!saved.length) return null;
  return (
    <details className="saved">
      <summary>Saved searches ({saved.length})</summary>
      <ul>
        {saved.map((s) => (
          <li key={s.id}>
            <button className="linkish" onClick={() => load(s.search, { run: true })}>
              {s.name}
            </button>
            <span className="muted"> {new Date(s.savedAt).toLocaleDateString("en-GB")}</span>
            <button className="icon-btn small" aria-label={`Delete ${s.name}`} onClick={() => confirm(`Delete “${s.name}”?`) && remove(s.id)}>
              ×
            </button>
          </li>
        ))}
      </ul>
    </details>
  );
}
