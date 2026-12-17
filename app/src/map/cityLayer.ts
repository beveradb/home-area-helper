/** City Finder on the map: the towns that fit as dots, the chosen one's streets outlined. */

import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, Map as MLMap, MapMouseEvent } from "maplibre-gl";
import { type RefObject, useEffect, useMemo, useRef } from "react";
import { matchTowns } from "../cities/filter";
import { useCities } from "../cities/state";
import { useApp } from "../state/store";
import { ACTION } from "./colours";

const EMPTY = { type: "FeatureCollection", features: [] } as GeoJSON.FeatureCollection;
/** The answer's own layers, out of the way while towns are compared. */
const ANSWER = ["extent-line", "excluded-fill", "modes-fill", "result-fill", "result-edge", "excluded-line", "modes-line"];
/** A finger is wider than a small town's dot. */
const TAP_PX = 14;

/** The town nearest a tap, if one is under it. */
export function townAt(map: MLMap, e: MapMouseEvent): string | null {
  if (!map.getLayer("towns-dot")) return null;
  const { x, y } = e.point;
  const hits = map.queryRenderedFeatures([[x - TAP_PX, y - TAP_PX], [x + TAP_PX, y + TAP_PX]], { layers: ["towns-dot"] });
  let best: { id: string; d: number } | null = null;
  for (const h of hits) {
    const p = map.project((h.geometry as GeoJSON.Point).coordinates as [number, number]);
    const d = Math.hypot(p.x - x, p.y - y);
    if (!best || d < best.d) best = { id: String(h.properties.id), d };
  }
  return best?.id ?? null;
}

export function useCityLayer(mapRef: RefObject<MLMap | null>, ready: boolean, ms: (n: number) => number): void {
  const on = useApp((s) => s.view === "cities");
  const { file, filters, minutes, selected } = useCities();
  const pin = useRef<maplibregl.Marker | null>(null);
  const towns = useMemo(() => (on && file ? matchTowns(file, filters, minutes) : []), [on, file, filters, minutes]);
  // looked up by name, it may be a town that does not fit
  const chosen = on ? file?.towns.find((t) => t.id === selected?.id) : undefined;

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    if (!map.getSource("towns")) {
      map.addSource("town-edge", { type: "geojson", data: EMPTY });
      map.addLayer({ id: "town-fill", type: "fill", source: "town-edge", paint: { "fill-color": ACTION, "fill-opacity": 0.16 } });
      map.addLayer({ id: "town-line", type: "line", source: "town-edge", paint: { "line-color": ACTION, "line-width": 2.5 } });
      map.addSource("towns", { type: "geojson", data: EMPTY });
      map.addLayer({
        id: "towns-dot",
        type: "circle",
        source: "towns",
        // the biggest are drawn last, over the small ones round them
        layout: { "circle-sort-key": ["get", "people"] },
        paint: {
          "circle-color": ACTION,
          "circle-radius": ["interpolate", ["linear"], ["sqrt", ["get", "people"]], 70, 4, 1000, 10, 3000, 15],
          "circle-stroke-color": "#FFFFFF",
          "circle-stroke-width": ["case", ["get", "sel"], 4, 1.5],
        },
      });
      map.on("mouseenter", "towns-dot", () => (map.getCanvas().style.cursor = "pointer"));
      map.on("mouseleave", "towns-dot", () => (map.getCanvas().style.cursor = ""));
    }
    (map.getSource("towns") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: towns.map((t) => ({ type: "Feature", properties: { id: t.id, people: t.people, sel: t.id === chosen?.id }, geometry: { type: "Point", coordinates: t.point } })),
    });
    (map.getSource("town-edge") as GeoJSONSource).setData(
      chosen ? { type: "Feature", properties: {}, geometry: { type: "MultiPolygon", coordinates: chosen.outline.map((r) => [r]) } } : EMPTY,
    );
  }, [mapRef, ready, towns, chosen]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    for (const id of ANSWER) if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", on ? "none" : "visible");
  }, [mapRef, ready, on]);

  // comparing starts from the whole region, not from wherever the last search left the map
  const bbox = useApp((s) => s.manifest?.bbox);
  useEffect(() => {
    if (on && ready && bbox) mapRef.current?.fitBounds(bbox, { padding: 24, duration: 0 });
  }, [mapRef, ready, on, bbox]);

  // a town chosen from the list comes into view, with some of what is round it
  useEffect(() => {
    const map = mapRef.current;
    if (map && ready && chosen && selected?.from === "list") map.flyTo({ center: chosen.point, zoom: Math.max(map.getZoom(), 8), duration: ms(500) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected, ready]);

  // where the journey goes
  const to = on ? filters.journey?.at : undefined;
  const label = filters.journey?.label;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !to) return;
    const node = document.createElement("div");
    node.className = "target-pin journey-pin";
    node.setAttribute("role", "img");
    node.setAttribute("aria-label", `Journeys to ${label}`);
    pin.current = new maplibregl.Marker({ element: node, anchor: "center" }).setLngLat(to).addTo(map);
    return () => {
      pin.current?.remove();
      pin.current = null;
    };
  }, [mapRef, ready, to, label]);
}
