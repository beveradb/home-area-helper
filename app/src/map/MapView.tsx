import "maplibre-gl/dist/maplibre-gl.css";
import type { LngLat, Mode } from "@homearea/engine";
import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, LayerSpecification, Map as MLMap, MapMouseEvent } from "maplibre-gl";
// MapLibre 6 ships its worker separately; Vite bundles it and gives us its URL.
import maplibreWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { Protocol } from "pmtiles";
import { useEffect, useRef, useState } from "react";
import { useApp } from "../state/store";
import { buildStyle, decileColourExpr, hatchImage, INK, MAGENTA, MODE_COLOURS, WALK_SHADE } from "./style";

let protocolAdded = false;
const EMPTY = { type: "FeatureCollection", features: [] } as GeoJSON.FeatureCollection;

function zonePopupHtml(props: Record<string, unknown>, indicators: { id: string; label: string }[]): string {
  const esc = (s: unknown) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
  const rows = indicators
    .filter((i) => props[i.id] !== undefined)
    .map((i) => `<tr><td>${esc(i.label)}</td><td class="num">${esc(props[i.id])}</td></tr>`)
    .join("");
  return `<div class="zone-pop"><strong>${esc(props.n)}</strong><div class="muted">${esc(props.c)} · deciles, 10 = least deprived</div><table>${rows}</table></div>`;
}

