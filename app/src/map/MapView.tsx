import "maplibre-gl/dist/maplibre-gl.css";
import type { LngLat, QueryResult } from "@homearea/engine";
import * as maplibregl from "maplibre-gl";
import type { GeoJSONSource, LayerSpecification, Map as MLMap, MapMouseEvent } from "maplibre-gl";
// MapLibre 6 ships its worker separately; Vite bundles it and gives us its URL.
import maplibreWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import { Protocol } from "pmtiles";
import { useEffect, useRef, useState } from "react";
import { splitAreas } from "../components/AreasView";
import { scaleWords } from "../criteria";
import { isPending, resultQuery, useApp } from "../state/store";
import { setMapInstance } from "./instance";
import { areaLabel, zonePopup } from "./nodes";
import { ACTION, BANDS, bandedTile, buildStyle, decileColourExpr, INK, RULED_OUT, WALK_SHADE } from "./style";
import { type Box, placeEdgeLabels, type EdgeShape } from "./edgeLabels";
import { reachLayers } from "./whyLayers";
import { PATHS } from "../components/Icon";
import { areaChip } from "../words";
import { useCities } from "../cities/state";
import { townAt, useCityLayer } from "./cityLayer";
import { initialBounds } from "./initialView";

let protocolAdded = false;
/** Camera moves and fades are instant for people who ask for less motion. */
const ms = (n: number): number => (typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : n);
const EMPTY = { type: "FeatureCollection", features: [] } as GeoJSON.FeatureCollection;
/** Areas that get their name written on the map (the rest are named in the list). */
const MAX_LABELS = 6;
/** half the room a place's pin takes on the map, with a little air: no "why" label goes over it */
const PIN_R = 20;

/**
 * Everything a result should keep in view: the answer (or what stands in for it) and the pins. A
 * search limited to one place shows that place: the pin it travels to may be an hour away, and
 * would leave the answer a speck.
 */
function resultBounds(result: QueryResult | null): maplibregl.LngLatBounds | null {
  if (!result) return null;
  const pts: LngLat[] = [];
  const add = (g: GeoJSON.MultiPolygon) => g.coordinates.forEach((p) => p[0].forEach((c) => pts.push(c as LngLat)));
  if (result.extent) add(result.extent);
  else if (result.result.coordinates.length) add(result.result);
  else result.targets.forEach((t) => Object.values(t.modes).forEach((g) => g && add(g)));
  if (!result.extent) result.targets.forEach((t) => pts.push(t.at));
  if (!pts.length) return null;
  const b = new maplibregl.LngLatBounds(pts[0], pts[0]);
  pts.forEach((p) => b.extend(p));
  return b;
}

/** Grey diagonal hatching for "ruled out", drawn once into an image the map can repeat. */
function hatch(): { width: number; height: number; data: Uint8Array } {
  const n = 10;
  const data = new Uint8Array(n * n * 4);
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      const i = (y * n + x) * 4;
      const line = (x + y) % n < 2;
      // #8A7F8E: solid on the stripes, faint between them
      data.set([0x8a, 0x7f, 0x8e, line ? 230 : 70], i);
    }
  return { width: n, height: n, data };
}

/** A why layer's name on the map: its colour, an icon from the app's set, and plain text. */
function whyLabel(text: string, colour: string, kind: string, icon?: string): HTMLElement {
  const node = document.createElement("div");
  node.className = `why-label why-${kind}`;
  node.style.setProperty("--c", colour);
  if (icon && PATHS[icon]) {
    const dot = document.createElement("span");
    dot.className = "why-dot";
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("width", "14");
    svg.setAttribute("height", "14");
    svg.setAttribute("aria-hidden", "true");
    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", PATHS[icon]);
    svg.append(path);
    dot.append(svg);
    node.append(dot);
  }
  node.append(document.createTextNode(text));
  return node;
}

function boundsOfRing(ring: number[][]): maplibregl.LngLatBounds {
  const b = new maplibregl.LngLatBounds(ring[0] as LngLat, ring[0] as LngLat);
  ring.forEach((p) => b.extend(p as LngLat));
  return b;
}

