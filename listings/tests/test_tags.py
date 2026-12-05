import pytest

from hah_listings.tags import building_unit, key_fact_tags, room_share, sash_tags, says_house, says_not_house, whole_house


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


@pytest.mark.parametrize(
    "address",
    ["301 W 29th St Unit D-203", "2304 Barton Village Cir Apt 104", "1815 Clements Ave Apt H201", "2706 Cole St Unit 202B",
     "214 Old Manor Rd Unit BG214", "1509 W 39th St #102", "800 Comanchee Trl Unit G12"],
)
def test_building_unit(address):
    assert building_unit(address)


# a back house or a duplex half has these too, so on their own they say nothing
@pytest.mark.parametrize(
    "address", ["2404 E 11th St Unit B", "5501 Rose Hill Cir Apt C", "1106 W 22nd St #2", "2716 Sunrise St Unit 2", "1133 Denfield St", "100 Apartment Rd"]
)
def test_not_building_unit(address):
    assert not building_unit(address)


# real Redfin rentals typed "house" (Austin, Raleigh, Charleston, 2026-12-05)
@pytest.mark.parametrize(
    "text",
    ["Looking for a one bedroom that feels easy to love and easy to live in? This apartment puts you in the Plaza Saltillo area",
     "204 E 30th is home to a charming yellow apartment complex perfectly situated near UT",
     "Charming 2-bedroom, 1-bathroom condo in the heart of Rosedale", "Introducing a cozy studio condo located in the heart of Austin",
     "Charming 1-bedroom, 1-bathroom garage apartment located in Austin's Brentwood neighborhood",
     "Strategically situated, our apartments redefine city living", "Built in 2023, this MLK-183 midrise community offers",
     "This charming ground floor unit in the heart of Raleigh", "2 bedroom 1 bath apt off of Millwood Ave",
     "This unit over a garage offers a large open kitchen", "Units in a well kept fourplex"],
)
def test_says_not_house(text):
    assert says_not_house(text)


@pytest.mark.parametrize(
    "text",
    ["This property is a single-family residential home and is not an apartment, as it is incorrectly listed on Zillow.",
     "Bright, open floor plan designed for comfortable everyday living", "Charming 1-bedroom, 1-bath home with a loft",
     "On the first floor of the home you will find a spacious kitchen", "very large 1-car garage, and bonus room above the garage",
     "Cute duplex unit in great central Austin location", "Spacious 3 bedroom home with a great community pool",
     "This isn't an apartment, it's a whole house", "It isn’t a condo: no HOA, your own yard", ""],
)
def test_does_not_say_not_house(text):
    assert not says_not_house(text)


@pytest.mark.parametrize(
    "text",
    ["This charming, detached one bedroom, one bathroom cottage", "Spacious detached back house with 2 Bedrooms",
     "Newly Remodeled Corner Lot fully independent residence with no shared walls!!!", "Gorgeous Modern Stand Alone Studio",
     "Charming 1930s 2/2 cottage in Travis Heights"],
)
def test_says_house(text):
    assert says_house(text)


def test_whole_house():
    # Andrew's own Austin rental: a 500 sq ft back house whose lease says "Unit B"
    assert whole_house("2404 E 11th St Unit B", "Small back house in its own yard behind the main house")
    assert whole_house("2404 E 11th St Unit B", "")  # an unknown "Unit B" is given the benefit of the doubt
    assert whole_house("4 Ashe St Unit D", "This charming, detached one bedroom, one bathroom cottage")
    assert whole_house("4716 Harmon Ave", "Cute duplex unit in great central Austin location")  # a duplex half counts (Andrew, 2026-12-05)
    assert not whole_house("463 Navasota St", "This apartment puts you in the Plaza Saltillo area")
    assert not whole_house("301 W 29th St Unit D-203", "Welcome to The Jocey! We offer 1 bed/1 bath floorplans")
    # what the listing says beats its address
    assert not whole_house("5414 Grover Ave", "Charming 1-bedroom garage apartment with a detached feel")
    assert whole_house("1403 Barton Hills Dr #203", "One of only three exclusive detached residences in Barton Hills")
    # a detached garage says nothing about the home itself
    assert not whole_house("2304 Barton Village Cir Apt 104", "Two bedrooms with a detached garage and a yard")


def test_key_facts_and_sashes():
    facts = [{"description": "Pets welcome"}, {"description": "Laundry in unit"}, {"description": "A/C"}, {"description": "Swimming Pool"},
             {"description": "Parking"}, {"description": "Dishwasher"}, {"description": "Laundry facility"}, {"description": "Dogs welcome"}]
    assert key_fact_tags(facts) == {"dogs", "cats", "laundryInUnit", "ac", "pool", "parking", "dishwasher", "laundryOnSite"}
    assert key_fact_tags([{"description": "Cats welcome"}]) == {"cats"}
    assert key_fact_tags(None) == set()
    sashes = [{"sashTypeId": 35, "sashTypeName": "1 MONTH FREE"}, {"sashTypeId": 31}, {"sashTypeId": 7, "sashTypeName": "New"},
              {"sashTypeName": "Price Drop"}, {"sashTypeName": "", "openHouseText": "Sat 1-3"}]
    assert sash_tags(sashes) == {"deal", "tour", "priceReduced", "openHouse"}
