export const ENGINE_VERSION = "2.4.0";

export type { AreaInfo, AreaMinutes } from "./areas";
export { type DataSource, getJSON, HttpDataSource, MapDataSource } from "./data";
export { haversineM, LocalProjection, type LngLat } from "./geo";
export {
  ALL_MODES,
  type CitiesFile,
  type PricesFile,
  type CityCriterion,
  type CityTown,
  type IndicatorMeta,
  type Mode,
  type ModeMeta,
  type RegionManifest,
  type RegionsIndex,
  ROAD_MODES,
  type TransitMode,
  type WalkabilityMeta,
} from "./manifest";
export { PMTilesZoneSource } from "./pmtilesSource";
export * from "./homeFilters";
export { areaLinks, HONOURS_HOLES, MAX_PARTS, type PortalId, type PortalLink, portalLinks, type PropertyPrefs, roughLink } from "./portals";
export {
  type AreaFilters,
  type Extent,
  MAX_EXTENT_RADIUS_M,
  MAX_EXTENT_SIDE_M,
  type PointFacts,
  type Query,
  QueryEngine,
  type QueryResult,
  type TargetQuery,
  type TargetResult,
} from "./query";
export type { RoadMode } from "./roads";
export { type StationAccess, STATION_ACCESS } from "./station";
export { NoNetworkNearby } from "./surface";
export { CAT, computeTransitReach, DEFAULT_TRANSIT_TUNING, STATION_CATS, rasterizeTransit, TransitData, type TransitMeta, type TransitReach, transitSecondsAt } from "./transit";
export type { ZoneTileSource } from "./zones";
export { simplifyRing } from "./simplify";
