# OpenAddresses sources behind the US states' address points

Generated on 2026-12-08 from OpenAddresses' source definitions (`github.com/openaddresses/openaddresses`,
`sources/us/<st>/*.json`) and its list of processed outputs (`batch.openaddresses.io/api/data`), for the
states scaffolded by `pipeline/scripts/make_us_state.py`. The publisher is each row's own; the terms
are what OpenAddresses records, not read again on the publisher's page. Andrew's rule (2026-12-05) is
to use every publicly reachable address source whatever its licence, recording its terms and crediting
it: this file is that record. The app credits them as "<State>'s state, county and city registers, via
OpenAddresses". California's sources are in `DATA-SOURCES.md`.

## Arizona (`us-az`)

16 sources, 6,521,819 points after repeats; held out of the index: Coconino, Graham (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| statewide (state) | https://azgeo-open-data-agic.hub.arcgis.com/datasets/azgeo::address-point-ng911-downloadable-dataset/about | not stated | 2026-10-30 |
| city_of_flagstaff (city) | https://gis.flagstaffaz.gov/portal/home/item.html?id=85db623f177b40e3af0f23a713a9b779 | not stated | 2026-10-30 |
| city_of_gilbert (city) | https://maps.gilbertaz.gov/arcgis/rest/services/GilbertAssetBase/MapServer/2 | not stated | 2026-10-30 |
| city_of_glendale (city) | https://gis.glendaleaz.com/gis/ | not stated | 2026-10-23 |
| city_of_mesa (city) | https://services2.arcgis.com/1gVyYKfYgW5Nxb1V/arcgis/rest/services/Address/FeatureServer/0 | not stated | 2026-10-30 |
| city_of_scottsdale (city) | https://maps.scottsdaleaz.gov/arcgis/rest/services/Address_Search_Test/MapServer/0 | not stated | 2026-10-30 |
| cochise (county) | https://services6.arcgis.com/Yxem0VOcqSy8T6TE/ArcGIS/rest/services/Dev_Adds_Proc/FeatureServer/0 | not stated | 2026-10-30 |
| coconino (county) | https://services1.arcgis.com/Rlvx5g8pKeK13apH/ArcGIS/rest/services/Coconino_County_Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| gila (county) | https://services.arcgis.com/C34zQ7veRS0V1t04/arcgis/rest/services/Parcels/FeatureServer/3 | not stated | 2026-10-30 |
| maricopa (county) | https://data-maricopa.opendata.arcgis.com/datasets/Maricopa::maricopa-county-address-points-all/about | not stated | 2026-10-30 |
| mohave (county) | https://az-mohave.opendata.arcgis.com/datasets/mohave-county-ng-911-site-address-points/explore | not stated | 2026-10-30 |
| pima (county) | https://gisopendata.pima.gov/datasets/PimaMaps::pima-county-official-address-points/about | not stated | 2026-10-30 |
| pinal (county) | https://gis.pinal.gov/mapping/rest/services/SiteAddressPoint/MapServer/0 | not stated | 2026-10-30 |
| santa_cruz (county) | https://mapservices.santacruzcountyaz.gov/wagis01/rest/services/Buildings/AddressPoints/MapServer/0 | not stated | 2026-10-30 |
| yavapai (county) | https://services1.arcgis.com/BajuNXbtZNiBKFkx/arcgis/rest/services/Address_Points_for_Yavapai_County/FeatureSe | not stated | 2026-10-30 |
| yuma (county) | https://geo-viewer.yumacountyaz.gov/Html5Viewer/index.html?viewer=YumaCountyPublicApplication | not stated | 2026-10-30 |

## Florida (`us-fl`)

79 sources, 24,021,604 points after repeats; held out of the index: Monroe, Osceola (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| _loveland (state) |  | not stated | 2022-11-11 |
| alachua (county) | https://services1.arcgis.com/MiBZ4u97DWldovjI/ArcGIS/rest/services/AddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| baker (county) | https://services6.arcgis.com/HSWu3dhzHf7nZfIa/ArcGIS/rest/services/911_Addresses_Website2/FeatureServer/0 | not stated | 2026-10-30 |
| bay (county) | https://gis.baycountyfl.gov/bayview/ | not stated | 2026-10-30 |
| bradford (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| brevard (county) | https://www.bcpao.us/PublicData.aspx | not stated | 2026-10-23 |
| broward (county) | https://geohub-bcgis.opendata.arcgis.com/datasets/40a2da92e1fc48a3a86984be0238764f_0/about | not stated | 2026-10-23 |
| calhoun (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| charlotte (county) | https://www.charlottecountyfl.gov/services/gis/Pages/Shapefile-Gallery.aspx | not stated | 2026-10-30 |
| citrus (county) | https://gis.citrusbocc.com/data-downloads.html | not stated | 2026-10-30 |
| city_of_cape_coral (city) | https://capecoral-capegis.opendata.arcgis.com/datasets/CapeGIS::addresses/about | not stated | 2026-10-30 |
| city_of_fort_lauderdale (city) | https://gis.fortlauderdale.gov/arcgis/rest/services/PropertyReporter/Interactive/MapServer/0 | not stated | 2026-10-30 |
| city_of_gainesville (city) | https://www.arcgis.com/home/item.html?id=ddeb7cbc6aa44e7ca277000dbb3c6b84 | not stated | 2026-10-30 |
| city_of_key_biscayne (city) | https://vkb.maps.arcgis.com/home/item.html?id=c8f5de9111dc4fd1af22e6ba1efa4064 | credit "Village of Key Biscayne" | 2026-10-30 |
| city_of_lakeland (city) | https://geohub-lakelandflorida.opendata.arcgis.com/ | credit "City of Lakeland, Florida GIS Division" | 2026-10-30 |
| city_of_miami (city) | https://gis.miami.gov/miamizoning/index.html | Creative Commons Attribution 4.0 International License; https://datahub-miamigis.opendata.arcgis.com/datasets/f12e4de69f2a474a8c29c8e8664f75c2; credit "City of Miami, Department of Innovation and Technology, GIS Team" | 2026-10-30 |
| city_of_west_palm_beach (city) | https://www.arcgis.com/home/item.html?id=62ae1236c4f2481cbe23968627cd3fc0 | credit "City of West Palm Beach" | 2026-10-30 |
| clay (county) | https://ccpao.com/certified-data/ | not stated | 2026-10-30 |
| collier (county) | https://services2.arcgis.com/SlIq32SqARUHIhSx/arcgis/rest/services/Site_Address_Points_b/FeatureServer/3 | not stated | 2026-10-30 |
| columbia (county) | https://gis.columbiacountyfla.com/hosting/rest/services/Addresses/FeatureServer/1 | not stated | 2026-10-30 |
| desoto (county) | https://skyview.hornershifrin.com/DesotoCoFL/ | not stated | 2026-10-30 |
| dixie (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| duval (county) | https://maps.coj.net/coj/rest/services/ERAT/EratDashboard_3000/MapServer/41 | not stated | 2026-10-23 |
| escambia (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| flagler (county) | https://data-fcmaps.opendata.arcgis.com/datasets/FCMAPS::flagler-county-address-points/about | not stated | 2026-10-30 |
| franklin (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| gadsden (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| gilchrist (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| glades (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| gulf (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| hamilton (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| hardee (county) | https://gis.hardeecounty.net/arcgis/rest/services/Addressing/MapServer/3 | not stated | 2026-10-30 |
| hendry (county) | https://gis.hendryfla.net/datasets/a84275b4f69d468a883d4715c98c29bc/about | not stated | 2026-10-30 |
| hernando (county) | https://services2.arcgis.com/x5zvhhxfUuRDntRe/arcgis/rest/services/Basemap_PublicMapGallery/FeatureServer/1 | not stated | 2026-10-30 |
| highlands (county) | https://hcbcc.maps.arcgis.com/home/item.html?id=f20fc360487d4b73a55bf5930a988c53 | not stated | 2026-10-30 |
| hillsborough (county) | https://gis2017-01-10t133755357z-hillsborough.opendata.arcgis.com/datasets/hillsborough::site-address-points/a | CC BY 4.0; https://creativecommons.org/licenses/by/4.0/; credit "Hillsborough County" | 2026-10-30 |
| holmes (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| indian_river (county) | https://gisportal.ircgov.com/server3/rest/services/Addressing/IRC_Address_Points_woLabels_MS/MapServer/0 | not stated | 2026-10-30 |
| jackson (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| jefferson (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| lafayette (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| lake (county) | https://gis.lakecountyfl.gov/gisweb/ | Public Domain | 2026-11-09 |
| lee (county) | https://maps.leegov.com/datasets/ng911-address-points-file-geodatabase/about | Indemnification; https://www.leegov.com/gis/data/gis-data | 2026-10-23 |
| leon (county) | https://geodata-tlcgis.opendata.arcgis.com/datasets/tlcgis::site-address-points-tallahassee-leon-county/about | not stated | 2026-10-30 |
| levy (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| liberty (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| madison (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| manatee (county) | https://public-manateegis.opendata.arcgis.com/datasets/manateegis::address-points-1/about | CC BY 4.0; https://creativecommons.org/licenses/by/4.0/; credit "Manatee County" | 2026-10-30 |
| marion (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| martin (county) | https://geoweb.martin.fl.us/arcgis/rest/services/geocoding/address_points/MapServer/0 | not stated | 2026-10-30 |
| miami-dade (county) | https://gis-mdc.opendata.arcgis.com/datasets/MDC::address-1/about | CC0 1.0; https://gis-mdc.opendata.arcgis.com/pages/open-data-policy | 2026-10-23 |
| miami2 (county) |  | not stated | 2022-11-11 |
| monroe (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| nassau (county) | https://maps.ncpafl.com/ncflpa_arcgis/rest/services/nassau/TaxMap4_CitrixV2/MapServer/231 | not stated | 2026-10-30 |
| okaloosa (county) | https://myokaloosa.com/gis_data | not stated | 2026-10-30 |
| okeechobee (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| orange (county) | https://ocgis-datahub-ocfl.hub.arcgis.com/datasets/ocfl::address-point/about | Public Domain | 2026-10-30 |
| orange_county (county) |  | not stated | 2021-04-23 |
| osceola (county) | https://gis.osceola.org/hosting/rest/services/Address_Points/FeatureServer/0 | not stated | 2026-10-30 |
| palm_beach (county) | https://opendata2-pbcgov.opendata.arcgis.com/datasets/situs-addresses/about | Public Domain | 2026-10-23 |
| palm_beach_county (county) |  | not stated | 2022-03-25 |
| pasco (county) | https://services6.arcgis.com/Mo4MddfRHpFwT7UF/ArcGIS/rest/services/PascoMapper_Addresses/FeatureServer/16 | not stated | 2026-10-30 |
| pinellas (county) | https://new-pinellas-egis.opendata.arcgis.com/maps/site-address-points-911/about | Indemnification | 2026-10-30 |
| polk (county) | https://gis.polk-county.net/hosting/rest/services/Accela/APO_Layer_Map/MapServer/6 | not stated | 2026-10-23 |
| putnam (county) | https://services1.arcgis.com/YZc1OyqL6jbIOeOv/ArcGIS/rest/services/Address_Points_from_Pro/FeatureServer/1 | not stated | 2026-10-30 |
| santa_rosa (county) | https://data1-santarosagis.opendata.arcgis.com/datasets/structures | not stated | 2026-10-30 |
| sarasota (county) | https://data-sarco.opendata.arcgis.com/datasets/sarco::addresspoint/about | Public Domain | 2026-10-30 |
| seminole (county) | https://www.seminolecountyfl.gov/departments-services/information-services/gis-geographic-information-systems/ | Indemnification | 2026-10-30 |
| st-johns (county) | https://data-sjcfl.hub.arcgis.com/datasets/5c6b300e4fda4964ac0694f7a266be08_0/about | not stated | 2026-10-30 |
| st-lucie (county) | https://data-slc.opendata.arcgis.com/datasets/slc::addressmaster/about | not stated | 2026-10-30 |
| statewide2 (state) |  | not stated | 2022-11-11 |
| sumter (county) | https://sumtercountyfl.gov/105/GIS | https://www.arcgis.com/apps/webappviewer/index.html?id=0f1f020d62c242bcaeb8689876d99881 | 2026-10-30 |
| suwannee (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| taylor (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| union (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| volusia (county) | https://opendata-volusiacountyfl.hub.arcgis.com/datasets/VolusiaCountyFL::address-situs/about | Public Domain | 2026-10-30 |
| wakulla (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |
| walton (county) | https://www.co.walton.fl.us/910/GIS-Data | Indemnification; https://www.co.walton.fl.us/index.aspx?nid=926 | 2026-10-30 |
| washington (county) | https://pointmatch.floridarevenue.com/General/AddressFiles.aspx | not stated | 2026-12-07 |

## Georgia (`us-ga`)

129 sources, 4,453,283 points after repeats; held out of the index: Berrien, Coweta (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| appling (county) | https://data.openaddresses.io/cache/us-ga-appling_county.csv | not stated | 2026-10-30 |
| atkinson (county) | https://www.sgrcmaps.com/alma/rest/services/Atkinson/Addresses/MapServer/0 | not stated | 2026-10-30 |
| bacon (county) | https://data.openaddresses.io/cache/us-ga-bacon_county.csv | not stated | 2026-10-30 |
| baldwin (county) | https://baldwinboc.maps.arcgis.com/home/item.html?id=9fdd66c723154fb9ba6dddc75f86f1e1 | not stated | 2026-10-30 |
| barrow (county) | https://services5.arcgis.com/OVFGXfRTCVcPwl55/ArcGIS/rest/services/Address_Pts_Database/FeatureServer/0 | not stated | 2026-10-30 |
| bartow (county) | https://services.arcgis.com/0tQ9yX5b2VG5RHei/ArcGIS/rest/services/Elections/FeatureServer/6 | not stated | 2026-10-30 |
| ben_hill (county) | https://www.sgrcmaps.com/alma/rest/services/BenHill/Property/MapServer/0 | not stated | 2026-10-30 |
| berrien (county) | https://www.sgrcmaps.com/arcgis/rest/services/Berrien/AddressLocations/MapServer/0 | not stated | 2026-10-30 |
| bibb (county) | https://macon-bibb-county-open-data-maconbibb.hub.arcgis.com/ | not stated | 2026-10-30 |
| bibb2 (county) | https://www.maconinsights.com/datasets/c084e860b70e48aba679bcfaa9f12557_0 | not stated | 2026-10-30 |
| bleckley (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/ArcGIS/rest/services/Bleckley_Parcels/FeatureServer/0 | not stated | 2025-02-28 |
| brantley (county) | https://data.openaddresses.io/cache/us-ga-brantley_county.csv | not stated | 2026-10-30 |
| brooks (county) | https://www.sgrcmaps.com/alma/rest/services/Brooks/RoadAddresses/MapServer/0 | not stated | 2026-10-30 |
| bryan (county) | https://bryangis.bryan-county.org/arcgis/rest/services/AddressPoints/MapServer/0 | not stated | 2026-10-30 |
| bulloch (county) | https://services6.arcgis.com/XxfLDid4CNOqpdhy/ArcGIS/rest/services/CountyAddresses07032024/FeatureServer/0 | not stated | 2026-10-30 |
| burke (county) | https://services1.arcgis.com/YwCV9A7cLN6cgxhP/ArcGIS/rest/services/Parcel_Regions_w_WinGAP_2026_05_20/FeatureS | credit "Burke County, GA" | 2022-11-11 |
| calhoun (county) | https://data.openaddresses.io/cache/us-ga-calhoun_county.csv | not stated | 2026-10-30 |
| camden (county) | https://www.camdencountyga.gov/1323/GIS | credit "Camden County Board of Commissioners" | 2026-10-30 |
| candler (county) | https://data.openaddresses.io/cache/us-ga-candler_county.csv | not stated | 2026-10-30 |
| carroll (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/ArcGIS/rest/services/Carroll_Parcels_20240923_ExportFeatures/Feat | not stated | 2026-09-11 |
| charlton (county) | https://services2.arcgis.com/PYn6bWCjT6bhw1z3/ArcGIS/rest/services/Charlton_GA_Parcel/FeatureServer/0 | not stated | 2026-10-30 |
| chatham (county) | https://sagis.maps.arcgis.com/home/item.html?id=39ed82b0b60a44e5a0d14ab9f48373b5 | credit "SAGIS" | 2026-10-30 |
| chattahoochee (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/ArcGIS/rest/services/Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| chattooga (county) | https://services2.arcgis.com/PYn6bWCjT6bhw1z3/arcgis/rest/services/chattooga_parcels_located/FeatureServer/0 | not stated | 2026-10-30 |
| cherokee (county) | https://services6.arcgis.com/dpaY3zboICQILFY5/arcgis/rest/services/Addresses_and_Businesses_Tables_and_Attachm | not stated | 2026-10-30 |
| city_of_alma (city) | https://www.sgrcmaps.com/arcgis/rest/services/Alma/PropertyInformation/MapServer/0 | not stated | 2026-10-30 |
| city_of_alpharetta (city) | https://alphagis.alpharetta.ga.us/arcgis/rest/services/OpenData/AddressPoints_OD/FeatureServer/0 | not stated | 2026-10-30 |
| city_of_athens (city) | https://www.arcgis.com/home/item.html?id=63ac622f811944588fb87371542e2979 | https://creativecommons.org/licenses/by/4.0/; credit "Athens-Clarke County Unified Government" | 2026-10-30 |
| city_of_atlanta (city) | https://dpcd-coaplangis.opendata.arcgis.com/maps/0a5785b3466a46c7a256f7fa9d628afd/about | not stated | 2026-10-30 |
| city_of_brookhaven (city) | https://data-brookhavenga.opendata.arcgis.com/ | credit "City of Brookhaven" | 2026-10-30 |
| city_of_johns_creek (city) | https://hub.arcgis.com/datasets/JohnsCreekGA::address-points/about | CC BY 4.0; https://creativecommons.org/licenses/by/4.0/; credit "City of Johns Creek, GA" | 2026-10-30 |
| city_of_marietta (city) | https://secure.mariettaga.gov/server/rest/services/HubContent/AGOL_OpenData/MapServer/11 | not stated | 2026-10-30 |
| city_of_roswell (city) | https://gisweb.ci.roswell.ga.us/arcgis/rest/services/ArcGISHub/ArcGIS_Hub_REST_Services/MapServer/0 | not stated | 2026-10-30 |
| city_of_sandy_springs (city) | https://gisdata.fultoncountyga.gov/datasets/COSS::address-points-sandy-springs/about | CC BY 4.0; https://creativecommons.org/licenses/by/4.0/; credit "City of Sandy Springs, Georgia" | 2026-10-30 |
| city_of_savannah (city) |  | not stated | 2022-11-11 |
| clarke (county) | https://data-athensclarke.opendata.arcgis.com/datasets/AthensClarke::acc-address-point/about | CC BY 4.0; https://creativecommons.org/licenses/by/4.0; credit "Athens-Clarke County GIS" | 2026-10-30 |
| clayton (county) | https://www.claytoncountyga.gov/departments/community-development/geographic-information-system.aspx | not stated | 2026-10-30 |
| clinch (county) | https://data.openaddresses.io/cache/us-ga-clinch_county.csv | not stated | 2026-10-30 |
| cobb (county) | https://www.cobbcounty.gov/information-technology-services/cobb-county-gis | not stated | 2026-10-30 |
| coffee (county) | https://www.sgrcmaps.com/alma/rest/services/Coffee/CoffeeMainLayers/MapServer/0 | not stated | 2026-10-30 |
| colquitt (county) | https://data.openaddresses.io/cache/us-ga-colquitt_county.csv | not stated | 2026-10-30 |
| columbia (county) | https://maps.columbiacountyga.gov/ | credit "Columbia County GIS" | 2026-10-30 |
| cook (county) | https://www.sgrcmaps.com/alma/rest/services/Cook/Cook_Addresses/MapServer/0 | not stated | 2026-10-30 |
| coweta (county) | https://coweta-county-gis-cowetamaps.hub.arcgis.com/ | credit "Coweta County GIS" | 2026-10-30 |
| crisp (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/ArcGIS/rest/services/PSAP_Crisp_Dooly_WFL1/FeatureServer/0 | not stated | 2026-10-30 |
| dawson (county) | https://services7.arcgis.com/Ptz860OPLeIY55cX/arcgis/rest/services/Energov_Layers_Update2021/FeatureServer/0 | not stated | 2026-10-30 |
| decatur (county) | https://services3.arcgis.com/aYlIod9kh71mtnDG/ArcGIS/rest/services/E911_ADDRESSES/FeatureServer/0 | not stated | 2026-10-30 |
| dekalb (county) | https://dekalbinsights-dekalbgis.opendata.arcgis.com/datasets/DeKalbGIS::address-6/about | CC BY 4.0; https://creativecommons.org/licenses/by/4.0/; credit "DeKalb County" | 2026-10-30 |
| dooly (county) | https://data.openaddresses.io/cache/us-ga-dooly_county.csv | not stated | 2026-10-30 |
| dougherty (county) | https://services6.arcgis.com/VKHi8CC6pMIyYUIs/ArcGIS/rest/services/Address_Point_Master_File_View_Layer/Featur | not stated | 2026-10-30 |
| douglas (county) | https://maps.douglascountyga.gov/arcgis/rest/services/MapLayers/MapServer/59 | not stated | 2026-10-30 |
| early (county) | https://data.openaddresses.io/cache/us-ga-early_county.csv | not stated | 2026-10-30 |
| echols (county) | https://data.openaddresses.io/cache/us-ga-echols_county.csv | not stated | 2026-10-30 |
| effingham (county) | https://services.arcgis.com/9scQWTgPOi3GxJRr/arcgis/rest/services/Address_Points/FeatureServer/0 | not stated | 2026-10-30 |
| emanuel (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/arcgis/rest/services/Emanuel_Web_Map/FeatureServer/0 | not stated | 2025-02-28 |
| evans (county) | https://services6.arcgis.com/vgwS5Le2XfU2EPjI/arcgis/rest/services/Evans_911_Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| fannin (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/ArcGIS/rest/services/Fannin_Webmap/FeatureServer/0 | not stated | 2025-02-28 |
| fayette (county) | https://fayettecounty.maps.arcgis.com/home/item.html?id=857591f697524dd1b00cfbef7d00a8e2 | not stated | 2026-10-30 |
| floyd (county) | https://www.romefloyd.com/departments/gis | not stated | 2026-10-30 |
| forsyth (county) | https://geo-forsythcoga.opendata.arcgis.com/datasets/forsythcoga::site-addresses/about | not stated | 2026-10-30 |
| fulton (county) | https://gisdata.fultoncountyga.gov/datasets/fulcogis::address-points-1/about | Indemnification | 2026-10-23 |
| glascock (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/arcgis/rest/services/Glascock_Web_Map_2026_WFL1/FeatureServer/1 | not stated | 2026-10-30 |
| glynn (county) | https://webadaptor.glynncounty-ga.gov/webadaptor/rest/services/Addresses/Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| gordon (city) | https://gis.cityofcalhoun-ga.com/arcgis/rest/services/buildings_public/MapServer/0 | not stated | 2026-10-30 |
| gordon (county) | https://gis.cityofcalhoun-ga.com/arcgis/rest/services/buildings_public/MapServer/0 | not stated | 2022-03-25 |
| grady (county) | https://services7.arcgis.com/Pf7RRv4QttHB3VbR/arcgis/rest/services/Grady_Site_Addresses_Public/FeatureServer/0 | not stated | 2026-10-30 |
| gwinnett (county) | https://gcgis-gwinnettcountyga.hub.arcgis.com/ | not stated | 2026-10-30 |
| habersham (county) | https://arcgis4.roktech.net/arcgis/rest/services/habersham/habersham_rokmaps/MapServer/1 | not stated | 2026-08-28 |
| hall (county) | https://hallgis.hallcounty.org/arcgis/rest/services/Accela_APO/MapServer/0 | not stated | 2026-10-30 |
| harris (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/arcgis/rest/services/Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| heard (county) | https://data.openaddresses.io/cache/us-ga-heard_county.csv | not stated | 2026-10-30 |
| henry (county) | https://arcgis.co.henry.ga.us/server/rest/services/Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| houston (county) | https://data.openaddresses.io/cache/us-ga-houston_county.csv | not stated | 2026-10-30 |
| irwin (county) | https://www.sgrcmaps.com/alma/rest/services/Irwin/Addresses/MapServer/0 | not stated | 2026-10-30 |
| jackson (county) | https://services8.arcgis.com/bcbi4lYRFOsss0F5/ArcGIS/rest/services/jackson_baselayers/FeatureServer/0 | not stated | 2026-10-30 |
| jefferson (county) | https://data.openaddresses.io/cache/us-ga-jefferson_county.csv | not stated | 2026-10-30 |
| johnson (county) | https://data.openaddresses.io/cache/us-ga-johnson_county.csv | not stated | 2026-10-30 |
| jones (county) | https://data.openaddresses.io/cache/us-ga-jones_county.csv | not stated | 2026-10-30 |
| lamar (county) | https://services2.arcgis.com/EN0aHtzWcUlVk3ny/arcgis/rest/services/Map1/FeatureServer/37 | not stated | 2025-05-09 |
| lanier (county) | https://www.sgrcmaps.com/alma/rest/services/Lanier/Addresses/MapServer/0 | not stated | 2026-10-30 |
| laurens (county) | https://services8.arcgis.com/XxLBcrikqFM0vkoy/ArcGIS/rest/services/Address/FeatureServer/0 | not stated | 2026-10-30 |
| lee (county) | https://services7.arcgis.com/xWHrkwYCAX9v0Owj/ArcGIS/rest/services/AddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| liberty (county) | https://portal.segrass.org/crcarcgis/rest/services/Liberty/Address/FeatureServer/1 | not stated | 2026-10-30 |
| long (county) | https://portal.segrass.org/crcarcgis/rest/services/Long/Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| lowndes (county) | https://services3.arcgis.com/fYt1jp3hqamxgSvI/ArcGIS/rest/services/Address_Public/FeatureServer/5 | not stated | 2026-10-30 |
| macon (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/ArcGIS/rest/services/AddressesE911/FeatureServer/0 | not stated | 2026-10-30 |
| marion (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/arcgis/rest/services/MarionAddresses/FeatureServer/0 | not stated | 2026-10-30 |
| mcduffie (county) | https://gis.thomson-mcduffie.net/portal/sharing/servers/e75fa80580074db48b7b3e468993d96b/rest/services/Public/ | not stated | 2026-10-30 |
| mcintosh (county) | https://portal.segrass.org/crcarcgis/rest/services/McIntosh/Addresses/MapServer/0 | not stated | 2026-10-30 |
| meriwether (county) | https://services9.arcgis.com/Xv8vRekQ4FVHSSIe/arcgis/rest/services/MeriwetherParcels/FeatureServer/0 | not stated | 2026-10-30 |
| miller (county) | https://data.openaddresses.io/cache/us-ga-miller_county.csv | not stated | 2026-10-30 |
| mitchell (county) | https://data.openaddresses.io/cache/us-ga-mitchell_county.csv | not stated | 2026-10-30 |
| monroe (county) | https://www.mgrcmaps.org/arcgis/rest/services/MonroeCounty/TaxParcelQuery/MapServer/0 | not stated | 2024-04-05 |
| montgomery (county) | https://services5.arcgis.com/HHvUPZ2XuLOAJxjR/arcgis/rest/services/MontgomeryToombsBoundary/FeatureServer/15 | not stated | 2026-10-30 |
| morgan (county) | https://services9.arcgis.com/mr2xH531NAL4tt7e/ArcGIS/rest/services/Parcels_Wingap/FeatureServer/0 | not stated | 2026-10-30 |
| muscogee (county) | https://ccg.maps.arcgis.com/home/item.html?id=d7d30b0d9e7b4be1a0b085a7cdf0cca1 | not stated | 2026-10-30 |
| newton (county) | https://services.arcgis.com/mq0BGE5kHpm8mHFz/arcgis/rest/services/Site_Structure_Address_Point/FeatureServer/0 | not stated | 2026-10-30 |
| oconee (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/arcgis/rest/services/Greater_Athens_All_WFL1/FeatureServer/3 | not stated | 2026-10-30 |
| oglethrope (county) | https://services1.arcgis.com/IX9GvidKl201KteW/ArcGIS/rest/services/The_Official_Zoning_Map_of_Oglethorpe_Count | not stated | 2026-04-24 |
| paulding (county) | https://www.paulding.gov/156/Geographic-Information-Systems-GIS-Divis | not stated | 2026-10-30 |
| peach (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/arcgis/rest/services/Peach_County_Parcels/FeatureServer/0 | not stated | 2026-09-11 |
| pierce (county) | https://www.sgrcmaps.com/ | credit "Southeast Georgia Regional Commission (SGRC) Regional GIS" | 2025-02-28 |
| polk (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/ArcGIS/rest/services/Parcels/FeatureServer/0 | not stated | 2026-09-11 |
| quitman (county) | https://data.openaddresses.io/cache/us-ga-quitman_county.csv | not stated | 2026-10-30 |
| randolph (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/arcgis/rest/services/RandolphAddresses/FeatureServer/0 | not stated | 2026-10-30 |
| richmond (county) | https://gismap.augustaga.gov/arcgis/rest/services/EnterpriseApps/iasWorld_AddressUpdate/MapServer/0 | not stated | 2022-11-11 |
| rockdale (county) | https://gisdatahub-rockdalega.opendata.arcgis.com/datasets/RockdaleGA::rockdale-county-parcels/about | not stated | 2026-10-30 |
| schley (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/arcgis/rest/services/SchleyAddresses/FeatureServer/0 | not stated | 2026-10-30 |
| screven (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/ArcGIS/rest/services/Screven_Web_Map_WFL1/FeatureServer/8 | not stated | 2026-10-30 |
| seminole (county) | https://data.openaddresses.io/cache/us-ga-seminole_county.csv | not stated | 2026-10-30 |
| stewart (county) | https://services1.arcgis.com/Ug5xGQbHsD8zuZzM/ArcGIS/rest/services/AddressesEMS/FeatureServer/0 | not stated | 2026-10-30 |
| sumter (county) | https://www.americusga.gov/departments/gis_mapping.php | credit "City of Americus, Sumter County, KCS" | 2026-10-30 |
| talbot (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/ArcGIS/rest/services/Talbot_Web_Map_2026_WFL1/FeatureServer/7 | not stated | 2026-10-30 |
| tattnall (county) | https://data.openaddresses.io/cache/us-ga-tattnall_county.csv | not stated | 2026-10-30 |
| telfair (county) | https://www.qpublic.net/ga/telfair/ | credit "Telfair County" | 2026-10-30 |
| thomas (county) | https://www.thomascountymaps.org/arcgis/rest/services/parcels_addresses/MapServer/0 | not stated | 2026-10-30 |
| tift (county) | https://www.sgrcmaps.com/alma/rest/services/Tift/Tift_Addresses/MapServer/0 | not stated | 2026-10-30 |
| toombs (county) | https://services5.arcgis.com/HHvUPZ2XuLOAJxjR/ArcGIS/rest/services/MontgomeryToombsBoundary/FeatureServer/16 | not stated | 2026-10-30 |
| troup (county) | https://troupcountyga.maps.arcgis.com/home/item.html?id=7fdf6a02bacc49dabce9021f22d506f6&sublayer=0 | not stated | 2026-10-30 |
| turner (county) | https://www.sgrcmaps.com/alma/rest/services/Turner/TurnerParcels/MapServer/0 | not stated | 2026-10-30 |
| twiggs (county) | https://services1.arcgis.com/YwCV9A7cLN6cgxhP/ArcGIS/rest/services/AMI_Tax_Parcels/FeatureServer/1 | not stated | 2022-11-11 |
| union (county) | https://www.unioncountyga.gov/207/Geographic-Information-System-GIS | credit "Union County, GA" | 2026-10-30 |
| ware (county) | https://services9.arcgis.com/XAyIBOsw3fLfDjTY/ArcGIS/rest/services/WareCounty_Base_gdb/FeatureServer/0 | not stated | 2026-10-30 |
| washington (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/ArcGIS/rest/services/Washington_Parcels/FeatureServer/0 | not stated | 2026-09-11 |
| wheeler (county) | https://data.openaddresses.io/cache/us-ga-wheeler_county.csv | not stated | 2026-10-30 |
| whitfield (county) | https://gis.whitfieldcountyga.com/server/rest/services/Addressing/MapServer/0 | not stated | 2026-10-30 |
| wilcox (county) | https://services.arcgis.com/ISpzx3B5ZsVA6e1Z/arcgis/rest/services/Wilcox_Webmap1/FeatureServer/0 | not stated | 2025-02-28 |
| wilkinson (county) | https://services1.arcgis.com/YwCV9A7cLN6cgxhP/arcgis/rest/services/AMI_Tax_Parcels/FeatureServer/2 | not stated | 2022-11-11 |
| worth (county) | https://services2.arcgis.com/PYn6bWCjT6bhw1z3/arcgis/rest/services/Worth_Heirs_Concentration_Census_Block_WFL1 | not stated | 2026-10-30 |

## Illinois (`us-il`)

69 sources, 4,505,137 points after repeats; held out of the index: Kendall, Randolph (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| adams (county) | https://www.adamscountyarcserver.com/adamscountyarcserver/rest/services/Adams_County_Basemap_Complete/MapServe | not stated | 2026-10-30 |
| bond (county) | https://services.arcgis.com/VbP0KHITyLTMBTy3/ArcGIS/rest/services/WTH_911AddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| boone (county) | https://maps.boonecountyil.org/arcgis/rest/services/Address_Points/MapServer/0 | not stated | 2026-10-30 |
| brown (county) | https://services1.arcgis.com/aHxsJXn8GAlRIIIg/ArcGIS/rest/services/Address_Points/FeatureServer/0 | not stated | 2026-10-30 |
| bureau (county) | https://services.arcgis.com/4YineAQdtmx0tv46/ArcGIS/rest/services/Parcels_Bureau/FeatureServer/0 | not stated | 2026-10-30 |
| calhoun (county) | https://services6.arcgis.com/BN5dINZZvv0oeIev/arcgis/rest/services/Greene_Calhoun_addresses_roads/FeatureServe | not stated | 2026-10-30 |
| carroll (county) | https://services6.arcgis.com/qv1nlKGEXHyUgE2M/arcgis/rest/services/Carrol_County_Base_Data/FeatureServer/1 | not stated | 2026-07-21 |
| champaign (county) | https://services.ccgisc.org/portal/sharing/servers/8067958d97694c35940c3266d80243ab/rest/services/General/Addr | not stated | 2026-10-30 |
| christian (county) | https://services.arcgis.com/Xn3XOQd1zDlYr9z7/arcgis/rest/services/Parcels/FeatureServer/0 | not stated | 2026-10-30 |
| city-of-ofallon (county) | https://services.arcgis.com/K8hCj4l2z1EMabnx/arcgis/rest/services/OFallonAddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| city_of_aurora (city) | https://ags.auroragov.org/aurora/rest/services/OpenData/MapServer/9 | not stated | 2026-10-30 |
| city_of_champaign (city) | https://gisportal.champaignil.gov/ms/rest/services/Open_Data/Open_Data/MapServer/7 | not stated | 2026-10-30 |
| city_of_chicago (state) | https://gisapps.cityofchicago.org/arcgis/rest/services/ExternalApps/operational/MapServer/1 | not stated | 2026-10-30 |
| city_of_east_peoria (city) | https://www.cityofeastpeoria.com/301/Geographic-Information-Services-GIS | not stated | 2022-11-11 |
| city_of_evanston (city) | https://maps.cityofevanston.org/arcgis/rest/services/OpenData/ArcGISOpenData/MapServer/4 | not stated | 2026-10-30 |
| city_of_naperville (city) | https://services1.arcgis.com/rXJ6QApc2sOtl1Pd/arcgis/rest/services/Open_Address_Points/FeatureServer/0 | not stated | 2026-10-30 |
| city_of_rochelle (city) | https://services1.arcgis.com/tay44YrGmsTQKyNI/arcgis/rest/services/addresspoints2/FeatureServer/23 | not stated | 2026-10-30 |
| city_of_west_peoria (city) | https://www.centralilmaps.com/arcgis/rest/services/ArcGISOnline/City_of_West_Peoria/MapServer/1 | not stated | 2025-05-30 |
| coles (county) | https://www.colesco.illinois.gov/arcgis/rest/services/ColesCounty/WebTaxMap2023/MapServer/98 | not stated | 2026-10-30 |
| cook (county) | https://hub-cookcountyil.opendata.arcgis.com/datasets/cookcountyil::address-points/about | not stated | 2026-10-30 |
| cumberland (county) | https://services.arcgis.com/4YineAQdtmx0tv46/ArcGIS/rest/services/Parcels_Cumberland/FeatureServer/0 | not stated | 2026-10-30 |
| dekalb (county) | https://services7.arcgis.com/hEXJrPwm89CLXBYe/ArcGIS/rest/services/AddrPoints/FeatureServer/1 | not stated | 2026-10-30 |
| dewitt (county) | https://services.arcgis.com/4YineAQdtmx0tv46/ArcGIS/rest/services/Parcel_DeWittIL/FeatureServer/0 | not stated | 2026-11-19 |
| douglas (county) | https://services3.arcgis.com/HXjsHxkFFcZquC8P/ArcGIS/rest/services/Parcels/FeatureServer/0 | not stated | 2026-10-30 |
| dupage (county) | https://gis.dupageco.org/arcgis/rest/services/ParcelSearch/DuPageAssessmentParcelViewer/MapServer/4 | not stated | 2026-10-30 |
| edgar (county) | https://edgar-il.bhamaps.com/ | not stated | 2026-10-30 |
| edwards (county) | https://services5.arcgis.com/anr3PwUmzQdlCbyr/ArcGIS/rest/services/PARCELS/FeatureServer/0 | not stated | 2026-10-30 |
| effingham (county) | https://services.arcgis.com/vj0V9Lal6oiz0YXp/arcgis/rest/services/Features/FeatureServer/3 | not stated | 2026-10-30 |
| fayette (county) | https://services6.arcgis.com/Z4Q9ZsVmYEJy5ct5/ArcGIS/rest/services/Parcels_Fayette2/FeatureServer/0 | not stated | 2026-11-14 |
| fulton (county) | https://services1.arcgis.com/Ggva1SWphWGX4bb8/arcgis/rest/services/Fulton_NG911_WFL1/FeatureServer/0 | not stated | 2026-10-30 |
| greene (county) | https://services6.arcgis.com/BN5dINZZvv0oeIev/arcgis/rest/services/Greene_Calhoun_addresses_roads/FeatureServe | not stated | 2026-10-30 |
| henry (county) | https://services.arcgis.com/4YineAQdtmx0tv46/ArcGIS/rest/services/Parcel_Henry/FeatureServer/0 | not stated | 2026-11-19 |
| kane (county) | https://services1.arcgis.com/oRKmdBXD6EbdmVgJ/arcgis/rest/services/KaneCo_IL_AddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| kankakee (county) | https://www.k3gis.com/ | https://www.k3gis.com/#contact | 2026-10-30 |
| kendall (county) | https://maps.co.kendall.il.us/portal/home/ | credit "Kendall County GIS" | 2026-10-30 |
| lake (county) | https://maps.lakecountyil.gov/arcgis/rest/services/GISMapping/WABAddress/MapServer/0 | not stated | 2026-10-30 |
| lasalle (county) | https://gis.lasallecounty.org/arcgis/rest/services/Addressing/MapServer/0 | not stated | 2026-10-30 |
| lee (county) | https://gis.leecountyil.gov/leecogis/rest/services/Address_Points_911/MapServer/0 | credit "Lee County GIS" | 2026-10-30 |
| logan (county) | https://www.centralilmaps.com/arcgis/rest/services/Logan/Logan_PropertyAnno/MapServer/1 | not stated | 2026-10-30 |
| macon (county) | https://services1.arcgis.com/a3k0qIja5SolIRYR/ArcGIS/rest/services/Address_Points/FeatureServer/1 | not stated | 2026-10-30 |
| madison (county) | https://gis.madisoncountyil.gov/server/rest/services/Hosted/County_Parcels_View/FeatureServer/1 | not stated | 2026-10-09 |
| mason (county) | https://data.openaddresses.io/cache/uploads/rmx90210/2026-08-21-tg3wr/mason.geojson | not stated | 2026-10-30 |
| mcdonough (county) | https://gis.wiu.edu/arcgis/rest/services/mcdonough_highway/MapServer/0 | not stated | 2026-10-30 |
| mchenry (county) | https://services1.arcgis.com/6iYC5AXXYapRVNzl/arcgis/rest/services/Address_Points/FeatureServer/0 | not stated | 2026-10-30 |
| mclean (county) | https://www.mcgis.org/datasets/McLeanGIS::addresses/about | CC BY 4.0; https://creativecommons.org/licenses/by/4.0/; credit "McLean County GIS Consortium" | 2026-10-30 |
| morgan (county) | https://portal-morganmaps.opendata.arcgis.com/datasets/Morganmaps::morgan-address-points/about | not stated | 2026-10-30 |
| moultrie (county) | https://ags.bhamaps.com/arcgisserver/rest/services/MoultrieIL/MoultrieIL_PAT_Taxmap_WM/MapServer/0 | not stated | 2025-01-24 |
| peoria (county) | https://services.arcgis.com/iPiPjILCMYxPZWTc/ArcGIS/rest/services/E_911_Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| piatt (county) | https://services.ccgisc.org/portal/sharing/servers/7d1708891aa04721a1cca546d4de9755/rest/services/Piatt_Genera | not stated | 2026-10-30 |
| pike (county) | https://data.openaddresses.io/cache/uploads/rmx90210/2026-08-23-8eyqj/pike.geojson | not stated | 2026-10-30 |
| randolph (county) | https://services5.arcgis.com/pweYHqdOby1TE9DD/ArcGIS/rest/services/AddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| richland (county) | https://data.openaddresses.io/cache/uploads/rmx90210/2026-08-23-35u6y/richland.geojson | not stated | 2026-10-30 |
| rock_island (county) | https://gis.rockislandcountyil.gov/arcgis/rest/services/Hosted/AddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| sangamon (county) | https://sangis.co.sangamon.il.us/server/rest/services/SangamonCountyEPL/MapServer/0 | not stated | 2026-10-30 |
| schuyler (county) | https://services.arcgis.com/4YineAQdtmx0tv46/ArcGIS/rest/services/SchuylerILFeatures/FeatureServer/5 | not stated | 2026-10-09 |
| shelby (county) | https://www.colesco.illinois.gov/arcgis/rest/services/ShelbyCounty/ShelbyCounty911/MapServer/0 | not stated | 2026-10-30 |
| st_clair (county) | https://arcgispublicmap.co.st-clair.il.us/server/rest/services/SCC_parcel_map_data/MapServer/29 | not stated | 2026-10-30 |
| stark (county) | https://services6.arcgis.com/IMZwRRU1qL5MDxBH/ArcGIS/rest/services/Address_points_ViewOnly/FeatureServer/0 | not stated | 2026-10-30 |
| stephenson (county) | https://v2.openaddresses.io/batch-prod/upload/1/gr1spkftg2k/stephenson.json | not stated | 2026-10-30 |
| tazewell (county) | https://gis.tazewell-il.gov/arcgis/rest/services/ETSB/ETSBData/MapServer/0 | not stated | 2026-10-30 |
| vermilion (county) | https://vermilion-county-illinois-gis-hub-vermilioncoil.hub.arcgis.com/ | not stated | 2026-10-30 |
| warren (county) | https://services9.arcgis.com/RIfeUk3WiZQO2Wv1/ArcGIS/rest/services/parcels/FeatureServer/0 | not stated | 2026-10-30 |
| wayne (county) | https://services3.arcgis.com/uPUVi2srVxNIkSU7/arcgis/rest/services/Parcel_WayneIL/FeatureServer/0 | not stated | 2026-10-30 |
| white (county) | https://services.arcgis.com/4YineAQdtmx0tv46/ArcGIS/rest/services/Parcels_WhiteIL2/FeatureServer/0 | not stated | 2026-11-19 |
| whiteside (county) | https://services.arcgis.com/l0M0OC6J9QAHCiGx/ArcGIS/rest/services/Addresses_Only/FeatureServer/0 | not stated | 2026-10-30 |
| will (county) | https://willcounty.gov/County-Offices/Administration/GIS-Division/Data | not stated | 2026-10-23 |
| williamson (county) | https://ags.bhamaps.com/arcgisserver/rest/services/WilliamsonIL/WilliamsonIL_PAT_Taxmap/MapServer/0 | not stated | 2025-01-24 |
| winnebago (county) | https://services2.arcgis.com/Fh2bD9911cyi2gO2/arcgis/rest/services/Rockford_Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| woodford (county) | https://services1.arcgis.com/iOG1OLysrxLAswZi/arcgis/rest/services/Address_Points_Public_View/FeatureServer/0 | not stated | 2026-10-30 |

## Massachusetts (`us-ma`)

7 sources, 2,592,919 points after repeats; held out of the index: Franklin, Nantucket (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| statewide (state) | https://gis.data.mass.gov/maps/a0049ad319674c439516b2df1173d8f5/about | Public Domain | 2026-10-30 |
| city_of_boston (city) | https://gisportal.boston.gov/arcgis/rest/services/SAM/Live_SAM_Address/FeatureServer/1 | not stated | 2026-10-30 |
| city_of_brookline (city) | https://maps.brooklinema.gov/datasets/Brookline::addresspoint/about | not stated | 2026-10-30 |
| city_of_cambridge (city) | https://cambridgegis.maps.arcgis.com/home/item.html?id=6e481c40d0334fc1a9ba030f03054c78 | Public Domain Dedication and License (PDDL) v1.0; https://opendatacommons.org/licenses/pddl/1-0/ | 2026-10-30 |
| city_of_dedham (city) | https://gis-dedham.hub.arcgis.com/ | GIS data supplied by the Town of Dedham. The Town of Dedham makes no claims, no representations and no warranties, express or implied, concerning the validity, ; https://www.dedhamma.gov/town-departments/engineering/gis/gis-data-disclaimer; credit "Town of Dedham, MA GIS Division" | 2026-10-30 |
| city_of_easton (city) | https://addressing-eastonma.hub.arcgis.com/ | For planning purposes only. The Town of Easton makes no warranty of representation as to the accuracy, timeliness or completeness of any of the data. The Town o; credit "Town of Easton, MA" | 2026-10-30 |
| town_of_newton (city) | https://github.com/NewtonMAGIS/GISData/ | not stated | 2026-10-30 |

## Michigan (`us-mi`)

36 sources, 5,675,639 points after repeats; held out of the index: Mason, Saginaw (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| statewide (state) | https://data.openaddresses.io/cache/uploads/iandees/2026-02-15-jtu8s/StructurePointsZip.zip | not stated | 2026-10-30 |
| alcona (county) | https://services.arcgis.com/R0IGaIgf2sox9aCY/ArcGIS/rest/services/MI_AlconaCo_March2024_Public/FeatureServer/4 | not stated | 2026-10-30 |
| allegan (county) | https://gis.allegancounty.org/server/rest/services/Hosted/addresses_20240708/FeatureServer/44 | not stated | 2026-10-30 |
| antrim (county) | https://services6.arcgis.com/ZcCP0G3kEnUDVego/ArcGIS/rest/services/AllParcels_shp/FeatureServer/0 | not stated | 2026-10-30 |
| arenac (county) | https://services8.arcgis.com/SWvtgOskziun2bFF/ArcGIS/rest/services/Arenac_Parcel_2026/FeatureServer/37 | not stated | 2026-10-30 |
| barry (county) | https://services.arcgis.com/i0SsdDzLI3mLGmPR/ArcGIS/rest/services/BarryAddressPoints_view/FeatureServer/0 | not stated | 2026-10-30 |
| benzie (county) | https://www.arcgis.com/home/item.html?id=e157cbdcbe7b48d68ebb7bf98a2ba95c | credit "Benzie County" | 2026-10-30 |
| berrien (county) | https://gis.berriencountymi.gov | not stated | 2026-10-30 |
| branch (county) | https://services2.arcgis.com/OHynDFZ1SVDsGFwm/ArcGIS/rest/services/BranchCountyAddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| city_of_detroit (city) | https://detroitmi.maps.arcgis.com/home/item.html?id=2b9ab7687289457c9793a4a92d7c4eb9 | public domain | 2026-10-30 |
| city_of_flint (city) | https://services5.arcgis.com/lqqWNtSxx8Akj04A/ArcGIS/rest/services/Main_COF_Parcel_view/FeatureServer/0 | not stated | 2026-10-30 |
| city_of_monroe (city) | https://city-of-monroe-mapping-hub-monroemi.hub.arcgis.com/ | credit "City of Monroe, MI" | 2026-10-30 |
| city_of_tecumseh (city) | https://services6.arcgis.com/vseBlcrQsepHsjub/ArcGIS/rest/services/tecumseh_parcel/FeatureServer/0 | not stated | 2026-10-30 |
| eaton (county) | https://services2.arcgis.com/c9l1e4fKpsCnqD7H/ArcGIS/rest/services/Eaton_County_Site_Address_Points/FeatureSer | not stated | 2026-10-30 |
| emmet (county) | https://gis.emmetcounty.org/arcgis/rest/services/ParcelOverlay/MapServer/4 | not stated | 2026-10-30 |
| grand_traverse (county) | https://www.gtcountymi.gov/162/GIS-Mapping | credit "Grand Traverse County GIS Department" | 2026-10-30 |
| hillsdale (county) | https://services.arcgis.com/OeX2IGuO6RXdWbJX/ArcGIS/rest/services/County_Parcels___20241031/FeatureServer/0 | not stated | 2026-10-30 |
| ingham (county) | https://services1.arcgis.com/pNPbgWy7hpfFGWoZ/ArcGIS/rest/services/Tax_Parcel/FeatureServer/0 | not stated | 2026-10-30 |
| jackson (county) | https://gis.mijackson.org/countygis/rest/services/ParcelViewer/Parcels/FeatureServer/0 | not stated | 2026-10-30 |
| kalamazoo (county) | https://gis.kalamazoocity.org/hosting/rest/services/General_Items/Address_Points/FeatureServer/0 | not stated | 2026-10-30 |
| kent (county) | https://gis.kentcountymi.gov/agisprod/rest/services/ParcelsWithCondos/FeatureServer/0 | not stated | 2026-10-30 |
| macomb (county) | https://gis.macombgov.org/arcgis1/rest/services/ACCELA/Parcel_Address/MapServer/0 | not stated | 2026-10-30 |
| marquette (county) | https://services9.arcgis.com/6EuFgO4fLTqfNOhu/ArcGIS/rest/services/MarquetteParcelData/FeatureServer/2 | not stated | 2026-10-30 |
| mason (county) | https://data.openaddresses.io/cache/uploads/ingalls/us-mi-mason.zip | not stated | 2026-10-30 |
| midland (county) | https://services6.arcgis.com/9ALftzD3ElQ7KAgT/arcgis/rest/services/AddPoints2026/FeatureServer/4 | not stated | 2026-10-30 |
| monroe (county) | https://gis.monroemi.gov/server/rest/services/Hosted/Address_Points_VIEW/FeatureServer/0 | not stated | 2026-10-30 |
| muskegon (county) | https://www.muskegoncountygis.com/ | not stated | 2026-10-30 |
| newaygo (county) | https://www.newaygocountymi.gov/gis/gis/ | credit "Newaygo County" | 2026-10-30 |
| oakland (county) | https://accessoakland.oakgov.com/datasets/oakgov::oc-site-address/about | You may retrieve, download, copy, modify, translate, adapt, distribute, sort, search, and reuse Open Data for any lawful purpose.; credit "Oakland County" | 2026-10-30 |
| ottawa (county) | https://gis-ottawacountymi.hub.arcgis.com/ | credit "Ottawa County GIS" | 2026-10-30 |
| semcog (condos) | https://maps-semcog.opendata.arcgis.com/datasets/583caf5e0d1d420aac47d3c32eccf265 | SEMCOG Copyright License Agreement: perpetual, non-exclusive, royalty-free license to use, reproduce, modify, distribute, publish, transmit, display and create ; https://maps-semcog.opendata.arcgis.com/pages/copyright-license-agreement; credit "SEMCOG" | 2026-10-30 |
| semcog (county) | https://maps-semcog.opendata.arcgis.com/datasets/c9bd1139cb15497084c328315a2c0c84 | SEMCOG Copyright License Agreement: perpetual, non-exclusive, royalty-free license to use, reproduce, modify, distribute, publish, transmit, display and create ; https://maps-semcog.opendata.arcgis.com/pages/copyright-license-agreement; credit "SEMCOG" | 2026-10-23 |
| st_clair (county) | https://www.stclaircounty.org/Offices/gis/GISServices.aspx | credit "St. Clair County GIS" | 2026-10-30 |
| troy (city) | https://troymi.gov/departments/maps/index.php | not stated | 2026-10-30 |
| vanburen (county) | https://www.vanburencountymi.gov/departments/departments-offices/digital-information | not stated | 2026-10-30 |
| wayne (county) | https://wayne.maps.arcgis.com/apps/Viewer/index.html?appid=4e75960fbf28455c9acf115e97a3c7c0 | not stated | 2026-10-23 |

## New Jersey (`us-nj`)

5 sources, 3,591,242 points after repeats; held out of the index: Hunterdon, Salem (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| statewide (state) | https://njogis-newjersey.opendata.arcgis.com/datasets/c4b6cb9caad94a569e40541457fd45f6 | not stated | 2024-11-15 |
| bergen (county) | https://bchapeweb.co.bergen.nj.us/arcgis/rest/services/Parcel_idtLookup/FeatureServer/0 | not stated | 2026-10-30 |
| monmouth (county) | https://gisdata-monmouthcty.opendata.arcgis.com/ | not stated | 2026-10-23 |
| morris (county) | https://morrisgisapps.co.morris.nj.us/gisdata.html | not stated | 2026-10-30 |
| sussex (county) | https://hub.arcgis.com/datasets/1e54a5b0f5ea4855bd515e6ce179d9b8_0 | not stated | 2026-10-30 |

## Ohio (`us-oh`)

92 sources, 5,457,228 points after repeats; held out of the index: Carroll, Medina (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| statewide (county-gis) | https://webgis.co.trumbull.oh.us/gisserver/rest/services/Maps/DDTI/MapServer/0 | not stated | 2026-10-30 |
| adams (county) |  | not stated | 2026-05-22 |
| allen (county) |  | not stated | 2026-05-22 |
| ashland (county) |  | not stated | 2026-05-22 |
| ashtabula (county) |  | not stated | 2026-05-22 |
| athens (county) |  | not stated | 2026-05-22 |
| auglaize (county) |  | not stated | 2026-05-22 |
| belmont (county) | https://belcogis.com/ | credit "Belmont County GIS" | 2026-10-30 |
| brown (county) |  | not stated | 2026-05-22 |
| butler (county) |  | not stated | 2026-05-22 |
| carroll (county) |  | not stated | 2026-05-22 |
| champaign (county) |  | not stated | 2026-05-22 |
| city_of_columbus (city) | https://maps.columbus.gov/arcgis/rest/services/CityServices/KeyLayers/MapServer/0 | not stated | 2026-10-23 |
| city_of_perrysburg (city) | https://maps.ci.perrysburg.oh.us/arcgis/rest/services/Hosted/bm_addressPointsView/FeatureServer/0 | not stated | 2026-10-30 |
| clark (county) |  | not stated | 2026-05-22 |
| clermont (county) | https://gis.clermontcountyohio.gov/ | https://gis.clermontcountyohio.gov/security-and-privacy-policy | 2026-10-30 |
| clinton (county) |  | not stated | 2026-05-22 |
| columbiana (county) |  | not stated | 2026-05-22 |
| coshocton (county) | https://experience.arcgis.com/experience/dcc7010b7b4f47a983273a642fa8164d | credit "Coshocton County GIS Office" | 2026-10-30 |
| crawford (county) |  | not stated | 2026-05-22 |
| cuyahoga (county) | https://addressing.gis.cuyahogacounty.gov | https://cuyahoga.maps.arcgis.com/home/index.html | 2026-10-30 |
| darke (county) |  | not stated | 2026-05-22 |
| defiance (county) |  | not stated | 2026-05-22 |
| delaware (county) | https://services2.arcgis.com/ziXVKVy3BiopMCCU/arcgis/rest/services/Address_Point/FeatureServer/0 | not stated | 2026-10-30 |
| erie (county) |  | not stated | 2026-05-22 |
| fairfield (county) |  | not stated | 2026-05-22 |
| fayette (county) |  | not stated | 2026-05-22 |
| franklin (county) |  | not stated | 2026-05-22 |
| fulton (county) |  | not stated | 2026-05-22 |
| gallia (county) |  | not stated | 2026-05-22 |
| geauga (county) | https://auditor.geauga.oh.gov/geographic-information-gis/ | credit "Geauga County Auditor" | 2026-10-30 |
| greene (county) | https://www.greenecountyohio.gov/249/GIS | credit "Greene County GIS" | 2026-10-30 |
| guernsey (county) |  | not stated | 2026-05-22 |
| hamilton (county) | https://cagisonline.hamilton-co.org/arcgis/rest/services/Countywide_Layers/addressesTables/MapServer/0 | not stated | 2026-10-30 |
| hancock (county) |  | not stated | 2026-05-22 |
| hardin (county) |  | not stated | 2026-05-22 |
| harrison (county) |  | not stated | 2026-05-22 |
| henry (county) | https://services.arcgis.com/osmyvTbXDC07yFxn/arcgis/rest/services/AddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| highland (county) |  | not stated | 2026-05-22 |
| hocking (county) |  | not stated | 2026-05-22 |
| holmes (county) |  | not stated | 2026-05-22 |
| huron (county) |  | not stated | 2026-05-22 |
| jackson (county) |  | not stated | 2026-05-22 |
| jefferson (county) |  | not stated | 2026-05-22 |
| knox (county) |  | not stated | 2026-05-22 |
| lake (county) |  | not stated | 2026-05-22 |
| lawrence (county) |  | not stated | 2026-05-22 |
| licking (county) | https://gis.lickingcounty.gov/server/rest/services/Engineer/AddressPoints/FeatureServer | credit "Licking County GIS" | 2026-10-30 |
| logan (county) |  | not stated | 2026-05-22 |
| lorain (county) | https://loraincountyauditor.com/arcgis/rest/services/GISData/Address_Points/FeatureServer/0 | not stated | 2025-02-14 |
| lucas (county) | https://www.co.lucas.oh.us/3145/GIS-Maps-Apps-Data | credit "Lucas County Auditor's Office, GIS Department" | 2026-10-30 |
| madison (county) |  | not stated | 2026-05-22 |
| mahoning (county) |  | not stated | 2026-05-22 |
| marion (county) |  | not stated | 2026-05-22 |
| medina (county) | https://www.gisdata.co.medina.oh.us/taxmaps/ | https://www.gisdata.co.medina.oh.us/taxmaps/ | 2026-10-30 |
| meigs (county) |  | not stated | 2026-05-22 |
| mercer (county) |  | not stated | 2026-05-22 |
| miami (county) | https://www.miamicountyohioauditor.gov/ | credit "Miami County Auditor, Ohio" | 2026-10-30 |
| monroe (county) |  | not stated | 2026-05-22 |
| montgomery (county) | https://www.mcohio.org/631/GIS-Downloads | credit "Montgomery County Auditor's Office" | 2026-10-30 |
| morgan (county) |  | not stated | 2026-05-22 |
| morrow (county) |  | not stated | 2026-05-22 |
| muskingum (county) |  | not stated | 2026-05-22 |
| noble (county) |  | not stated | 2026-05-22 |
| ottawa (county) |  | not stated | 2026-05-22 |
| paulding (county) |  | not stated | 2026-05-22 |
| perry (county) |  | not stated | 2026-05-22 |
| pickaway (county) |  | not stated | 2026-05-22 |
| pike (county) |  | not stated | 2026-05-22 |
| portage (county) |  | not stated | 2026-05-22 |
| preble (county) |  | not stated | 2026-05-22 |
| putnam (county) |  | not stated | 2026-05-22 |
| richland (county) |  | not stated | 2026-05-22 |
| ross (county) |  | not stated | 2026-05-22 |
| sandusky (county) |  | not stated | 2026-05-22 |
| scioto (county) |  | not stated | 2026-05-22 |
| seneca (county) | https://services.arcgis.com/b8eHPJ5KRnX3dHNa/arcgis/rest/services/Current_Addresses/FeatureServer/0 | credit "Seneca County Auditor's Office" | 2026-10-30 |
| shelby (county) |  | not stated | 2026-05-22 |
| stark (county) |  | not stated | 2026-05-22 |
| summit (county) | https://data-summitgis.opendata.arcgis.com/datasets/address-points/ | credit "Summit County (Ohio) GIS" | 2026-10-30 |
| trumbull (county) |  | not stated | 2026-05-22 |
| trumbull (county-gis) |  | not stated | 2026-05-22 |
| tuscarawas (county) |  | not stated | 2026-05-22 |
| union (county) | https://www7.co.union.oh.us/unioncountyohio/rest/services/Address/MapServer/0 | not stated | 2026-10-30 |
| van_wert (county) |  | not stated | 2026-05-22 |
| vinton (county) |  | not stated | 2026-05-22 |
| warren (county) |  | not stated | 2026-05-22 |
| washington (county) |  | not stated | 2026-05-22 |
| wayne (county) |  | not stated | 2026-05-22 |
| williams (county) |  | not stated | 2026-05-22 |
| wood (county) |  | not stated | 2026-05-22 |
| wyandot (county) |  | not stated | 2026-05-22 |

## Pennsylvania (`us-pa`)

66 sources, 5,486,314 points after repeats; held out of the index: Beaver, Wyoming (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| adams (county) | https://gis-hub-adamsgis.hub.arcgis.com | not stated | 2026-10-30 |
| allegheny (county) | https://www.alleghenycounty.us/gis/index.aspx | not stated | 2026-10-30 |
| armstrong (county) | https://co.armstrong.pa.us/index.php/departments-m/geographic-information-systems-m | not stated | 2024-07-05 |
| beaver (county) | https://www.beavercountypa.gov/Depts/Planning/Pages/default.aspx | not stated | 2026-10-30 |
| bedford (county) | https://www.bedfordcountypa.org/departments/planning/gis_mapping.php | not stated | 2026-10-30 |
| berks (county) | https://www.berkspa.gov/departments/gis | not stated | 2026-10-30 |
| blair (county) | https://www.pasda.psu.edu/uci/DataSummary.aspx?dataset=2036 | not stated | 2026-10-30 |
| bradford (county) | https://bradfordcountypa.org/department/community-planning-and-mapping-services/ | not stated | 2026-10-30 |
| bucks (county) | https://dataportal-bucksgis.opendata.arcgis.com/ | Not for commercial use or resale. The User shall save Bucks County harmless from any suits, claims or actions arising out of the use of the data files or accomp | 2026-10-30 |
| butler (county) | https://www.butlercountypa.gov/353/Mapping | https://www.butlercountypa.gov/353/Mapping; credit "Butler County GIS/Mapping Department" | 2026-10-30 |
| cambria (county) | https://www.cambriacountypa.gov/geographical-information-systems.aspx | not stated | 2026-10-30 |
| cameron (county) | https://services5.arcgis.com/NN66N9nlzcCXJ9he/ArcGIS/rest/services/AddressPoints_08302022/FeatureServer/0 | not stated | 2025-05-30 |
| carbon (county) | https://www.carboncounty.com/index.php/2-uncategorised/51-gis-mapping | not stated | 2026-10-30 |
| centre (county) | https://centrecountypa.gov/202/GIS | not stated | 2026-10-30 |
| chester (county) | https://www.chesco.org/1187/GIS-Services | not stated | 2026-10-30 |
| city_of_allentown (city) | https://geoservices1.allentownpa.gov/server/rest/services/CityAddresses/FeatureServer/3 | not stated | 2026-10-30 |
| clarion (county) | https://gis-clarioncounty.hub.arcgis.com/ | credit "Clarion County GIS" | 2026-10-30 |
| clearfield (county) | https://clearfieldcountypa.gov/207/GIS-Department | credit "Clearfield County GIS Department" | 2026-10-30 |
| clinton (county) | https://www.clintoncountypa.com/departments/geographic_information/mapping_services.php | not stated | 2026-10-30 |
| columbia (county) | https://www.pasda.psu.edu/uci/DataSummary.aspx?dataset=2552 | https://www.pasda.psu.edu/uci/DataSummary.aspx?dataset=2552 | 2026-10-30 |
| crawford (county) | https://share-open-data-crawfordcountypa.opendata.arcgis.com/ | not stated | 2026-10-30 |
| cumberland (county) | https://www.ccpa.net/116/Geographic-Information-Systems-GIS | not stated | 2026-10-30 |
| dauphin (county) | https://data-dauphinco.opendata.arcgis.com/datasets/dauphinco::parcel-boundaries | For reference use only. No warranties, expressed or implied, are provided for the positional or thematic accuracy of the data herein, its use, or its interpreta; credit "Dauphin County Information Technology, Dauphin County Tax Assessment" | 2026-10-30 |
| delaware (county) | https://www.delcopa.gov/odmi | credit "Delaware County Emergency Services" | 2026-10-30 |
| elk (county) | https://www.co.elk.pa.us/index.php/it-gis | not stated | 2024-07-05 |
| erie (county) | https://eriecountypa.gov/departments/planning-and-community-development/programs/municipal-gis-services/ | credit "Erie County, Pennsylvania GIS" | 2026-10-30 |
| fayette (county) | https://mapservices.pasda.psu.edu/server/rest/services/pasda/FayetteCounty/MapServer | credit "Fayette County, Pennsylvania" | 2026-10-30 |
| forest (county) | https://services8.arcgis.com/3SC5aoxCO7AZDldv/ArcGIS/rest/services/AddressPoints_01262026/FeatureServer/0 | not stated | 2026-10-30 |
| franklin (county) | https://franklincountypa.gov/index.php?section=GIS_Online_GIS_Mapping_Portal | not stated | 2026-10-30 |
| fulton (county) | https://www.co.fulton.pa.us/planning-commission.php | not stated | 2024-07-05 |
| greene (county) | https://www.co.greene.pa.us/gis | not stated | 2026-10-30 |
| huntingdon (county) | https://www.huntingdoncounty.net/Dept/Mapping/Pages/default.aspx | not stated | 2026-10-30 |
| indiana (county) | https://www.pasda.psu.edu/uci/DataSummary.aspx?dataset=1943 | credit "Indiana County, Pennsylvania" | 2026-10-30 |
| juniata (county) | https://www.juniataco.org/departments/assessment-gis/ | not stated | 2026-10-30 |
| lackawanna (county) | https://scranton-open-data-scrantonplanning.hub.arcgis.com/datasets/6eb6dbd15aef44a0a2c2b388d893f906/about | PDDL 1.0; https://opendatacommons.org/licenses/pddl/summary/ | 2026-10-30 |
| lancaster (county) | https://www.co.lancaster.pa.us/143/GIS-Division | not stated | 2026-10-30 |
| lawrence (county) | https://gis.leoc.net:6443/arcgis/rest/services/LAWRENCEGIS/Address/MapServer/0 | not stated | 2026-10-30 |
| lebanon (county) | https://www.lebcounty.org/depts/GIS/Pages/default.aspx | not stated | 2026-10-30 |
| lehigh (county) | https://www.lehighcounty.org/Departments/GIS | not stated | 2026-10-16 |
| luzerne (county) | https://www.luzernecounty.org/234/GISMapping | not stated | 2026-10-30 |
| lycoming (county) | https://www.lyco.org/Departments/Planning-and-Community-Development/GIS-Mapping-and-Data-Services- | not stated | 2026-10-30 |
| mckean (county) | https://www.mckeancountypa.gov/departments/gis/index.php | https://www.mckeancountypa.gov/Document%20Center/Departments/GIS/GIS%20Forms/McKean%20County%20GIS%20Disclaimer.pdf; credit "McKean County GIS" | 2026-10-30 |
| mercer (county) | https://www.mcc.co.mercer.pa.us/GIS/default.htm | not stated | 2024-07-05 |
| mifflin (county) | https://www.mifflincountypa.gov/gis/gis-data-agreement | credit "Mifflin County GIS" | 2026-10-09 |
| monroe (county) | https://www.monroecountypa.gov/Dept/Assessment/Pages/GISHome.aspx | not stated | 2026-10-30 |
| montgomery (county) | https://www.montcopa.org/3132/Data-Mapping-Services | not stated | 2026-10-30 |
| montour (county) | https://montourcounty.gov/home/geographic-information-systems | credit "Montour County" | 2026-10-30 |
| northampton (county) | https://www.norcopa.gov/gis | not stated | 2026-10-30 |
| northumberland (county) | https://northumberlandcountypa.gov/geographic-information-systems/ | not stated | 2026-10-23 |
| perry (county) | https://perryco.org/departments/gis/ | credit "Perry County GIS" | 2026-10-30 |
| philadelphia (county) | https://phl.carto.com/api/v2/sql?q=SELECT+parcel_number,location,street_direction,street_name,street_designati | https://www.opendataphilly.org/organization/about/city-of-philadelphia | 2026-10-30 |
| pike (county) | https://www.pikepa.org/gistax | not stated | 2026-10-30 |
| potter (county) | https://pottercountypa.gov/departments/gis_planning_community_development/gis.php | credit "Potter County GIS/Planning Department" | 2026-10-30 |
| snyder (county) | https://www.snydercounty.org/community-resources/geographic-info-system-gis/ | credit "Snyder County, Pennsylvania (via PASDA)" | 2026-10-30 |
| somerset (county) | https://www.co.somerset.pa.us/pages/maps.asp | Access_Constraints: None. Use_Constraints: None.; https://www.pasda.psu.edu/uci/FullMetadataDisplay.aspx?file=SomersetCountyHouseNumbers202409.xml | 2026-10-30 |
| sullivan (county) | https://www.sullivancountypa.gov/offices/gis | not stated | 2026-10-30 |
| susquehanna (county) | https://susqco.com/departments/gis-mapping | not stated | 2026-10-30 |
| tioga (county) | https://www.tiogacountypa.us/Departments/GIS/Pages/GIS.aspx | not stated | 2026-07-17 |
| union (county) | https://unioncountypagis-unioncounty.hub.arcgis.com/ | credit "Union County Geospatial Information & Technology Department" | 2026-10-30 |
| venango (county) | https://www.venangocountypa.gov/618/Geographic-Information-Systems | credit "Venango County" | 2026-10-30 |
| warren (county) | https://gis.vgsi.com/warrenpa/ | not stated | 2026-10-30 |
| washington (county) | https://www.washingtoncopa.gov/gis | credit "Washington County GIS" | 2026-10-30 |
| wayne (county) | https://waynecountypa.gov/303/Mapping-Services | not stated | 2026-10-30 |
| westmoreland (county) | https://www.westmorelandcountypa.gov/141/GIS | credit "Westmoreland County GIS" | 2026-10-30 |
| wyoming (county) | https://www.wycopa.org/Offices/GIS_Mapping/Pages/MAPPING.aspx | not stated | 2026-10-30 |
| york (county) | https://york-county-pa-gis-portal-yorkcountypa.hub.arcgis.com/datasets/265146c5b73d4637b2ac02c70282e198_0/expl | not stated | 2026-10-30 |

## Vermont (`us-vt`)

2 sources, 360,415 points after repeats; held out of the index: Essex, Franklin (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| statewide (state) | https://geodata.vermont.gov/datasets/VCGI::vt-data-e911-site-locations-address-points-1/about | https://vcgi.vermont.gov/sites/vcgi/files/warehouse/VCGI_Warranty_Copyright_Notice_2013.pdf | 2026-10-23 |
| city_of_burlington (city) | https://maps.burlingtonvt.gov/arcgis/rest/services/Assessor/Parcels/FeatureServer/0 | not stated | 2026-10-30 |

## Virginia (`us-va`)

66 sources, 4,079,619 points after repeats; held out of the index: Middlesex, Stafford (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| statewide (state) | https://vgin.vdem.virginia.gov/datasets/virginia-address-points/about | public domain | 2024-09-27 |
| accomack (county) | https://accomack-county-virginia-open-data-portal-accomack.hub.arcgis.com/datasets/ec6c2375786e4b28b748504d961 | not stated | 2026-10-30 |
| albemarle (county) | https://www.albemarle.org/government/information-technology/geographic-information-system-gis-mapping/gis-data | not stated | 2026-10-30 |
| alleghany (county) | https://www.webgis.net/va/alleghany/ | credit "Alleghany County, Virginia" | 2026-10-30 |
| amelia (county) | https://www.webgis.net/arcgis/rest/services/ProPublish_Test/AmeliaCo_WebGIS_BackConvertPro22/MapServer/0 | not stated | 2026-10-30 |
| amherst (county) | https://experience.arcgis.com/experience/45d7ce9ea48c44cdb1e35afc94aa62e9 | not stated | 2026-10-30 |
| appomattox (county) | https://experience.arcgis.com/experience/dc7e850b09a64019a04398dadaba2729 | credit "Appomattox County GIS" | 2026-10-30 |
| arlington (city) | https://arlgis.arlingtonva.us/arcgis/rest/services/Open_Data/od_Address_Points/FeatureServer/0 | not stated | 2026-10-30 |
| augusta (county) | https://gis.co.augusta.va.us/arcgis/rest/services/Address_Test_3/MapServer/3 | not stated | 2026-10-30 |
| bedford (county) | https://www.co.bedford.va.us/GIS/index.asp | not stated | 2022-11-11 |
| campbell (county) | https://data-campbellva.opendata.arcgis.com/ | credit "Campbell County, VA GIS Office" | 2026-10-30 |
| city_of_alexandria (city) | https://www.alexandriava.gov/gis/info/default.aspx?id=7654 | not stated | 2026-10-30 |
| city_of_charlottesville (city) | https://widget.charlottesville.org/gis/zip_download/parcel_point.zip | not stated | 2026-10-30 |
| city_of_chesapeake (city) | https://gis.cityofchesapeake.net/mapping/rest/services/OpenData/OpenData/MapServer/1 | not stated | 2026-10-30 |
| city_of_danville (city) | https://services3.arcgis.com/b7ay1OgWNo9QMMMz/arcgis/rest/services/Address_Points/FeatureServer/0 | not stated | 2026-10-30 |
| city_of_emporia (city) | https://experience.arcgis.com/experience/a6afa193867c4fb9b137cbc648fce341/ | not stated | 2026-10-30 |
| city_of_falls_church (city) | https://www.fallschurchva.gov/158/Maps | not stated | 2026-10-30 |
| city_of_lexington (city) | https://experience.arcgis.com/experience/96113d28ba8e4a3e95758c8d9d6c8f10 | credit "City of Lexington, Virginia" | 2026-10-30 |
| city_of_lynchburg (city) | https://mapviewer.lynchburgva.gov/arcgis/rest/services/OpenData/ODPDynamic/MapServer/0 | not stated | 2026-10-30 |
| city_of_newport_news (city) | https://maps.nnva.gov/gis/rest/services/Operational/Address/MapServer/0 | not stated | 2026-10-30 |
| city_of_norfolk (city) | https://data.norfolk.gov/Real-Estate/Norfolk-Master-Address-List/jagz-9a37/about_data | not stated | 2026-10-16 |
| city_of_petersburg (city) | https://www.arcgis.com/home/item.html?id=51922897215c484b87fc39d33f342a29 | public domain | 2026-10-30 |
| city_of_radford (city) | https://services2.arcgis.com/uBVNRnvxMutOfx4V/ArcGIS/rest/services/Real_Estate_2025/FeatureServer/0 | not stated | 2026-10-30 |
| city_of_richmond (city) | https://www.richmondgov.com/content/GIS/index.aspx | not stated | 2026-10-23 |
| city_of_rural_retreat (city) | https://www.webgis.net/arcgis/rest/services/VA/RuralRetreat_WebGIS/MapServer/4 | not stated | 2026-10-30 |
| city_of_salem (city) | https://gis.salemva.gov/ | not stated | 2026-10-30 |
| city_of_staunton (city) | https://gis.ci.staunton.va | not stated | 2026-10-30 |
| city_of_williamsburg (city) | https://gis-williamsburg.hub.arcgis.com/datasets/Williamsburg::addresses | credit "City of Williamsburg, Virginia" | 2026-10-30 |
| city_of_winchester (city) | https://www.arcgis.com/home/item.html?id=d631909df1c549fa9b78136dce10ebda | Creative Commons Attribution 4.0 International License; https://creativecommons.org/licenses/by/4.0/; credit "City of Winchester, Virginia" | 2026-10-30 |
| clarke (county) | https://clarkeva.maps.arcgis.com/home/item.html?id=ebf6a93b1c5b4c02842acba28f9e96e2 | Public Domain | 2026-11-18 |
| essex (county) | https://essex-county-virginia-gis-portal-essex-virginia.hub.arcgis.com/datasets/533bc07ee3cb488981e82b0ed25027 | credit "Essex County, Virginia GIS Office" | 2026-10-30 |
| fairfax (county) | https://www.fairfaxcounty.gov/maps/open-geospatial-data | not stated | 2026-10-30 |
| fauquier (county) | https://hub.arcgis.com/datasets/88a6087d641046b5b1d652e419d88488_7 | not stated | 2026-10-30 |
| fluvanna (county) | https://www.webgis.net/arcgis/rest/services/VA/Fluvanna_WebGIS/MapServer/0 | not stated | 2026-10-30 |
| franklin (county) | https://services9.arcgis.com/AzdpqVmJ5GjGWCoI/arcgis/rest/services/FranklinCoVA_911Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| giles (county) | https://www.webgis.net/arcgis/rest/services/VA/GilesCo_WebGIS/MapServer/15 | not stated | 2022-04-29 |
| grayson (county) | https://www.webgis.net/arcgis/rest/services/VA/GraysonCo_WebGIS1/MapServer/0 | not stated | 2026-10-30 |
| greene (county) | https://www.webgis.net/arcgis/rest/services/VA/GreeneCo_WebGIS/MapServer/0 | not stated | 2026-10-30 |
| halifax (county) | https://www.webgis.net/arcgis/rest/services/VA/HalifaxCo_WebGIS/MapServer/4 | not stated | 2026-10-30 |
| henrico (county) | https://data-henrico.opendata.arcgis.com/datasets/Henrico::master-address-points-2 | https://henrico.gov/transparency/terms-of-use/; credit "Henrico County GIS Office" | 2026-10-30 |
| highland (county) | https://services7.arcgis.com/nMfXWhdCyTwElIOK/ArcGIS/rest/services/Highland_WL_P/FeatureServer/1 | not stated | 2026-10-30 |
| isle_of_wight (county) | https://services.arcgis.com/Dc6hhMQCpvLlOmSY/ArcGIS/rest/services/Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| james_city (county) | https://opendata-jcc.opendata.arcgis.com/datasets/3126bc3cdc914957a6e0d1a278bf6674_0 | not stated | 2026-10-30 |
| king_and_queen (county) | https://experience.arcgis.com/experience/4b560958e7004f898bf38888e1c279a7 | credit "King and Queen County GIS" | 2026-10-30 |
| king_george (county) | https://services2.arcgis.com/S8zMJrpz61FbvL5t/arcgis/rest/services/Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| loudoun (county) | https://logis.loudoun.gov/weblogis/ | not stated | 2026-10-30 |
| louisa (county) | https://www.louisacounty.gov/183/GIS | credit "Louisa County, Virginia GIS" | 2026-10-30 |
| lunenburg (county) | https://www.arcgis.com/home/item.html?id=48563e543d044778a6300041687a913c | credit "Timmons Group; Lunenburg County, VA" | 2026-10-30 |
| madison (county) | https://www.webgis.net/arcgis/rest/services/VA/MadisonCo_WebGIS1/MapServer/19 | not stated | 2026-10-30 |
| middlesex (county) | https://gis-middlesex-county.hub.arcgis.com/ | credit "Middlesex County, Virginia" | 2026-10-30 |
| montgomery (county) | https://data-montva-gis.opendata.arcgis.com/datasets/339a840c37b84c8786709e7afde39a4e_0 | not stated | 2026-10-30 |
| nelson (county) | https://services8.arcgis.com/aDqamcYPVZqbdXn7/ArcGIS/rest/services/Nelson_WL_P/FeatureServer/1 | not stated | 2026-10-30 |
| new_kent (county) | https://newkentgis.maps.arcgis.com/apps/instant/basic/index.html?appid=2e178d86fad342519f25c8a3a7661868 | not stated | 2026-10-30 |
| orange (county) | https://data-orangecountygis.hub.arcgis.com/datasets/OrangeCountyGIS::site-address-points | CC0 1.0 Universal (Public Domain Dedication); https://creativecommons.org/publicdomain/zero/1.0 | 2026-10-30 |
| prince_william (county) | https://gisweb.pwcva.gov/arcgis/rest/services/AGOL/AGOL/MapServer/14 | https://www.pwcva.gov/disclaimer; credit "Prince William County GIS" | 2026-10-30 |
| roanoke (county) | https://data.roanokecountyva.gov | Creative Common License (CC BY); credit "Roanoke County" | 2026-10-30 |
| rockbridge (county) | https://www.webgis.net/arcgis/rest/services/VA/RockbridgeCo_WebGIS/MapServer/23 | not stated | 2026-10-30 |
| shenandoah (county) | https://www.shenandoahcountyva.gov/252/Geographic-Information-Systems-GIS | credit "Shenandoah County GIS" | 2026-10-30 |
| smyth (county) | https://www.webgis.net/arcgis/rest/services/VA/SmythCo_WebGIS/MapServer/35 | not stated | 2026-10-02 |
| spotsylvania (county) | https://gis.spotsylvania.va.us/Spotsylvania/ | not stated | 2026-10-30 |
| stafford (county) | https://data-staffordva-gis.opendata.arcgis.com/ | not stated | 2026-10-30 |
| town_of_blacksburg (town) | https://sites.google.com/vt.edu/townofblacksburggisdata/home#h.p_VGh2hnVV1Ubi | not stated | 2026-10-30 |
| virginia_beach (city) | https://gis.data.vbgov.com/ | not stated | 2026-10-30 |
| warren (county) | https://maps2.timmons.com/arcgis/rest/services/WL_Warren/Warren_WL_P/MapServer/3 | not stated | 2023-12-22 |
| warrenton (town) | https://www.arcgis.com/home/item.html?id=0aea88cc41f04b0ea2fa6b845a5dee45 | credit "Fauquier County GIS & Town of Warrenton" | 2026-10-30 |
| wise (county) | https://www.wisecounty.org/275/GIS-E911 | credit "Wise County GIS/E911" | 2026-10-30 |

## Washington (`us-wa`)

50 sources, 4,254,545 points after repeats; held out of the index: Ferry, Skagit (counties).

| Source | Publisher | Terms as recorded | Processed |
|---|---|---|---|
| statewide (state) | https://files.slack.com/files-pri/T029HV94T-F06GLTZQ1U6/download/site_address_points_oct2023.zip?pub_secret=ad | not stated | 2026-10-30 |
| asotin (city) | https://www.asotincountywa.gov/ | credit "Asotin County Public Works" | 2026-10-30 |
| benton (county) | https://bentonco.maps.arcgis.com/home/item.html?id=86b4885701d04c59b94cf0310b8360bc | not stated | 2026-10-30 |
| chelan (county) | https://services6.arcgis.com/kL9uP9rflLEjUDsy/arcgis/rest/services/Site_Address_Points/FeatureServer/0 | Public Domain | 2026-10-30 |
| city_of_bellevue (city) | https://gis-web.bellevuewa.gov/gisext/rest/services/Enterprise/PropertyAndAddress/MapServer/6 | not stated | 2026-10-30 |
| city_of_bellingham (city) | https://maps.cob.org/arcgis4/rest/services/Maps/Grp_Places/MapServer/9 | https://data.cob.org/data/gis/metadata/land_addresspoints.html | 2026-10-30 |
| city_of_bothell (city) | https://gisweb.bothellwa.gov/server/rest/services/public/dsi_Basemap_CSS/MapServer/1 | not stated | 2026-10-30 |
| city_of_kennewick (city) | https://www.arcgis.com/home/item.html?id=b9edcf8b2b6d420199032602d3dca24a | not stated | 2026-10-30 |
| city_of_pasco (city) | https://data-cityofpasco.opendata.arcgis.com/datasets/CityofPasco::addressing/about | not stated | 2026-10-30 |
| city_of_pullman (city) | https://data-cityofpasco.opendata.arcgis.com/datasets/CityofPasco::addressing/about | not stated | 2026-10-30 |
| city_of_richland (city) | https://data.openaddresses.io/cache/uploads/iandees/d6ae04/CoRAddressPoly.zip | not stated | 2026-10-30 |
| city_of_seattle (city) | https://data.seattle.gov/dataset/Addresses-MAF-/9drs-d4jm/about_data | not stated | 2026-10-30 |
| city_of_snohomish (city) | https://snohomish.maps.arcgis.com/home/item.html?id=58a4b210a4c545598654ff3e9c356f06 | not stated | 2026-10-30 |
| city_of_spokane (city) | https://data-spokane.opendata.arcgis.com/datasets/spokane::address-2 | Indemnification; https://my.spokanecity.org/opendata/gis/data/#disclaimer | 2026-10-30 |
| city_of_tacoma (city) | https://staffmaps.tacoma.gov/server/rest/services/Referenced/Current_Addresses/FeatureServer/0 | not stated | 2026-10-30 |
| clallam (county) | https://clallam-county-portal-clallam.hub.arcgis.com/datasets/clallam::site-addresses/about | https://clallam-county-portal-clallam.hub.arcgis.com/pages/county-disclaimer | 2026-10-30 |
| clark (county) | https://hub-clarkcountywa.opendata.arcgis.com/datasets/ClarkCountyWa::situs-addresses/about | not stated | 2026-10-23 |
| columbia (county) | https://services9.arcgis.com/zq1Ay6bxXC1T1CBk/ArcGIS/rest/services/clc_SiteAddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| cowlitz (county) | https://www.co.cowlitz.wa.us/index.aspx?nid=201 | not stated | 2026-10-30 |
| douglas (county) | https://www.douglascountywa.gov/240/GIS-Maps | https://www.douglascountywa.gov/240/GIS-Maps; credit "Douglas County, WA GIS" | 2026-10-30 |
| ferry (county) | https://www.ferry-county.com/ | not stated | 2026-10-30 |
| franklin (county) | https://www.franklincountywa.gov/671/Data-Downloads | https://www.franklincountywa.gov/670/Mapping-GIS | 2026-10-30 |
| garfield (county) | https://services5.arcgis.com/1UmAlNNRc6UDVQ4y/ArcGIS/rest/services/Garfield_Online_gdb/FeatureServer/14 | not stated | 2026-10-30 |
| grant (county) | https://grantcountywa.maps.arcgis.com/home/index.html | not stated | 2026-10-30 |
| grays_harbor (county) | https://www.graysharbor.us/departments/central_services/GISDataDownload.php | not stated | 2026-10-19 |
| island (county) | https://islandcountygis.maps.arcgis.com/home/item.html?id=1af9c94fc7614ca6a020e4857610f00f | not stated | 2026-10-23 |
| jefferson (county) | https://gisdata-jeffcowa.opendata.arcgis.com/datasets/JeffCoWA::site-address-points/about | ODbL 1.0; https://opendatacommons.org/licenses/odbl/1-0/; credit "Jefferson County, Washington"; share-alike | 2026-10-30 |
| king (county) | https://gis-kingcounty.opendata.arcgis.com/datasets/kingcounty::addresses-in-king-county-address-point/about | https://www5.kingcounty.gov/sdc/addl_doc/KCGISCenterTermsAndConditions.pdf | 2026-10-30 |
| kitsap (county) | https://www.kitsapgov.com/dis/Pages/resources.aspx | https://www.kitsapgov.com/dis/Pages/resources.aspx#disclaimer | 2026-10-30 |
| kittitas (county) | https://services.arcgis.com/eSnyVpqwqWBADfzp/ArcGIS/rest/services/Address_Points_for_Hazus/FeatureServer/0 | not stated | 2026-10-30 |
| lewis (county) | https://maps.lewiscountywa.gov/ | https://maps.lewiscountywa.gov/disclaimer/index.html | 2026-10-30 |
| lincoln (county) | https://services3.arcgis.com/caAn57sZq4ktyly4/arcgis/rest/services/AddressPoints/FeatureServer/0 | not stated | 2026-10-30 |
| mason (county) | https://www.co.mason.wa.us/gis/ | https://www.co.mason.wa.us/gis/disclaimer.php | 2026-10-30 |
| okanogan (county) | https://okanogancounty.org/departments/planning/gis_mapping/available_digital_data.php | not stated | 2026-01-02 |
| pacific (county) | https://www.co.pacific.wa.us/gis/DesktopGIS/WEB/index.html | https://www.co.pacific.wa.us/gis/DesktopGIS/WEB/index.html | 2026-10-30 |
| pend_oreille (county) | https://pend-oreille-county-open-data-pendoreilleco.hub.arcgis.com/datasets/PendOreilleCo::address-points-open | not stated | 2026-10-30 |
| pierce (county) | https://gisdata-piercecowa.opendata.arcgis.com/datasets/piercecowa::address-points/about | https://matterhorn.co.pierce.wa.us/Disclaimer/PierceCountyGISDataTermsofUse.pdf | 2026-10-30 |
| san_juan (county) | https://data2017-01-09t190539232z-sjcgis.opendata.arcgis.com/datasets/SJCGIS::addresses/about | not stated | 2026-10-30 |
| skagit (county) | https://gis.skagitcountywa.gov/arcgis/rest/services/Assessor/PropertyMap/MapServer/3 | not stated | 2022-07-15 |
| skamania (county) | https://services3.arcgis.com/uKh72TYBlxpm42Cm/ArcGIS/rest/services/ParcelNACopWeb20220503/FeatureServer/0 | not stated | 2026-10-30 |
| snohomish (county) | https://snohomish-county-open-data-portal-snoco-gis.hub.arcgis.com/datasets/snoco-gis::building-address-points | not stated | 2026-10-30 |
| snohomish_county (county) |  | not stated | 2025-05-30 |
| spokane (county) | https://gisdatacatalog-spokanecounty.opendata.arcgis.com/datasets/SpokaneCounty::addresses/about | CC BY-NC-SA 4.0; https://creativecommons.org/licenses/by-nc-sa/4.0/; credit "Spokane County"; share-alike | 2026-10-23 |
| stevens (county) | https://gis.stevenscountywa.gov/server/rest/services/NG911datashare/FeatureServer/1 | not stated | 2026-10-30 |
| thurston (county) | https://gisdata-thurston.opendata.arcgis.com/datasets/thurston::thurston-address-points-tcomm/about | https://www.geodata.org/disclaimerfordata.html | 2026-10-23 |
| wakiakum (county) | https://www.co.wahkiakum.wa.us/546/Download-Shapefiles | https://www.co.wahkiakum.wa.us/467/Disclaimer-Wahkiakum-County-GIS-Data | 2026-10-30 |
| walla_walla (county) | https://wallawallacountygis-wwcgis.hub.arcgis.com/datasets/4c7aa5e77d904a07bd1c73833e568d97_0/about | not stated | 2026-10-30 |
| whatcom (county) | https://www.whatcomcounty.us/1708/Geographic-Information-System-GIS | Data provided by permission of Whatcom County; https://www.whatcomcounty.us/4444/GIS-Data-Disclaimer; credit "Whatcom County" | 2026-10-30 |
| whitman (county) | https://services3.arcgis.com/eoLFybJXLOtInQXJ/ArcGIS/rest/services/Flo_Analytics_Parcel_Data_TaxSifter_Web_Map | not stated | 2024-08-09 |
| yakima (county) | https://gis-yakimacounty.opendata.arcgis.com/datasets/YakimaCounty::parcels/about | not stated | 2026-10-30 |
