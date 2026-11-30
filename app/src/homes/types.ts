/** What the listings service returns (listings/README.md). Only id, lat, lon, url and source are certain. */

export type Channel = "buy" | "rent";

export interface Listing {
  id: string;
  lat: number;
  lon: number;
  url: string;
  source: string;
  price?: number;
  currency?: string;
  pricePeriod?: "month";
  beds?: number;
  baths?: number;
  type?: "house" | "flat" | "townhouse" | "land" | "other";
  address?: string;
  sqft?: number;
  lotSqft?: number;
  yearBuilt?: number;
  daysOnMarket?: number;
  status?: string;
  photo?: string;
  remarks?: string;
  /** a rental building: a range of prices and bedrooms */
  units?: { minPrice?: number; maxPrice?: number; minBeds?: number; maxBeds?: number };
  extra?: Record<string, unknown>;
}

export interface Attribution {
  text: string;
  url: string;
}

export interface ListingsResponse {
  source: string;
  fetchedAt: string;
  cached: boolean;
  partial: boolean;
  incomplete: boolean;
  truncated: boolean;
  fields: string[];
  attribution: Attribution;
  listings: Listing[];
}

export interface ListingFilters {
  minPrice?: number;
  maxPrice?: number;
  minBeds?: number;
  maxBeds?: number;
}

/** Everything a lookup sends. Nothing else about the search leaves the browser. */
export interface LookupRequest {
  region: string;
  channel: Channel;
  polygon: { type: "Polygon"; coordinates: number[][][] };
  filters?: ListingFilters;
}

/** [west, south, east, north] */
export type BBox = [number, number, number, number];
