"""Ontario: the first Canadian province (2026-12-08). What provinces share, and the decisions
behind it for the owner to check: ``ca_province.py``; the neighbourhood measure: ``zones/ca.py``.

Ontario's own:

- **The box** is the province's dissemination areas (-95.15 to -74.34, 41.68 to 56.86) and about
  30 km more, so Gatineau and Detroit are on the map. Nothing beyond the province's own extract
  is built: roads, places and addresses stop at the border, and the basemap is cut to the
  province's outline. Ottawa's commuters from Gatineau and Windsor's from Detroit aren't served yet.
- **Feeds across the border:** Gatineau's (STO, Transcollines) and Orléans Express come into
  Ottawa and stay; Montréal's and the Laurentians' meet the box's corner but never enter Ontario,
  so they are left out. Guelph Transit is missing: the catalogue marks its feed inactive, and
  its own file dates from January 2026.
- **Held out of the address index** for the search answer key: the City of Peterborough (26,855
  address points) and the Township of Chatsworth in Grey County (2,837).
- **Places:** Ontario is OpenStreetMap's level 4 (``name=Ontario``, the home area), counties,
  regions and single-tier cities level 6 (Toronto, Ottawa, Guelph), municipalities level 8
  (Mississauga; and Toronto's former ones, Scarborough, North York, Etobicoke). The level-6 area
  is shown after a place (``show_level=6`` in ``ca_province.py``): a Toronto neighbourhood reads
  "The Annex, Toronto", as US states show the county; "ON" and "Ontario" typed after a place are
  dropped as the region's own names.
- **Burlington Transit** has no buses in this build: its catalogued feed starts on 2027-01-10.
"""

from __future__ import annotations

from .ca_province import province

# the province's dissemination areas, and about 30 km (0.27° north-south, 0.4° east-west)
BBOX = [-95.55, 41.4, -73.95, 57.15]
HOLD_OUT = frozenset({"Peterborough (CY)", "Chatsworth (TP)"})
#: catalogued inside the box, but wholly in Quebec and nowhere near an Ontario stop
QUEBEC_ONLY = ("Exo", "Société de transport de Montréal", "Mont-Tremblant", "Laurentides", "Montcalm", "Haut-Saint-Laurent",
               "Rouyn-Noranda")

COUNTRY = province(
    "on", "Ontario",
    bbox=BBOX,
    # the south, where nine in ten Ontarians live: Windsor to Ottawa, north to Sudbury
    default_view={"center": [-79.8, 44.6], "zoom": 5.6},
    osm="north-america/canada/ontario",
    hold_out=HOLD_OUT,
    names=("Ont.",),
    skip_feeds=QUEBEC_ONLY,
    # cut to the province's outline, in two files by zoom: to z12 304 MB, z13 268 MB (dry runs,
    # 2026-12-08; one file may be 500 MB). To z13 in one file is 573 MB; the box alone 1.3 GB.
    basemap_bands=(13,),
)
REGION = COUNTRY.region
build_zones, build_roads, build_walkability, build_geocode, build_basemap, build_transit, build_manifest = COUNTRY.steps()
