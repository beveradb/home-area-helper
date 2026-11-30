"""Wire models. Unknown optional fields are omitted, never null."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer

Channel = Literal["buy", "rent"]
PropertyType = Literal["house", "flat", "townhouse", "land", "other"]


# Bounds on filter numbers: anything outside is a bad request, never a server error.
MAX_PRICE = 1e9
MAX_BEDS = 50


class _Sparse(BaseModel):
    """Serialises without the fields that are None."""

    @model_serializer(mode="wrap")
    def _drop_none(self, handler):  # type: ignore[no-untyped-def]
        return {k: v for k, v in handler(self).items() if v is not None}


class Filters(_Sparse):
    model_config = ConfigDict(extra="forbid")

    minPrice: float | None = Field(default=None, ge=0, le=MAX_PRICE, allow_inf_nan=False)
    maxPrice: float | None = Field(default=None, ge=0, le=MAX_PRICE, allow_inf_nan=False)
    minBeds: int | None = Field(default=None, ge=0, le=MAX_BEDS)
    maxBeds: int | None = Field(default=None, ge=0, le=MAX_BEDS)
    type: Literal["any", "flats", "houses"] | None = None


class Units(_Sparse):
    """A rental building's range of prices and bedrooms."""

    minPrice: float | None = None
    maxPrice: float | None = None
    minBeds: float | None = None
    maxBeds: float | None = None


class Listing(_Sparse):
    id: str
    lat: float
    lon: float
    url: str
    source: str
    price: float | None = None
    currency: str | None = None
    pricePeriod: Literal["month"] | None = None
    beds: float | None = None
    baths: float | None = None
    type: PropertyType | None = None
    address: str | None = None
    sqft: float | None = None
    lotSqft: float | None = None
    yearBuilt: int | None = None
    daysOnMarket: int | None = None
    status: str | None = None
    photo: str | None = None
    remarks: str | None = None
    units: Units | None = None
    extra: dict[str, Any] | None = None


REQUIRED_FIELDS = ("id", "lat", "lon", "url", "source")
OPTIONAL_FIELDS = tuple(n for n in Listing.model_fields if n not in REQUIRED_FIELDS)


class SearchRequest(BaseModel):
    region: str
    channel: Channel
    polygon: dict[str, Any]
    filters: Filters = Field(default_factory=Filters)


class Attribution(BaseModel):
    text: str
    url: str


class SearchResponse(BaseModel):
    source: str
    fetchedAt: str
    cached: bool
    partial: bool  # some cells are missing and repeating the request can fetch more
    incomplete: bool  # some cells are missing, whether or not a retry could help
    truncated: bool
    fields: list[str]
    attribution: Attribution
    listings: list[Listing]
