"""Wire models. Unknown optional fields are omitted, never null."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from .catalogue import Value, validate_more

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
    # every other filter, by its id in filters.json; checked against the channel by SearchRequest
    more: dict[str, Value] | None = None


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
    pricePeriod: Literal["month", "week"] | None = None  # "week": New Zealand and Australian rents (homes.co.nz, view.com.au)
    beds: float | None = None
    baths: float | None = None
    type: PropertyType | None = None
    address: str | None = None
    sqft: float | None = None
    m2: float | None = None  # floor area in square metres, as the source gave it (Funda); sqft is then converted from it
    lotSqft: float | None = None
    yearBuilt: int | None = None
    daysOnMarket: int | None = None
    status: str | None = None
    photo: str | None = None
    remarks: str | None = None
    units: Units | None = None
    hoa: float | None = None  # a month
    stories: float | None = None
    garage: float | None = None  # spaces
    parking: float | None = None  # spaces
    availableFrom: str | None = None  # YYYY-MM-DD
    # what the listing says it is or has, in filters.json's words ("student", "dogs", "house"), and
    # `ok:<id>` for each filter the source applied to it
    tags: list[str] | None = None
    extra: dict[str, Any] | None = None


REQUIRED_FIELDS = ("id", "lat", "lon", "url", "source")
OPTIONAL_FIELDS = tuple(n for n in Listing.model_fields if n not in REQUIRED_FIELDS)


class SearchRequest(BaseModel):
    region: str
    channel: Channel
    polygon: dict[str, Any]
    filters: Filters = Field(default_factory=Filters)

    @model_validator(mode="after")
    def _known_filters(self):
        if self.filters.more:
            validate_more(self.channel, self.filters.more)
        return self


class Attribution(BaseModel):
    text: str
    url: str


class SearchResponse(_Sparse):
    source: str
    fetchedAt: str
    cached: bool
    partial: bool  # some cells are missing and repeating the request can fetch more
    incomplete: bool  # some cells are missing, whether or not a retry could help
    truncated: bool
    fields: list[str]
    attribution: Attribution
    listings: list[Listing]
    # for each filter set, how many more homes there would be without it alone
    without: dict[str, int] | None = None
    # filters some of the area's homes couldn't be checked for, so were left out
    unchecked: list[str] | None = None
    # lookups this session may still make
    lookupsLeft: int | None = None


# Email alerts (alerts.py, app.py)

class AlertCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turnstileToken: str = Field(min_length=1, max_length=2048)
    email: str = Field(min_length=3, max_length=254)
    request: SearchRequest
    # the app's own link to the search, for "See them all on the map"
    link: str | None = Field(default=None, max_length=4000, pattern=r"^https://homearea\.info/[^\s]*$")


class AlertResend(BaseModel):
    model_config = ConfigDict(extra="forbid")
    turnstileToken: str = Field(min_length=1, max_length=2048)
    email: str = Field(min_length=3, max_length=254)


class AlertToken(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=1, max_length=100)


class AlertAct(AlertToken):
    action: Literal["confirm", "keep", "delete"]
