import pytest
from pydantic import ValidationError

from hah_listings.catalogue import CATALOGUE, SECTIONS, base_ids, check, upstream, validate_more
from hah_listings.geo import filters_key
from hah_listings.models import Filters, Listing, SearchRequest

SQUARE = {"type": "Polygon", "coordinates": [[[-79.95, 32.75], [-79.9, 32.75], [-79.9, 32.8], [-79.95, 32.75]]]}
KINDS = {"flag", "category", "types", "min", "max", "date", "text"}


def home(**kw):
    return Listing(id="redfin:1", lat=1, lon=2, url="https://www.redfin.com/x", source=kw.pop("source", "redfin"), **kw)


def test_every_entry_is_well_formed():
    assert len(CATALOGUE) > 40
    sections = {s for s, _ in SECTIONS}
    for e in CATALOGUE.values():
        assert e.kind in KINDS and e.section in sections and e.channels and e.sources, e.id
        if e.kind in ("types", "min", "max"):
            assert e.choices, e.id
        for source, by_channel in e.up.items():
            assert source in e.sources and set(by_channel) <= set(e.channels), e.id


@pytest.mark.parametrize(
    "more",
    [{"nope": True}, {"dogs": "yes"}, {"dogs": False}, {"student": "sometimes"}, {"garage": True},
     {"types": "house,castle"}, {"minBaths": "2"}, {"minBaths": True}, {"moveIn": "12/18/2026"}, {"keywords": "x" * 101},
     {f"k{i}": True for i in range(41)}],
)
def test_validate_more_refuses(more):
    with pytest.raises(ValueError):
        validate_more("rent", more)


def test_validate_more_accepts():
    more = {"student": "hide", "dogs": True, "types": "house,townhouse", "minBaths": 1.5, "moveIn": "2026-12-18", "keywords": "porch"}
    assert validate_more("rent", more) == more


def test_request_with_bad_more_is_a_validation_error():
    with pytest.raises(ValidationError):
        SearchRequest(region="us-tx", channel="rent", polygon=SQUARE, filters={"more": {"garage": True}})


def test_upstream_params_merge_by_name():
    params, ids = upstream("redfin", "rent", {"types": "house,townhouse", "dogs": True, "student": "hide", "pool": True})
    assert dict(params)["uipt"] == "1,3"
    assert ("dogs_allowed", "true") in params and ("has_pool", "true") in params and ("pool", "true") in params
    assert sorted(ids) == ["dogs", "pool", "types"]  # hiding students is ours to do


def test_upstream_date_and_scores():
    params, _ = upstream("redfin", "rent", {"moveIn": "2026-12-18", "walkScore": 70})
    assert ("move_in_date", "12/18/2026") in params and ("walk_score", "70-") in params


def test_base_ids_leave_out_what_we_can_check_ourselves():
    assert base_ids("redfin", "rent", {"types": "house", "dogs": True, "minBaths": 2, "student": "only"}) == ["dogs"]


def test_filters_key_counts_only_the_given_ids():
    f = Filters(maxPrice=1500, more={"student": "hide", "dogs": True})
    assert filters_key("rent", f, []) == filters_key("rent", Filters(maxPrice=1500))
    assert filters_key("rent", f, ["dogs"]) == "f2:rent|maxPrice=1500,more.dogs=true"


def test_check_rules():
    student = home(tags=["apartment", "student"])
    plain = home(tags=["house"])
    assert check("student", student, "hide") is False and check("student", plain, "hide") is True
    assert check("student", student, "only") is True and check("student", plain, "only") is False
    assert check("types", plain, "house,townhouse") is True and check("types", student, "house") is False
    assert check("types", home(), "house") is True  # no type known: kept
    assert check("minBaths", home(baths=1), 2) is False and check("minBaths", home(), 2) is True
    # a must-have passes on the listing's own word, or on the source having applied it
    assert check("dogs", home(tags=["dogs"]), True) is True
    assert check("dogs", home(tags=["ok:dogs"]), True) is True
    assert check("dogs", home(source="rentcast"), True) is False
    # an unknown value passes a check we can make ourselves, not one only the source can make
    assert check("maxHoa", home(), 100) is True
    assert check("walkScore", home(), 70) is False and check("walkScore", home(tags=["ok:walkScore"]), 70) is True
    # a hide we can't check keeps the home
    assert check("student", home(source="rentcast"), "hide") is True
    assert check("keywords", home(remarks="Big PORCH and yard"), "porch yard") is True
    assert check("keywords", home(remarks="Big porch"), "porch yard") is False


# final review fixes

def test_text_cannot_inject_parameters():
    params, ids = upstream("redfin", "buy", {"keywords": "pool&uipt=5&num_homes=5000"})
    assert params == [("ft", "pool&uipt=5&num_homes=5000")]  # one parameter; the adapter encodes its value
    assert ids == ["keywords"]


def test_keys_escape_values_and_carry_a_format_version():
    a = filters_key("buy", Filters(more={"keywords": "foo,type=flats"}), ["keywords"])
    b = filters_key("buy", Filters(type="flats", more={"keywords": "foo"}), ["keywords"])
    assert a != b
    assert filters_key("rent", Filters(), []).startswith("f2:")
    assert filters_key("rent", Filters(more={"types": "house,condo"}), ["types"]) == filters_key("rent", Filters(more={"types": "condo,house"}), ["types"])


def test_senior_for_buyers_is_redfins_to_apply():
    # Redfin's sale records don't say which homes are in 55+ communities: a cached answer without excl_ar can't stand in
    assert base_ids("redfin", "buy", {"senior": "hide"}) == ["senior"]
    assert base_ids("redfin", "rent", {"student": "only"}) == []


def test_a_type_redfin_cant_take_whole_is_not_sent_or_stamped(monkeypatch):
    from hah_listings import catalogue
    e = catalogue.CATALOGUE["types"]
    monkeypatch.setitem(e.up["redfin"], "rent", {"house": "uipt=1"})
    params, ids = upstream("redfin", "rent", {"types": "house,condo"})
    assert params == [] and ids == []


def test_a_home_of_no_listed_type_fails_a_type_filter():
    assert check("types", home(tags=["otherType"]), "house") is False


def test_rent_keywords_are_ours():
    from hah_listings.catalogue import ours
    assert ours(CATALOGUE["keywords"], "rent") and not ours(CATALOGUE["keywords"], "buy")
