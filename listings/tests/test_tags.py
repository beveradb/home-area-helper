import pytest

from hah_listings.tags import has_unit, key_fact_tags, room_share, sash_tags


@pytest.mark.parametrize(
    "text",
    ["This is a room for rent in a shared home with roommates", "PLEASE NOTE: THESE APARTMENTS RENT BY THE BED.",
     "Private rooms available in a spacious 4 bed condo", "Rooms for rent near campus", "Per-bed pricing, individual leases",
     "Join our co-living community", "Find more available rooms for rent at Alcove Rooms"],
)
def test_room_share_phrases(text):
    assert room_share(text)


@pytest.mark.parametrize(
    "text",
    ["3 bedrooms for rent in a quiet street", "Spacious living room and dining room", "Perfect for a small family or roommates!"
     " Nice size 2 bedroom", "Bedroom for rent? No: the whole 4 bed house", ""],
)
def test_not_room_share(text):
    assert not room_share(text)


@pytest.mark.parametrize("address", ["5501 Rose Hill Cir Apt C", "1309 Southport Dr Unit D", "1106 W 22nd St #2", "2304 Barton Village Cir Apt 104", "3201 Burleson Rd Ste 3"])
def test_has_unit(address):
    assert has_unit(address)


@pytest.mark.parametrize("address", ["1133 Denfield St", "5007 Heflin Ln", "100 Apartment Rd", "12 Unity Way"])
def test_no_unit(address):
    assert not has_unit(address)


def test_key_facts_and_sashes():
    facts = [{"description": "Pets welcome"}, {"description": "Laundry in unit"}, {"description": "A/C"}, {"description": "Swimming Pool"},
             {"description": "Parking"}, {"description": "Dishwasher"}, {"description": "Laundry facility"}, {"description": "Dogs welcome"}]
    assert key_fact_tags(facts) == {"dogs", "cats", "laundryInUnit", "ac", "pool", "parking", "dishwasher", "laundryOnSite"}
    assert key_fact_tags([{"description": "Cats welcome"}]) == {"cats"}
    assert key_fact_tags(None) == set()
    sashes = [{"sashTypeId": 35, "sashTypeName": "1 MONTH FREE"}, {"sashTypeId": 31}, {"sashTypeId": 7, "sashTypeName": "New"},
              {"sashTypeName": "Price Drop"}, {"sashTypeName": "", "openHouseText": "Sat 1-3"}]
    assert sash_tags(sashes) == {"deal", "tour", "priceReduced", "openHouse"}