export function MapView() {
  const el = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MLMap | null>(null);
  const markers = useRef(new Map<string, maplibregl.Marker>());
  const labels = useRef<maplibregl.Marker[]>([]);
  const manifest = useApp((s) => s.manifest);
  const base = useApp((s) => s.regionBase);
  const result = useApp((s) => s.result);
  const targets = useApp((s) => s.search.targets);
  const area = useApp((s) => s.search.area);
  const choropleth = useApp((s) => s.choropleth);
  const why = useApp((s) => s.why);
  // the explanatory layers show only while "Why these areas?" is open
  const whyOpen = useApp((s) => s.sheet?.kind === "why");
  const search = useApp((s) => s.search);
  const resultFor = useApp((s) => s.resultFor);
  const whyLabels = useRef<maplibregl.Marker[]>([]);
  const selected = useApp((s) => s.selectedArea);
  const names = useApp((s) => s.areaNames);
  const named = useApp((s) => s.areasNamed);
  const view = useApp((s) => s.view);
  const stale = useApp((s) => isPending(s) || s.status === "running");
  const check = useApp((s) => s.check);
  const checkMarker = useRef<maplibregl.Marker | null>(null);
  // the view before a check moved the camera, to go back to when the check closes (null: the person moved the map since)
  const beforeCheck = useRef<{ center: maplibregl.LngLat; zoom: number } | null>(null);
  const [ready, setReady] = useState(false);

  useCityLayer(mapRef, ready, ms);

  // the region's outline, once its map is ready (a small bundled file per region, loaded with it)
  const regionId = manifest?.id;
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map || !regionId) return;
    let live = true;
    void import("./regionOutline").then(async (m) => {
      const outline = live ? await m.regionOutline(regionId) : null;
      if (!outline || !map.getSource("region-line")) return;
      (map.getSource("region-line") as GeoJSONSource).setData(outline.line);
    });
    return () => {
      live = false;
    };
  }, [ready, regionId]);

  // create the map once the region is known
  useEffect(() => {
    if (!manifest || !base || !el.current || mapRef.current) return;
    if (!protocolAdded) {
      maplibregl.setWorkerUrl(maplibreWorkerUrl);
      const pmtiles = new Protocol();
      maplibregl.addProtocol("pmtiles", pmtiles.tile);
      // a basemap in several files, one per band of zooms (style.ts): each tile from its own file
      maplibregl.addProtocol(BANDS, (params, abort) => pmtiles.tile({ ...params, url: bandedTile(params.url) }, abort));
      protocolAdded = true;
    }
    const map = new maplibregl.Map({
      container: el.current,
      style: buildStyle(manifest, base),
      // the whole region, fitted to the screen (initialView.ts)
      bounds: initialBounds(manifest),
      fitBoundsOptions: { padding: 24 },
      maxBounds: [
        [manifest.bbox[0] - 4, manifest.bbox[1] - 3],
        [manifest.bbox[2] + 4, manifest.bbox[3] + 3],
      ],
      attributionControl: { compact: true },
    });
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    map.addControl(new maplibregl.ScaleControl({ unit: manifest.units === "imperial" ? "imperial" : "metric" }), "bottom-right");
    map.on("load", () => {
      // on a small map the credit starts folded so it doesn't cover the answer; its button opens it
      if ((el.current?.clientWidth ?? 0) < 600) el.current?.querySelector(".maplibregl-ctrl-attrib")?.classList.remove("maplibregl-compact-show");
      for (const id of ["region-line", "modes", "excluded", "extent", "result"]) map.addSource(id, { type: "geojson", data: EMPTY });
      const firstLabel = map.getStyle().layers.find((l: LayerSpecification) => l.type === "symbol")?.id;
      // the region itself (regionOutline.ts): its own line, under everything the search draws, gone
      // by street level. No dimming outside it: the map reaches 30 miles past the line, and an
      // answer can be there (Andrew, 2026-12-05)
      map.addLayer(
        {
          id: "region-line",
          type: "line",
          source: "region-line",
          layout: { "line-join": "round" },
          paint: { "line-color": INK, "line-width": ["interpolate", ["linear"], ["zoom"], 5, 1.5, 9, 2], "line-opacity": ["interpolate", ["linear"], ["zoom"], 5, 0.6, 8, 0.45, 10, 0] },
        },
        firstLabel,
      );
      map.addLayer({ id: "extent-line", type: "line", source: "extent", paint: { "line-color": INK, "line-width": 1.5, "line-dasharray": [1, 2], "line-opacity": 0.7 } }, firstLabel);
      // ruled out: grey hatching, so it reads as "not here" over any colour beneath
      if (!map.hasImage("ruled-out")) map.addImage("ruled-out", hatch());
      map.addLayer({ id: "excluded-fill", type: "fill", source: "excluded", paint: { "fill-pattern": "ruled-out" } }, firstLabel);
      // how far each way of travelling reaches: its own colour, a pale fill and a solid edge
      map.addLayer({ id: "modes-fill", type: "fill", source: "modes", paint: { "fill-color": ["get", "c"], "fill-opacity": 0.16 } }, firstLabel);
      // the answer: one solid colour with a white edge, stronger when selected
      map.addLayer(
        { id: "result-fill", type: "fill", source: "result", paint: { "fill-color": ACTION, "fill-opacity": ["case", ["==", ["get", "sel"], 1], 0.95, 0.85], "fill-opacity-transition": { duration: ms(350) } } },
        firstLabel,
      );
      map.addLayer({ id: "result-edge", type: "line", source: "result", paint: { "line-color": "#FFFFFF", "line-width": ["case", ["==", ["get", "sel"], 1], 4, 2.5] } }, firstLabel);
      // the why layers' edges go over the see-through answer, so each keeps its own colour
      map.addLayer({ id: "excluded-line", type: "line", source: "excluded", paint: { "line-color": RULED_OUT, "line-width": 1.5 } }, firstLabel);
      map.addLayer({ id: "modes-line", type: "line", source: "modes", layout: { "line-join": "round" }, paint: { "line-color": ["get", "c"], "line-width": 2.5, "line-opacity": 0.9 } }, firstLabel);
      map.on("mouseenter", "result-fill", () => (map.getCanvas().style.cursor = "pointer"));
      map.on("mouseleave", "result-fill", () => (map.getCanvas().style.cursor = ""));
      setReady(true);
      setMapInstance(map);
    });
    map.on("click", (e: MapMouseEvent) => {
      const st = useApp.getState();
      if (st.view === "cities") {
        const id = townAt(map, e);
        useCities.getState().select(id === useCities.getState().selected?.id ? null : id, "map");
        return;
      }
      // An unplaced "around a place" area takes the click first: in a search without a
      // commute there's always an empty target, which would otherwise claim it.
      const a = st.search.area;
      const targetFocused = st.activeTarget !== null && st.search.targets.some((t) => t.id === st.activeTarget && !t.at);
      if (a?.kind === "circle" && !a.at && !targetFocused) {
        st.setArea({ ...a, at: [e.lngLat.lng, e.lngLat.lat], label: a.label || "Dropped pin" });
        return;
      }
      const active = st.search.targets.find((t) => t.id === st.activeTarget) ?? st.search.targets.find((t) => !t.at);
      const answering = st.view === "search" || st.sheet?.kind === "target";
      if (active && !active.at && answering) {
        st.updateTarget(active.id, { at: [e.lngLat.lng, e.lngLat.lat], label: active.label || "Dropped pin" });
        return;
      }
      const hit = map.getLayer("result-fill") ? map.queryRenderedFeatures(e.point, { layers: ["result-fill"] })[0] : undefined;
      if (hit) {
        const i = Number(hit.properties.i);
        // with homes showing, tapping an area moves the homes to it (and never deselects it)
        if (st.sheet?.kind === "homes" && st.manifest?.listings) {
          if (st.sheet.index !== i) {
            st.selectArea(i, "map");
            st.openSheet({ kind: "homes", index: i });
          }
          return;
        }
        st.selectArea(st.selectedArea?.index === i ? null : i, "map");
        return;
      }
      // anywhere else, once there's an answer: why this spot is in or out
      if (st.result && st.manifest) {
        void st.checkPoint([e.lngLat.lng, e.lngLat.lat]);
        return;
      }
      if (!st.choropleth || st.choropleth === WALK_SHADE) return;
      const f = map.queryRenderedFeatures(e.point, { layers: ["zones-fill"] })[0];
      if (f && st.manifest)
        new maplibregl.Popup({ closeButton: true, maxWidth: "280px" })
          .setLngLat(e.lngLat)
          .setDOMContent(zonePopup(f.properties, st.manifest.zones.indicators, scaleWords(st.manifest)))
          .addTo(map);
    });
    const reportView = () => {
      const b = map.getBounds();
      useApp.getState().setViewBBox([b.getWest(), b.getSouth(), b.getEast(), b.getNorth()]);
    };
    map.on("load", reportView);
    map.on("moveend", reportView);
    mapRef.current = map;
    // The map is hidden on phones outside the Areas tab, and a map made while hidden has no
    // size: follow its container, so widening the window or switching tab always fills it.
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(() => map.resize());
    observer?.observe(el.current);
    const markerMap = markers.current;
    const labelList = labels;
    return () => {
      observer?.disconnect();
      setMapInstance(null);
      markerMap.forEach((m) => m.remove());
      markerMap.clear(); // markers belong to this map instance
      labelList.current.forEach((m) => m.remove());
      labelList.current = [];
      map.remove();
      mapRef.current = null;
      setReady(false);
    };
  }, [manifest, base]);

  // The map is hidden or smaller on phones outside the Areas tab: when it comes back, size it
  // and bring the answer back into view.
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.resize();
    const b = resultBounds(useApp.getState().result);
    if (b && view === "areas") map.fitBounds(b, { padding: window.innerWidth < 900 ? 28 : 60, maxZoom: 15, duration: 0 });
  }, [view, ready]);

  // result and "why" layers
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !map.getSource("result")) return;
    const st = useApp.getState();
    const reach = whyOpen && st.manifest ? reachLayers(result, resultQuery(st), st.manifest).filter((l) => !why.hiddenReach.includes(l.key)) : [];
    const modeFeatures: GeoJSON.Feature[] = reach.map((l) => ({ type: "Feature", properties: { c: l.colour }, geometry: l.geometry }));
    // the edge of the search is the edge of the answer: shown unless switched off in the sheet
    const showExtent = !whyOpen || why.extent;
    (map.getSource("extent") as GeoJSONSource).setData(result?.extent && showExtent ? { type: "Feature", properties: {}, geometry: result.extent } : EMPTY);
    (map.getSource("modes") as GeoJSONSource).setData({ type: "FeatureCollection", features: modeFeatures });
    (map.getSource("excluded") as GeoJSONSource).setData(result?.excluded && whyOpen && why.excluded ? { type: "Feature", properties: {}, geometry: result.excluded } : EMPTY);
    (map.getSource("result") as GeoJSONSource).setData({
      type: "FeatureCollection",
      features: (result?.result.coordinates ?? []).map((rings, i) => ({
        type: "Feature",
        properties: { i, sel: selected?.index === i ? 1 : 0 },
        geometry: { type: "Polygon", coordinates: rings },
      })),
    });
  }, [result, why, whyOpen, selected, ready]);

  // while a changed search is being worked out the old answer fades back, then the new one arrives
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !map.getLayer("result-fill")) return;
    // while "Why these areas?" is open the answer lets the layers beneath show through it
    map.setPaintProperty("result-fill", "fill-opacity", stale ? 0.3 : whyOpen ? 0.45 : ["case", ["==", ["get", "sel"], 1], 0.95, 0.85]);
    map.setPaintProperty("result-edge", "line-opacity", whyOpen ? 0 : 1);
  }, [stale, whyOpen, ready]);

  // each "why" layer named on its own edge, inside the visible map; re-placed as the map moves
  useEffect(() => {
    const map = mapRef.current;
    const clear = () => {
      whyLabels.current.forEach((m) => m.remove());
      whyLabels.current = [];
    };
    clear();
    const st = useApp.getState();
    if (!map || !ready || !whyOpen || !result || !st.manifest) return;
    const items: { id: string; text: string; icon?: string; colour: string; kind: string; geometry: GeoJSON.MultiPolygon }[] = [];
    for (const l of reachLayers(result, resultQuery(st), st.manifest))
      if (!why.hiddenReach.includes(l.key)) items.push({ id: l.key, text: l.label, icon: l.mode, colour: l.colour, kind: "reach", geometry: l.geometry });
    if (result.excluded && why.excluded) items.push({ id: "excluded", text: "Ruled out", icon: "minus", colour: RULED_OUT, kind: "excluded", geometry: result.excluded });
    if (result.extent && why.extent && search.area)
      items.push({ id: "extent", text: areaChip(search.area, st.manifest.units === "imperial"), colour: INK, kind: "extent", geometry: result.extent });
    if (!items.length) return;
    const markersById = new Map(items.map((it) => [it.id, new maplibregl.Marker({ element: whyLabel(it.text, it.colour, it.kind, it.icon), anchor: "center" })]));
    whyLabels.current = [...markersById.values()];
    // each label's real size: a place's name makes some twice as wide as a fixed box allows
    const sizes = new Map<string, { w: number; h: number }>();
    for (const [id, mk] of markersById) {
      const el = mk.getElement();
      const was = el.style.cssText;
      el.style.cssText += ";position:absolute;visibility:hidden;left:-9999px;top:0";
      document.body.appendChild(el);
      if (el.offsetWidth) sizes.set(id, { w: el.offsetWidth, h: el.offsetHeight });
      el.remove();
      el.style.cssText = was;
    }
    const place = () => {
      const canvas = map.getCanvas();
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      // where the sheet covers the map (the bottom of it on a phone), no label goes
      const box = canvas.getBoundingClientRect();
      const sheet = document.querySelector("dialog.sheet[open]")?.getBoundingClientRect();
      const overlaps = sheet && sheet.right > box.left && sheet.left < box.right && sheet.bottom > box.top && sheet.top < box.bottom;
      const avoid: Box[] = overlaps ? [{ x0: sheet.left - box.left, y0: sheet.top - box.top, x1: sheet.right - box.left, y1: sheet.bottom - box.top }] : [];
      // nor over a place's pin (or the town looked around): the label would hide what it explains
      const pins = [...useApp.getState().search.targets.map((t) => t.at), search.area?.kind === "circle" ? search.area.at : null];
      for (const at of pins) {
        if (!at) continue;
        const p = map.project(at as [number, number]);
        avoid.push({ x0: p.x - PIN_R, y0: p.y - PIN_R, x1: p.x + PIN_R, y1: p.y + PIN_R });
      }
      // nor over an area's name on the map
      for (const node of el.current?.querySelectorAll<HTMLElement>(".area-label") ?? []) {
        const r = node.getBoundingClientRect();
        if (r.width) avoid.push({ x0: r.left - box.left, y0: r.top - box.top, x1: r.right - box.left, y1: r.bottom - box.top });
      }
      const shapes: EdgeShape[] = items.map((it) => ({
        id: it.id,
        box: sizes.get(it.id),
        rings: it.geometry.coordinates.map((poly) => poly[0].map((c) => {
          const p = map.project(c as [number, number]);
          return [p.x, p.y] as [number, number];
        })),
      }));
      const spots = placeEdgeLabels(shapes, { width, height, margin: 8, box: { w: 180, h: 36 }, avoid });
      for (const [id, mk] of markersById) {
        const spot = spots[id];
        if (!spot) {
          mk.remove();
          continue;
        }
        const ll = map.unproject(spot);
        mk.setLngLat(ll).addTo(map);
      }
    };
    place();
    // and again once the sheet has opened and taken its place on screen (it rises for 0.22 s)
    const frame = requestAnimationFrame(place);
    const settled = setTimeout(place, 300);
    map.on("moveend", place);
    map.on("resize", place);
    return () => {
      map.off("moveend", place);
      map.off("resize", place);
      cancelAnimationFrame(frame);
      clearTimeout(settled);
      clear();
    };
  }, [result, resultFor, search, why, whyOpen, ready]);

  // area names on the map: the bigger areas only, so they don't pile up
  useEffect(() => {
    const map = mapRef.current;
    labels.current.forEach((m) => m.remove());
    labels.current = [];
    // positions ("2 miles north of ...") are too long to sit on the map; real names fit
    if (!map || !ready || !result || !named) return;
    const small = window.innerWidth < 900;
    const main = splitAreas(result.areas).main;
    // one area around a single pin needs no name on the map (it would sit on the pin)
    if (main.length < 2 && result.targets.length === 1) return;
    for (const a of main.slice(0, small ? 3 : MAX_LABELS)) {
      // on a phone-sized map only the leading place of "A & B" fits
      const name = small ? names[a.index]?.split(" & ")[0] : names[a.index];
      if (!name) continue;
      const node = areaLabel(name, names[a.index], selected?.index === a.index, () => {
        const st = useApp.getState();
        st.selectArea(st.selectedArea?.index === a.index ? null : a.index, "map");
      });
      labels.current.push(new maplibregl.Marker({ element: node, anchor: "center" }).setLngLat(a.centre).addTo(map));
    }
  }, [result, names, named, selected, ready]);

  // fit to a new result
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !result) return;
    const b = resultBounds(result);
    if (!b) return;
    map.resize();
    map.fitBounds(b, { padding: window.innerWidth < 900 ? 28 : 60, maxZoom: 15, duration: ms(600) });
  }, [result]);

  // an area chosen from the list comes into view on the map
  useEffect(() => {
    const map = mapRef.current;
    const ring = selected && result?.result.coordinates[selected.index]?.[0];
    if (!map || !ring || selected.from !== "list") return;
    map.fitBounds(boundsOfRing(ring), { padding: window.innerWidth < 900 ? 40 : 90, maxZoom: 14, duration: ms(500) });
  }, [selected, result]);

  // whole-map colouring
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready || !map.getLayer("zones-fill")) return;
    const zones = choropleth && choropleth !== WALK_SHADE ? choropleth : null;
    map.setPaintProperty("zones-fill", "fill-color", decileColourExpr(zones ?? "overall") as never);
    map.setPaintProperty("zones-fill", "fill-opacity", zones ? 0.55 : 0);
    map.setPaintProperty("zones-line", "line-opacity", zones ? 0.6 : 0);
    if (map.getLayer("walk-fill")) map.setPaintProperty("walk-fill", "fill-opacity", choropleth === WALK_SHADE ? 0.6 : 0);
  }, [choropleth, ready]);

  // pins: the places you need to get to, and the centre of an "around a place" search
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const seen = new Set<string>();
    const many = targets.filter((t) => t.at).length > 1;
    const place = (id: string, at: LngLat, text: string, label: string, onDrop: (ll: LngLat) => void) => {
      seen.add(id);
      let mk = markers.current.get(id);
      if (!mk) {
        const node = document.createElement("div");
        node.className = "target-pin";
        mk = new maplibregl.Marker({ element: node, draggable: true, anchor: "center" }).setLngLat(at).addTo(map);
        const m = mk;
        m.on("dragend", () => onDrop([m.getLngLat().lng, m.getLngLat().lat]));
        markers.current.set(id, mk);
      }
      mk.getElement().textContent = text;
      mk.getElement().setAttribute("aria-label", label);
      mk.setLngLat(at);
    };
    targets.forEach((t, i) => {
      if (t.at) place(t.id, t.at, many ? String(i + 1) : "", `Place ${i + 1}: ${t.label}`, (ll) => useApp.getState().updateTarget(t.id, { at: ll }));
    });
    if (area?.kind === "circle" && area.at)
      place("area", area.at, "", `Looking around ${area.label}`, (ll) => {
        const cur = useApp.getState().search.area;
        if (cur?.kind === "circle") useApp.getState().setArea({ ...cur, at: ll });
      });
    for (const [id, mk] of markers.current)
      if (!seen.has(id)) {
        mk.remove();
        markers.current.delete(id);
      }
    const first = targets.find((t) => t.at)?.at ?? (area?.kind === "circle" ? area.at : null);
    if (first && !useApp.getState().result && map.getZoom() < 9) map.flyTo({ center: first, zoom: 12, duration: ms(600) });
  }, [targets, area, ready]);

  // the spot being checked ("why not here?"): an ink ring, and in view when it came from a search
  const checkAt = check?.at;
  const checkLabel = check?.label;
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    if (!checkAt) {
      checkMarker.current?.remove();
      checkMarker.current = null;
      // the check closed: back to the answer as it was, unless the map was moved meanwhile
      const back = beforeCheck.current;
      beforeCheck.current = null;
      if (back) map.easeTo({ center: back.center, zoom: back.zoom, duration: ms(500) });
      return;
    }
    if (!checkMarker.current) {
      const node = document.createElement("div");
      node.className = "check-pin";
      node.setAttribute("role", "img");
      checkMarker.current = new maplibregl.Marker({ element: node, anchor: "center" }).setLngLat(checkAt).addTo(map);
    }
    checkMarker.current.setLngLat(checkAt);
    checkMarker.current.getElement().setAttribute("aria-label", checkLabel ? `Checking ${checkLabel}` : "The spot being checked");
    // only a new spot moves the camera (not its facts arriving): a searched one, or one out of view
    if (checkLabel || !map.getBounds().contains(checkAt)) {
      beforeCheck.current ??= { center: map.getCenter(), zoom: map.getZoom() };
      map.flyTo({ center: checkAt, zoom: Math.max(map.getZoom(), 14), duration: ms(600) });
      // a drag or a pinch after this means the person wants the map where they put it
      const mine = (e: { originalEvent?: unknown }) => {
        if (e.originalEvent) beforeCheck.current = null;
      };
      map.on("movestart", mine);
      return () => {
        map.off("movestart", mine);
      };
    }
  }, [checkAt, checkLabel, ready]);

  return <div ref={el} className="map" role="region" aria-label="Map" data-testid="map" />;
}

export default MapView;
