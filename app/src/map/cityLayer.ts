/** City Finder on the map: the towns that fit as dots, the chosen one's streets outlined. */

import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, Map as MLMap, MapMouseEvent } from "maplibre-gl";
import type { LngLat } from "@homearea/engine";
import { type RefObject, useEffect, useMemo, useRef } from "react";
import { matchTowns } from "../cities/filter";
import { useCities } from "../cities/state";
import { useApp } from "../state/store";
import { type Box, leastZoom } from "./bounds";
import { ACTION } from "./colours";

const EMPTY = { type: "FeatureCollection", features: [] } as GeoJSON.FeatureCollection;
/** The answer's own layers, out of the way while towns are compared. */
const ANSWER = ["extent-line", "excluded-fill", "modes-fill", "result-fill", "result-edge", "excluded-line", "modes-line"];
/** Room round the towns, so a dot at the edge is whole. */
const FIT_PX = 32;

const around = (pts: LngLat[]): maplibregl.LngLatBounds => pts.reduce((b, p) => b.extend(p), new maplibregl.LngLatBounds());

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

  // the map is held near its region, which on a short screen cuts the ends off a tall country: not
  // while its towns are compared, where they wouldn't all fit (elsewhere the basemap's edge would show)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !on || !file?.towns.length) return;
    map.resize();
    const held = map.getMaxBounds();
    const { clientWidth, clientHeight } = map.getContainer();
    const zoom = map.cameraForBounds(around(file.towns.map((t) => t.point)), { padding: FIT_PX })?.zoom;
    if (!held || zoom === undefined || zoom >= leastZoom(held.toArray().flat() as Box, clientWidth, clientHeight)) return;
    map.setMaxBounds(null);
    return () => {
      if (mapRef.current === map) map.setMaxBounds(held);
    };
  }, [mapRef, ready, on, file]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    for (const id of ANSWER) if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", on ? "none" : "visible");
  }, [mapRef, ready, on]);

  // the towns that fit, and where the journey goes, in view. Not
  // while one town is being looked at
  const bbox = useApp((s) => s.manifest?.bbox);
  const goal = filters.journey?.at;
  const looking = !!selected;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !on || !ready || !bbox || looking) return;
    map.resize(); // the map has only now been shown, or changed its height
    const b = towns.length ? around([...towns.map((t) => t.point), ...(goal ? [goal] : [])]) : bbox;
    map.fitBounds(b, { padding: FIT_PX, maxZoom: 9, duration: ms(400) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapRef, ready, on, bbox, towns, goal, file]);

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
