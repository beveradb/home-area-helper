import pytest
from pydantic import ValidationError

from hah_listings.config import REGIONS, Settings, load_settings
from hah_listings.models import Filters, Listing, SearchRequest, SearchResponse, Units

SQUARE = {"type": "Polygon", "coordinates": [[[-79.95, 32.75], [-79.9, 32.75], [-79.9, 32.8], [-79.95, 32.75]]]}


def test_listing_omits_unknown_fields():
    listing = Listing(id="redfin:1", lat=32.79, lon=-79.93, url="https://www.redfin.com/x", source="redfin")
    assert set(listing.model_dump()) == {"id", "lat", "lon", "url", "source"}
    assert '"price"' not in listing.model_dump_json()


def test_listing_omits_unknown_nested_fields():
    listing = Listing(id="a", lat=1, lon=2, url="u", source="s", price=1200, units=Units(minPrice=1200))
    assert listing.model_dump()["units"] == {"minPrice": 1200}
    response = SearchResponse(
        source="s", fetchedAt="2026-11-30T00:00:00Z", cached=False, partial=False, incomplete=False, truncated=False,
        fields=["price", "units"], attribution={"text": "t", "url": "u"}, listings=[listing],
    )
    assert "beds" not in response.model_dump()["listings"][0]


def test_request_rejects_unknown_channel():
    with pytest.raises(ValidationError):
        SearchRequest(region="us-sc", channel="lease", polygon=SQUARE)


def test_request_defaults_to_empty_filters():
    req = SearchRequest(region="us-sc", channel="rent", polygon=SQUARE)
    assert req.filters == Filters()
    assert req.filters.model_dump() == {}


def test_filters_reject_unknown_type():
    with pytest.raises(ValidationError):
        Filters(type="castles")


def test_settings_defaults_match_the_plan():
    s = Settings()
    assert (s.cell_deg, s.max_cells, s.max_upstream_calls, s.deadline_s) == (0.05, 16, 4, 20)
    assert (s.cache_fresh_s, s.cache_stale_s) == (12 * 3600, 7 * 86400)
    assert (s.session_ttl_s, s.session_quota, s.ip_daily_quota) == (1800, 30, 120)
    assert (s.pace_s, s.pace_jitter_s) == (2.0, 0.5)
    assert (s.budget_redfin, s.budget_realtor, s.budget_rentcast_month) == (400, 200, 50)
    assert s.breaker_steps_s == (3600, 6 * 3600, 24 * 3600)
    assert (s.source_cap, s.max_vertices, s.max_body_bytes, s.log_retention_days) == (350, 2000, 64 * 1024, 14)
    assert s.cors_origins == (
        "https://homearea.info", "http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173",
    )
    assert s.db == "/data/listings.sqlite"


def test_settings_env_override(monkeypatch):
    monkeypatch.setenv("HAH_LISTINGS_CELL_DEG", "0.1")
    monkeypatch.setenv("HAH_LISTINGS_MAX_CELLS", "9")
    monkeypatch.setenv("HAH_LISTINGS_CORS_ORIGINS", "https://a.example, https://b.example")
    monkeypatch.setenv("HAH_LISTINGS_BREAKER_STEPS_S", "60,120")
    monkeypatch.setenv("HAH_LISTINGS_DEV", "1")
    monkeypatch.setenv("HAH_LISTINGS_DB", "/tmp/x.sqlite")
    s = load_settings()
    assert s.cell_deg == 0.1
    assert s.max_cells == 9
    assert s.cors_origins == ("https://a.example", "https://b.example")
    assert s.breaker_steps_s == (60, 120)
    assert s.dev is True
    assert s.db == "/tmp/x.sqlite"


def test_secrets_come_from_env_and_stay_out_of_repr(monkeypatch):
    monkeypatch.setenv("TURNSTILE_SECRET", "ts-secret-value")
    monkeypatch.setenv("SESSION_KEY", "sk-secret-value")
    monkeypatch.setenv("RENTCAST_KEY", "rc-secret-value")
    monkeypatch.setenv("NTFY_TOKEN", "nt-secret-value")
    s = load_settings()
    assert s.turnstile_secret == "ts-secret-value"
    assert s.session_key == "sk-secret-value"
    assert "secret-value" not in repr(s)


