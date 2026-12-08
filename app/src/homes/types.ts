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
  /** how a rent is quoted: by the month, or by the week (New Zealand) */
  pricePeriod?: "month" | "week";
  beds?: number;
  baths?: number;
  type?: "house" | "flat" | "townhouse" | "land" | "other";
  address?: string;
  sqft?: number;
  /** floor area in square metres, where the source gives it (Funda); preferred over the converted `sqft` */
  m2?: number;
  lotSqft?: number;
  yearBuilt?: number;
  daysOnMarket?: number;
  status?: string;
  photo?: string;
  remarks?: string;
  /** a rental building: a range of prices and bedrooms */
  units?: { minPrice?: number; maxPrice?: number; minBeds?: number; maxBeds?: number };
  hoa?: number;
  stories?: number;
  garage?: number;
  parking?: number;
  /** YYYY-MM-DD */
  availableFrom?: string;
  /** what the listing says it is or has, in filters.json's words; `ok:<id>` where its source applied a filter */
  tags?: string[];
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
  /** for each filter, how many more homes there would be without it alone */
  without?: Record<string, number>;
  /** filters some homes couldn't be checked for, so were left out */
  unchecked?: string[];
  /** lookups this visit may still make */
  lookupsLeft?: number;
}

export interface ListingFilters {
  minPrice?: number;
  maxPrice?: number;
  minBeds?: number;
  maxBeds?: number;
  /** filters.json filters by id */
  more?: Record<string, boolean | string | number>;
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
