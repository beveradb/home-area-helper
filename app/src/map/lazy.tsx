import type { ComponentType } from "react";

/**
 * Where the map would be, when its code didn't arrive (a dropped connection, or a deploy that
 * replaced the files mid-visit): the questions beside it keep working, and a reload fetches it again.
 */
export function MapUnavailable() {
  return (
    <div className="map-failed" role="alert">
      <p>The map didn’t load.</p>
      <button className="btn" onClick={() => location.reload()}>
        Reload
      </button>
    </div>
  );
}

/**
 * The map's code (MapLibre, the basemap style, pmtiles), a chunk of its own so the app starts without
 * it. Called as App.tsx is loaded, so it downloads alongside the first render rather than after it.
 * A failure gives MapUnavailable, never an error that would take the whole app down.
 */
export function loadMap(load: () => Promise<{ default: ComponentType }> = () => import("./MapView")): Promise<{ default: ComponentType }> {
  return load().catch((e: unknown) => {
    console.error("The map's code didn't load", e);
    return { default: MapUnavailable };
  });
}
