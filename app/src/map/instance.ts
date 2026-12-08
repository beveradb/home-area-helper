/** The map on screen, for code that is loaded later and draws on it (homes). */

import type { Map as MLMap } from "maplibre-gl";
import { useSyncExternalStore } from "react";

let current: MLMap | null = null;
const listeners = new Set<() => void>();

export function setMapInstance(map: MLMap | null): void {
  current = map;
  listeners.forEach((f) => f());
}

const subscribe = (f: () => void) => {
  listeners.add(f);
  return () => void listeners.delete(f);
};

/** The loaded map, or null before it is ready and after it has gone. */
export const useMapInstance = (): MLMap | null => useSyncExternalStore(subscribe, () => current, () => null);

/** The loaded map, outside React (scripts/capture-example.mjs frames the example's picture with it). */
export const getMapInstance = (): MLMap | null => current;
