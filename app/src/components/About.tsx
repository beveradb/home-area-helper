import { WALK_COLOURS, WALK_SHADE } from "../map/style";
import { useApp } from "../state/store";

export function About() {
  const manifest = useApp((s) => s.manifest);
  const choropleth = useApp((s) => s.choropleth);
  const setChoropleth = useApp((s) => s.setChoropleth);
  if (!manifest) return null;
  return (
    <footer className="about">
      <label className="choro">
        Shade the map by
        <select value={choropleth ?? ""} onChange={(e) => setChoropleth(e.target.value || null)}>
          <option value="">Nothing</option>
          {manifest.walkability && <option value={WALK_SHADE}>Walkability</option>}
          {manifest.zones.indicators.map((i) => (
            <option key={i.id} value={i.id}>
              {i.label}
            </option>
          ))}
        </select>
      </label>
      {choropleth === WALK_SHADE && (
        <div className="ramp walk" aria-label="Walkability colours, least to most walkable">
          <span>Car-dependent</span>
          <span className="bar" style={{ background: `linear-gradient(90deg, ${WALK_COLOURS.join(", ")})` }} />
          <span>Very walkable</span>
        </div>
      )}
      {choropleth && choropleth !== WALK_SHADE && (
        <div className="ramp" aria-label="Decile colours, most deprived to least deprived">
          <span>Most deprived</span>
          <span className="bar" />
          <span>Least</span>
        </div>
      )}
      <details>
        <summary>How this works</summary>
        <p>
          For each place you add, we work out where you could start from and still arrive by {manifest.arriveBy} on a weekday,
          for each way of travelling you choose, using OpenStreetMap roads and paths. Areas reachable by any of your chosen
          journeys are kept. You can also search without a commute, around a town or across the map view. Then
          neighbourhoods below your chosen deprivation and walkability levels are removed.
        </p>
        {manifest.walkability && <p>{manifest.walkability.note}</p>}
        <p>
          Everything is calculated in your browser from open data; nothing you search for is sent anywhere. Travel times are
          estimates without live traffic.
        </p>
        <p>Data version {manifest.version}.</p>
      </details>
      <details>
        <summary>Data sources</summary>
        <ul>
          {manifest.attribution.map((a) => (
            <li key={a.text}>{a.url ? <a href={a.url} target="_blank" rel="noopener noreferrer">{a.text}</a> : a.text}</li>
          ))}
        </ul>
      </details>
      <p className="muted">
        A hobby project, free and open source on{" "}
        <a href="https://github.com/beveradb/home-area-helper" target="_blank" rel="noopener noreferrer">
          GitHub
        </a>
        .
      </p>
    </footer>
  );
}