def test_blank_secret_counts_as_unset(monkeypatch):
    monkeypatch.setenv("TURNSTILE_SECRET", "  ")
    assert load_settings().turnstile_secret is None


def test_south_carolina_region():
    r = REGIONS["us-sc"]
    assert r.bbox == (-83.9, 31.6, -78.0, 35.7)
    assert r.adapters == ["redfin", "realtor", "rentcast"]
    assert r.redfin_market == "south-carolina"
    assert r.currency == "USD"


def test_north_carolina_region():
    r = REGIONS["us-nc"]
    assert r.id == "us-nc"
    assert r.bbox == (-84.9, 33.4, -75.2, 37.05)
    assert r.adapters == REGIONS["us-sc"].adapters == ["redfin", "realtor", "rentcast"]
    assert r.redfin_market == "north-carolina"
    assert r.currency == "USD"
    # the two states overlap on purpose (each reaches about 30 miles over the line): Charlotte is in both
    for region in (r, REGIONS["us-sc"]):
        w, s, e, n = region.bbox
        assert w < -80.84 < e and s < 35.23 < n



def test_texas_region():
    r = REGIONS["us-tx"]
    assert r.id == "us-tx"
    assert r.bbox == (-107.23, 25.24, -92.87, 37.06)  # the pipeline's us-tx bbox
    assert r.adapters == REGIONS["us-sc"].adapters
    assert r.redfin_market == "texas"
    assert r.currency == "USD"
    w, s, e, n = r.bbox
    assert w < -95.37 < e and s < 29.76 < n  # Houston


def test_new_york_region():
    r = REGIONS["us-ny"]
    assert r.id == "us-ny"
    assert r.bbox == (-80.41, 40.0, -71.2, 45.15)  # the pipeline's us-ny bbox
    assert r.adapters == REGIONS["us-sc"].adapters
    assert r.redfin_market == "new-york"
    w, s, e, n = r.bbox
    assert w < -73.98 < e and s < 40.75 < n  # Manhattan
    assert w < -74.07 < e and s < 40.72 < n  # Jersey City: in New York's commute shed


def test_california_region():
    r = REGIONS["us-ca"]
    assert r.bbox == (-125.1, 32.23, -113.5, 42.54)  # the pipeline's us-ca bbox
    assert r.adapters == REGIONS["us-sc"].adapters and r.redfin_market == "california"
    w, s, e, n = r.bbox
    assert w < -118.24 < e and s < 34.05 < n  # Los Angeles
    assert w < -119.81 < e and s < 39.53 < n  # Reno: in the margin


@pytest.mark.parametrize("bad", [
    {"minPrice": float("inf")}, {"maxPrice": float("nan")}, {"minPrice": -1}, {"maxPrice": 1e9 + 1},
    {"minPrice": float("-inf")}, {"minBeds": 51}, {"maxBeds": -1}, {"minBeds": 10**30},
])
def test_filter_numbers_are_bounded(bad):
    with pytest.raises(ValidationError):
        Filters(**bad)


def test_filter_numbers_at_the_bounds():
    f = Filters(minPrice=0, maxPrice=1e9, minBeds=0, maxBeds=50)
    assert f.maxPrice == 1e9 and f.maxBeds == 50
    for raw in ('{"minPrice": Infinity}', '{"maxPrice": NaN}', '{"minPrice": 1e400}', '{"minBeds": 1e400}'):
        with pytest.raises(ValidationError):
            Filters.model_validate_json(raw)


def test_new_settings_defaults():
    s = Settings()
    assert (s.listings_rate_per_min, s.listings_ip_rate_per_min, s.session_rate_per_10min) == (30, 60, 10)
    assert (s.max_concurrent_lookups, s.lookup_queue_s, s.max_bbox_cells) == (4, 5, 256)
