# CampConditions quarterly council rescan — 2027-Q1

## 1 January 2027 — first run of 2027-Q1

Scope: VIC, NSW, QLD, SA and TAS. Hidden WA and NT were not included. Times are Sydney time (AEDT, UTC+11). Baseline: origin/main 0696864.

Today's run checked all 10 reference-data units. The 382-council queue was created, but no councils were scanned; the next runs start with councils.

### Reference data

| Dataset | Official source and date | Licence | Result |
|---|---|---|---|
| QLD fire-district polygons | [Queensland fire weather district layer](https://services1.arcgis.com/vkTwD8kHw2woKBqV/arcgis/rest/services/New_Fire_Districts/FeatureServer/2). Data last edited 9 Jul 2026, 12:38pm; layer metadata last edited 23 Oct 2026, 10:52am. | The [ArcGIS item](https://www.arcgis.com/sharing/rest/content/items/fd07baa8bc6a42ec9cd4066492101b2a) states no specific licence. | No change. All 14 districts are identical to `data/qld-fire-districts.json`. No newer fire-district layer was found among the same publisher's public items. |
| QLD council area boundaries | [QSpatial Local Government area boundaries](https://www.data.qld.gov.au/dataset/local-government-area-boundaries-queensland). Catalogue modified 28 Dec 2026, 2:19am. | CC BY 4.0 | Updated `data/qld-lgas.json` in the PR. Still 78 areas, with the same names and codes. Six boundaries differ slightly: Barcoo, Lockyer Valley, Longreach, Murweh, Quilpie and Winton. None of the 1,416 published QLD camps changes council. |
| QPWS estates | [QSpatial protected areas and forests layer](https://spatial-gis.information.qld.gov.au/arcgis/rest/services/Boundaries/AdminBoundariesFramework/FeatureServer/77). Latest cadastre date in the layer: 8 Dec 2026; latest gazette date: 30 Jul 2026. Related [catalogue series](https://www.data.qld.gov.au/dataset/protected-areas-of-queensland-series) modified 13 Apr 2026. | CC BY 4.0 (Queensland open data; related catalogue series) | Updated `data/qpws-estates.json` in the PR, from 1,010 to 1,012 entries. Added Keatings Lagoon National Park, Miara National Park, Waalmbaal Birri (Endeavour River) National Park (Cape York Peninsula Aboriginal Land), and Waymbuurr (Mount Cook) National Park (Cape York Peninsula Aboriginal Land). Removed Keatings Lagoon Conservation Park and Mount Cook National Park, which appear to have been superseded by those names. Great Sandy Conservation Park changed region from South East Queensland to Coastal and Islands. Boodjamulla and Endeavour River areas have larger geometry changes; many other areas differ only by tiny coordinate amounts. Two published QLD camps change their direct estate match: Upper Noosa River camping area 2 enters Great Sandy National Park, and Upper Noosa River camping area 4 leaves it (the site also matches estates within 100 m). |
| NSW tourism regions | Repo source: ABS ASGS Edition 3, Tourism Regions 2021. ABS ASGS Edition 4 (July 2026–June 2031) removed Tourism Regions from its non-ABS structures. [Tourism Research Australia 2026](https://www.tra.gov.au/en/profiles/tourism-regions-maps) allocation file last modified 17 Jun 2026, 5:03pm. | ABS: CC BY 4.0. TRA 2026: no licence stated on the TRA page or in the allocation file; Austrade disclaimer page returned 403. | Changed at TRA, not yet applied. TRA renamed Capital Country to Southern Tablelands (affects 19 SA2s in the allocation file) and moved Tumbarumba, Tumut and Tumut Surrounds from Snowy Mountains to Riverina. ABS map service returned HTTP 503, so the ABS layer itself could not be compared directly. Kept the existing ABS data pending a decision on switching source and confirming the TRA licence. |
| QLD tourism regions | Same ABS and TRA sources and dates as NSW. | Same as NSW. | Changed names at TRA, not yet applied. TRA 2026 uses "Capricorn Coast" where the repo uses "Capricorn", and "Queensland Country" where the repo uses "Southern Queensland Country". TRA's allocation file does not flag these two as 2026 changes, and boundary equivalence was not checked. ABS map service returned HTTP 503. |
| Official park website links, all states | Official agency sitemaps and pages, checked 1 Jan 2027, together with the 1 Jan 2027 early-morning monthly recheck (1:40–2:24am). | Links only. NSW park pages: CC BY 4.0; SA current park pages: CC BY 3.0 AU (as recorded in the repo); VIC Parks Victoria pages: facts only (repo notes). | 1,028 unique stored park links checked. All 280 rows (270 unique URLs) in `data/npws-park-links.csv` are in the current NSW sitemap. 102 of 120 Tasmanian rows are in its sitemap; all 17 unique Tasmanian URLs returned 200. All 80 SA links are in the SA sitemap. PR updates four NSW camp links that permanently redirect (301). |
| NSW towns and place points | [NSW Spatial Services Suburb layer](https://portal.spatial.nsw.gov.au/server/rest/services/NSW_Administrative_Boundaries_Theme_multiCRS/FeatureServer/2), latest feature update 23 Dec 2026, 11:49pm; [PlacePoint layer](https://portal.spatial.nsw.gov.au/server/rest/services/NSW_Features_of_Interest_Category_multiCRS/FeatureServer/1), latest feature update 19 Aug 2026, 11:38pm. | Creative Commons (official service metadata); repo records Suburb data as CC BY 4.0. | No change. 4,609 search places and 4,532 place points are identical. |
| QLD towns and place points | [QSpatial Locality boundaries](https://www.data.qld.gov.au/dataset/locality-boundaries-queensland), catalogue modified 29 Dec 2026, 2:19am; [Population centres](https://www.data.qld.gov.au/dataset/population-centres-queensland), catalogue modified 12 Mar 2026, 2:25am. | CC BY 4.0 | No change. 3,208 search places and 757 place points are identical. |
| SA towns | [GeoNames Australian download](https://download.geonames.org/export/dump/AU.zip), the source used by the repo (PR #53), published by GeoNames 31 Dec 2026, 1:49pm. Latest SA populated-place edits: 9 Dec 2026. GeoNames is the publisher of this dataset, not a government agency. | CC BY 4.0 | Updated `data/sa-towns.json` in the PR, from 1,825 to 1,826 places. Added Deepwater (population 12; classified as a hamlet, consistent with existing entries). Updated coordinates for 16 places, which moved by about 0.15–1.47 km; the new GeoNames coordinates have only three decimal places. No existing place disappeared. The 16 places: Goolwa Beach, Green Fields, Hewett, Longwood, Medindie Gardens, Outer Harbor, Para Vista, Salisbury North, Seacliff Park, Seaford Heights, Thebarton, Thorngate, Tusmore, Verdun, Wingfield, Woodville North. |
| TAS towns | [GeoNames Australian download](https://download.geonames.org/export/dump/AU.zip), published 31 Dec 2026, 1:49pm. Latest Tasmanian populated-place edit: 30 Aug 2026. | CC BY 4.0 | No change. All 812 places are present with the same coordinates, and there are no new places of the types included in the repo. |

### Park link redirects

Permanent redirects, updated through `data/manual-corrections-nsw.json`:
- Alum Creek Campground and Coxs River Camp Area: Six Foot walking track → https://www.nationalparks.nsw.gov.au/things-to-do/walking-tracks/six-foot-track
- Blue Waterholes campground → https://www.nationalparks.nsw.gov.au/visit-a-park/parks/high-plains-area (the redirect does not by itself say the campground is closed)
- Pinch River Camping Area → https://www.nationalparks.nsw.gov.au/camping-and-accommodation/campgrounds/pinch-river-moyangul-campground

Temporary redirects (302), left unchanged:
- VIC, Jamieson Creek Campground → official Great Ocean Road Authority page for the same campground.
- NSW, Ten Mile Hollow → the lower-case Ten Mile Hollow campground URL.

Blocked park sites still keep their existing links: 304 of 310 QPWS links and 114 of 116 Explore Outdoors Victoria links returned 403 in this morning's monthly recheck. Both hosts' robots files and sitemaps returned 403 today. Those links were not removed.

### Councils

Built a list of 382 councils: all council areas covering the five live states, including those with and without live camps. Camp locations came from a local build of origin/main. Only QLD council boundaries are stored in the repo, so the other states use official state government boundary layers (Vicmap Admin, NSW Spatial Services, Location SA and theLIST). Unincorporated areas and similar non-council areas were excluded.

| State | Councils | Councils with live camps | Done |
|---|---:|---:|---:|
| VIC | 79 | 53 | 0 |
| NSW | 128 | 107 | 0 |
| QLD | 78 | 60 | 0 |
| SA | 68 | 27 | 0 |
| TAS | 29 | 17 | 0 |

Camp counts can miss some camps near simplified coastlines or in excluded areas; every council is in the queue regardless.

- VIC: no councils scanned today; no new, removed or changed council camps recorded.
- NSW: no councils scanned today; park links updated as above.
- QLD: no councils scanned today; reference boundaries updated as above.
- SA: no councils scanned today; town list updated as above.
- TAS: no councils scanned today; no changes.

### Blocked or unavailable sources

- parks.qld.gov.au robots.txt and sitemap.xml: HTTP 403.
- www.exploreoutdoors.vic.gov.au robots.txt and sitemap.xml: HTTP 403.
- www.austrade.gov.au site disclaimer: HTTP 403.
- ABS map service (geo.abs.gov.au): HTTP 503.

No block was bypassed.

### Data changes

PR #174: https://github.com/nevillesouth-hue/campconditions/pull/174 (open, not merged). Four changed data files parsed successfully, and applying the NSW corrections produced the expected four website links. The full local build was stopped while waiting for the NSW NPWS reserves service.

### Status

2027-Q1 is not complete. Reference data: 10 of 10 checked (tourism regions remain on the existing data pending a decision). Councils: 0 of 382 done; 382 remain.

## 2 January 2027 — councils

Scope: VIC, NSW, QLD, SA and TAS. Hidden WA and NT were not included. Times are Melbourne time (AEDT, UTC+11). Baseline: origin/main d9535d9. All 10 requested reference datasets were completed on 1 January 2027 and were not repeated.

Today's batch was the first eight councils in the VIC queue. Seven of those were read; Benalla Rural City could not be read, so Boroondara City was checked instead. Benalla remains pending. Discovery used official council sitemaps, links, permitted site searches and web searches for official pages.

### VIC councils

- **Alpine Shire** (38 live camps in the saved council list): Council says camping is not allowed on Council land, except that there are designated camping areas within the Shire; the page does not name those areas. Myrtleford Recreation Reserve is still listed as a dump point at $5.00 for public use; Council still does not confirm camping there. No removal, closure or conflicting detail found. ([source 1](https://www.alpineshire.vic.gov.au/community-services/local-law/amenity-public-health-safety), [source 2](https://www.alpineshire.vic.gov.au/residents-ratepayers/waste-recycling/dump-points))
- **Ararat Rural City** (13 live camps in the saved council list): Willaura Recreation Reserve is still described as having room to camp. Green Hill Lake Development Board still describes free camping with donations welcome; Council's 2025 statement confirms it manages Green Hill Lake. No removal, closure or conflicting detail found. ([source 1](https://www.ararat.vic.gov.au/community/townships/willaura), [source 2](https://www.ararat.vic.gov.au/lake-bolac), [source 3](https://www.ararat.vic.gov.au/community/townships/pomonal), [source 4](https://greenhilllake.com.au/))
  - Possible addition for review, not currently in our VIC data: **Lake Bolac Caravan Park**. Listed by Council at 115 Frontage Road, Lake Bolac. [Council page](https://www.ararat.vic.gov.au/lake-bolac)
  - Possible addition for review, not currently in our VIC data: **Lake Fyans Holiday Park**. Listed by Council at 650 Mokepilly Road, Pomonal. [Council page](https://www.ararat.vic.gov.au/community/townships/pomonal)
  - Possible addition for review, not currently in our VIC data: **Grampians Paradise Camping & Caravan Parkland**. Listed by Council at 443 Long Gully Road, Pomonal. [Council page](https://www.ararat.vic.gov.au/community/townships/pomonal)
- **Ballarat City** (3 live camps in the saved council list): Council still describes a free campsite at Lake Burrumbeet, consistent with our existing Lake Burrumbeet listings. Its local law requires a permit to camp on Council land or roads outside registered caravan parks or camping areas. No removal, closure or conflicting detail found. ([source 1](https://www.ballarat.vic.gov.au/community/recreation/parks-and-sportsgrounds/lake-burrumbeet), [source 2](https://www.ballarat.vic.gov.au/sites/default/files/2019-03/community_local_law_2017_1.pdf))
- **Banyule City** (0 live camps in the saved council list): Community Local Law 2025 requires a permit to camp on a road or Council land. No Council-listed free camp or RV stopover was found; we have no live camps here. No removal, closure or conflicting detail found. ([source 1](https://www.banyule.vic.gov.au/files/assets/public/v/2/_operating-images-amp-docs/documents/community-local-law-2025.pdf))
- **Bass Coast Shire** (1 live camp in the saved council list): Camping is allowed in a licensed caravan park or camping grounds; camping elsewhere may require a permit. Council states there are no approved waste dump points in Bass Coast Shire. No removal, closure or conflicting detail found. ([source 1](https://www.basscoast.vic.gov.au/Living-in-Bass-Coast/Permits/Camping-Permits))
- **Baw Baw Shire** (30 live camps in the saved council list): Erica Caravan Park is still listed with powered and unpowered camping sites. Council also lists Glen Cromie Caravan Park and the Rawson RV parking area. The Rawson page describes a place for RV tourists to stop but does not say overnight camping is allowed. No removal, closure or conflicting detail found. ([source 1](https://www.bawbawshire.vic.gov.au/Local-Directory/Erica-Caravan-Park), [source 2](https://www.bawbawshire.vic.gov.au/Parks-and-Playgrounds/Glen-Cromie-Caravan-Park), [source 3](https://www.bawbawshire.vic.gov.au/About-Council/Major-Projects/Completed-Projects/Rawson-Skate-Park-and-RV-Parking-Area))
  - Possible addition for review, not currently in our VIC data: **Glen Cromie Caravan Park**. Council page gives the address 850 Main Neerim Road, Drouin West, and coordinates -38.0746082, 145.8934624; the page itself mainly lists park facilities. [Council page](https://www.bawbawshire.vic.gov.au/Parks-and-Playgrounds/Glen-Cromie-Caravan-Park)
- **Bayside City** (0 live camps in the saved council list): A permit is required to camp on Council land or a road. Bayside publishes Community Local Law 2026; no Council-listed free camp or RV stopover was found. We have no live camps here. No removal, closure or conflicting detail found. ([source 1](https://www.bayside.vic.gov.au/council/community-local-law/community-local-law-council-land-and-roads))
- **Boroondara City** (0 live camps in the saved council list): No camping, caravan or RV listing appeared in the Council sitemap. Parks and reserves and parking pages did not identify a camping area or RV stopover; we have no live camps here. The Amenity Local Law PDF was not downloaded because robots.txt disallows it. No removal, closure or conflicting detail found. ([source 1](https://www.boroondara.vic.gov.au/explore-boroondara/parks-and-reserves), [source 2](https://www.boroondara.vic.gov.au/services/streets-roads-and-parking/parking-and-road-rules))
- **Benalla Rural City** (17 live camps): not completed. The official site failed TLS certificate verification on the initial request and on retry. Existing data retained.

The four possible additions are caravan parks or holiday parks. They were not added because Council pages do not establish whether they fit the site's inclusion rules, and most do not give coordinates.

### Other states

NSW, QLD, SA and TAS: no councils scanned today.

### Fingerprints

Saved 29 council page fingerprints (25 new, 4 existing), plus the failed Benalla attempt. The four existing council or operator pages checked again had the same hashes as the monthly recheck. Boroondara's pages are fingerprinted with the shared extractor, which captures only "Skip to main content" on that site; their actual main content was read separately.

### Blocked or unavailable sources

- www.benalla.vic.gov.au: TLS certificate verification failed.
- alp-dev.symphony3.com: development-host document linked by Alpine Shire failed TLS; the same local law was read from alpineshire.vic.gov.au.
- Two supplementary document-hosting sites linked by Bass Coast and Ballarat returned 403 for robots.txt. Bass Coast's local law was read from its own council domain.
- Boroondara Amenity Local Law PDF: not requested because robots.txt disallows it.

No block was bypassed.

### Data changes

No site data changes today, so no PR and no pending site-change row were created.

### Status

| State | Councils | Done | Remaining |
|---|---:|---:|---:|
| VIC | 79 | 8 | 71 |
| NSW | 128 | 0 | 128 |
| QLD | 78 | 0 | 78 |
| SA | 68 | 0 | 68 |
| TAS | 29 | 0 | 29 |

2027-Q1 is not complete. Reference data: 10 of 10 checked. Councils: 8 of 382 done; 374 remain. The tourism-region decision noted on 1 January 2027 is still outstanding.
