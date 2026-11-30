import { useApp, type View } from "../state/store";
import { splitAreas } from "./AreasView";
import { Icon } from "./Icon";

const TABS: { view: View; label: string; icon: string }[] = [
  { view: "search", label: "Search", icon: "search" },
  { view: "areas", label: "Areas", icon: "areas" },
  { view: "saved", label: "Saved", icon: "saved" },
];

export function TabBar() {
  const view = useApp((s) => s.view);
  const setView = useApp((s) => s.setView);
  const areas = useApp((s) => s.result?.areas);
  const parts = areas?.length ? splitAreas(areas).main.length : 0;
  return (
    <nav className="tabbar" aria-label="Sections">
      {TABS.map((t) => (
        <button key={t.view} className={view === t.view ? "on" : ""} aria-current={view === t.view ? "page" : undefined} onClick={() => setView(t.view)}>
          <Icon name={t.icon} size={24} />
          <span>
            {t.label}
            {t.view === "areas" && parts ? <span className="count"> {parts}</span> : null}
          </span>
        </button>
      ))}
    </nav>
  );
}