export function MapView() {
  const el = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MLMap | null>(null);
  const markers = useRef(new Map<string, maplibregl.Marker>());
  const manifest = useApp((s) => s.manifest);
  const base = useApp((s) => s.regionBase);
  const result = useApp((s) => s.result);
  const targets = useApp((s) => s.search.targets);
  const choropleth = useApp((s) => s.choropleth);
  const hidden = useApp((s) => s.hiddenLayers);
  const [ready, setReady] = useState(false);

  // create the map once the region is known
  useEffect(() => {
    if (!manifest || !base || !el.current || mapRef.current) return;
    if (!protocolAdded) {
      maplibregl.setWorkerUrl(maplibreWorkerUrl);
      maplibregl.addProtocol("pmtiles", new Protocol().tile);
      protocolAdded = true;
    }
    const map = new maplibregl.Map({
      container: el.current,
      style: buildStyle(manifest, base),
      center: manifest.defaultView.center,
      zoom: manifest.defaultView.zoom,
      maxBounds: [
        [manifest.bbox[0] - 4, manifest.bbox[1] - 3],
        [manifest.bbox[2] + 4, manifest.bbox[3] + 3],
      ],
      attributionControl: { compact: true },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    map.addControl(new maplibregl.ScaleControl({ unit: manifest.units === "imperial" ? "imperial" : "metric" }), "bottom-right");
    map.on("load", () => {
      map.addImage("hatch", hatchImage(), { pixelRatio: 2 });
      map.addSource("modes", { type: "geojson", data: EMPTY });
      map.addSource("excluded", { type: "geojson", data: EMPTY });
      map.addSource("extent", { type: "geojson", data: EMPTY });
      map.addSource("result", { type: "geojson", data: EMPTY });
      const firstLabel = map.getStyle().layers.find((l: LayerSpecification) => l.type === "symbol")?.id;
      map.addLayer(
        { id: "extent-line", type: "line", source: "extent", paint: { "line-color": INK, "line-width": 1.5, "line-dasharray": [1, 2], "line-opacity": 0.8 } },
        firstLabel,
      );
      map.addLayer({ id: "excluded-fill", type: "fill", source: "excluded", paint: { "fill-color": "#B5470B", "fill-opacity": 0.28 } }, firstLabel);
      map.addLayer(
        {
          id: "modes-line",
          type: "line",
          source: "modes",
          paint: { "line-color": ["get", "colour"], "line-width": 2, "line-dasharray": [2, 1.5], "line-opacity": 0.9 },
        },
        firstLabel,
      );
      map.addLayer({ id: "result-fill", type: "fill", source: "result", paint: { "fill-pattern": "hatch", "fill-opacity": 1 } }, firstLabel);
      map.addLayer({ id: "result-tint", type: "fill", source: "result", paint: { "fill-color": MAGENTA, "fill-opacity": 0.08 } }, firstLabel);
      map.addLayer({ id: "result-line", type: "line", source: "result", paint: { "line-color": INK, "line-width": 2.5 } }, firstLabel);
      setReady(true);
    });
    map.on("click", (e: MapMouseEvent) => {
      const st = useApp.getState();
      // An unplaced "around a place" area takes the click first: in a search without a
      // commute there's always an empty target card, which would otherwise claim it.
      const area = st.search.area;
      const targetFocused = st.activeTarget !== null && st.search.targets.some((t) => t.id === st.activeTarget && !t.at);
      if (area?.kind === "circle" && !area.at && !targetFocused) {
        st.setArea({ ...area, at: [e.lngLat.lng, e.lngLat.lat], label: area.label || "Dropped pin" });
        return;
      }
      const active = st.search.targets.find((t) => t.id === st.activeTarget) ?? st.search.targets.find((t) => !t.at);
      if (active && !active.at) {
        st.updateTarget(active.id, { at: [e.lngLat.lng, e.lngLat.lat], label: active.label || "Dropped pin" });
        return;
      }
      const f = map.queryRenderedFeatures(e.point, { layers: ["zones-fill"] })[0];
      if (f && st.manifest)
        new maplibregl.Popup({ closeButton: true, maxWidth: "280px" })
          .setLngLat(e.lngLat)
          .setHTML(zonePopupHtml(f.properties, st.manifest.zones.indicators))
          .addTo(map);
    });
    const reportView = () => {
      const b = map.getBounds();
      useApp.getState().setViewBBox([b.getWest(), b.getSouth(), b.getEast(), b.getNorth()]);
    };
    map.on("load", reportView);
    map.on("moveend", reportView);
    mapRef.current = map;
    const markerMap = markers.current;
    return () => {
      markerMap.forEach((m) => m.remove());
      markerMap.clear(); // markers belong to this map instance
      map.remove();
      mapRef.current = null;
      setReady(false);
    };
  }, [manifest, base]);

  // result layers
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !map.getSource("result")) return;
    const modeFeatures: GeoJSON.Feature[] = [];
    const excluded: GeoJSON.Feature[] = [];
    result?.targets.forEach((t, ti) => {
      for (const [mode, geom] of Object.entries(t.modes) as [Mode, GeoJSON.MultiPolygon][]) {
        if (hidden[`mode-${mode}`]) continue;
        modeFeatures.push({ type: "Feature", properties: { colour: MODE_COLOURS[mode], target: ti }, geometry: geom });
      }
    });
    if (result?.excluded && !hidden.excluded) excluded.push({ type: "Feature", properties: {}, geometry: result.excluded });
    (map.getSource("extent") as GeoJSONSource).setData(
      result?.extent && !hidden.extent ? { type: "Feature", properties: {}, geometry: result.extent } : EMPTY,
    );
    (map.getSource("modes") as GeoJSONSource).setData({ type: "FeatureCollection", features: modeFeatures });
    (map.getSource("excluded") as GeoJSONSource).setData({ type: "FeatureCollection", features: excluded });
    (map.getSource("result") as GeoJSONSource).setData(
      result && !hidden.result ? { type: "Feature", properties: {}, geometry: result.result } : EMPTY,
    );
  }, [result, hidden, ready]);

  // fit to a new result
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !result) return;
    const pts: LngLat[] = [];
    const add = (g: GeoJSON.MultiPolygon) => g.coordinates.forEach((p) => p[0].forEach((c) => pts.push(c as LngLat)));
    if (result.result.coordinates.length) add(result.result);
    else if (result.extent) add(result.extent);
    else result.targets.forEach((t) => Object.values(t.modes).forEach((g) => g && add(g)));
    result.targets.forEach((t) => pts.push(t.at));
    if (!pts.length) return;
    const b = new maplibregl.LngLatBounds(pts[0], pts[0]);
    pts.forEach((p) => b.extend(p));
    const mobile = window.innerWidth < 900;
    map.fitBounds(b, { padding: mobile ? 30 : { top: 50, bottom: 50, left: 60, right: 60 }, maxZoom: 15, duration: 600 });
  }, [result]);

  // choropleth
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !map.getLayer("zones-fill")) return;
    const zones = choropleth && choropleth !== WALK_SHADE ? choropleth : null;
    map.setPaintProperty("zones-fill", "fill-color", decileColourExpr(zones ?? "overall") as never);
    map.setPaintProperty("zones-fill", "fill-opacity", zones ? 0.55 : 0);
    map.setPaintProperty("zones-line", "line-opacity", zones ? 0.6 : 0);
    if (map.getLayer("walk-fill")) map.setPaintProperty("walk-fill", "fill-opacity", choropleth === WALK_SHADE ? 0.6 : 0);
  }, [choropleth, ready]);

  // target markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const seen = new Set<string>();
    targets.forEach((t, i) => {
      if (!t.at) return;
      seen.add(t.id);
      let mk = markers.current.get(t.id);
      if (!mk) {
        const node = document.createElement("div");
        node.className = "target-pin";
        mk = new maplibregl.Marker({ element: node, draggable: true, anchor: "bottom" }).setLngLat(t.at).addTo(map);
        mk.on("dragend", () => {
          const ll = mk!.getLngLat();
          useApp.getState().updateTarget(t.id, { at: [ll.lng, ll.lat] });
        });
        markers.current.set(t.id, mk);
      }
      mk.getElement().textContent = String(i + 1);
      mk.getElement().setAttribute("aria-label", `Target ${i + 1}: ${t.label}`);
      mk.setLngLat(t.at);
    });
    for (const [id, mk] of markers.current)
      if (!seen.has(id)) {
        mk.remove();
        markers.current.delete(id);
      }
    const first = targets.find((t) => t.at);
    if (first && !useApp.getState().result && map.getZoom() < 9) map.flyTo({ center: first.at!, zoom: 12, duration: 600 });
  }, [targets, ready]);

  return <div ref={el} className="map" role="region" aria-label="Map" data-testid="map" />;
}
