# Blocked sources

Pages the monthly recheck and quarterly rescan could not read. Rule: **never bypass a block.** No browser tricks, no challenge solving, no proxies, no alternate hosts. A plain request is retried each run, and a page that starts working moves back into the normal fingerprint list.

Rewritten 2 Dec 2026 (AEDT) from the December recheck: every page was fetched once on 1 Dec, and every page that was blocked or failed was retried once with a plain request on 2 Dec. Status shown is the 2 Dec result. Full per-URL results are in council-fingerprints.json.

## Summary (after the 2 Dec retry)

| State | Blocked (403/challenge) | Unreachable (TLS, 5xx, 202, 520) | Broken (404/400) | Recovered on retry |
|---|---|---|---|---|
| VIC | 77 | 7 | 4 | 15 |
| NSW | 21 | 10 | 9 | 9 |
| QLD | 174 | 12 | 14 | 48 |
| SA | 1 | 3 | 2 | 0 |
| TAS | 0 | 0 | 0 | 0 |

## Victoria

### Blocked (77)

- https://forrestholidaypark.com.au/ (403) - camps: w280672060
- https://forrestholidaypark.com.au/accommodation/caravanning-camping/ (403) - camps: w280672060
- https://www.buloke.vic.gov.au/contract-no-c129-2024/25 (403) - camps: n1808392100
- https://www.exploreoutdoors.vic.gov.au/activities/camping/ah-youngs-campground (403) - camps: dv:120028
- https://www.exploreoutdoors.vic.gov.au/activities/camping/andersons-campground (403) - camps: dv:5674
- https://www.exploreoutdoors.vic.gov.au/activities/camping/annya-campground-walk (403) - camps: dv:1525
- https://www.exploreoutdoors.vic.gov.au/activities/camping/avondale-gardens (403) - camps: dv:80006
- https://www.exploreoutdoors.vic.gov.au/activities/camping/bentley-plain (403) - camps: dv:4794
- https://www.exploreoutdoors.vic.gov.au/activities/camping/berrookcampground (403) - camps: dv:203508
- https://www.exploreoutdoors.vic.gov.au/activities/camping/big-pats-recreation-area (403) - camps: dv:4213
- https://www.exploreoutdoors.vic.gov.au/activities/camping/blue-gum-flat (403) - camps: dv:8201
- https://www.exploreoutdoors.vic.gov.au/activities/camping/blue-pool-campground (403) - camps: dv:6145
- https://www.exploreoutdoors.vic.gov.au/activities/camping/brodies-campground (403) - camps: dv:1939
- https://www.exploreoutdoors.vic.gov.au/activities/camping/buckland-valley-camping (403) - camps: dv:120658
- https://www.exploreoutdoors.vic.gov.au/activities/camping/bullocky-creek (403) - camps: dv:120359
- https://www.exploreoutdoors.vic.gov.au/activities/camping/carters-mill (403) - camps: dv:4607
- https://www.exploreoutdoors.vic.gov.au/activities/camping/chaffe-camp (403) - camps: dv:1429
- https://www.exploreoutdoors.vic.gov.au/activities/camping/cheynes-bridge (403) - camps: dv:10342
- https://www.exploreoutdoors.vic.gov.au/activities/camping/chinamans-campground (403) - camps: dv:2434
- https://www.exploreoutdoors.vic.gov.au/activities/camping/delatite-arm (403) - camps: dv:120523, dv:120528, dv:120534, dv:120543
- https://www.exploreoutdoors.vic.gov.au/activities/camping/ditchfield-camp (403) - camps: dv:2243
- https://www.exploreoutdoors.vic.gov.au/activities/camping/doctors-creek-reserve-campground (403) - camps: dv:30118
- https://www.exploreoutdoors.vic.gov.au/activities/camping/federal-mill (403) - camps: dv:4480
- https://www.exploreoutdoors.vic.gov.au/activities/camping/fergusons-campsite (403) - camps: dv:2568
- https://www.exploreoutdoors.vic.gov.au/activities/camping/flat-spur-campground (403) - camps: dv:203364
- https://www.exploreoutdoors.vic.gov.au/activities/camping/frenchmans-creek-campground (403) - camps: dv:1165
- https://www.exploreoutdoors.vic.gov.au/activities/camping/froam (403) - camps: dv:6281
- https://www.exploreoutdoors.vic.gov.au/activities/camping/goonans-hut (403) - camps: dv:6031
- https://www.exploreoutdoors.vic.gov.au/activities/camping/grannys-flat (403) - camps: dv:4697
- https://www.exploreoutdoors.vic.gov.au/activities/camping/grays (403) - camps: dv:120364
- https://www.exploreoutdoors.vic.gov.au/activities/camping/hammonds-road-north-campground (403) - camps: dv:20687
- https://www.exploreoutdoors.vic.gov.au/activities/camping/harrops-flat (403) - camps: dv:8379
- https://www.exploreoutdoors.vic.gov.au/activities/camping/henrys-campsite (403) - camps: dv:2574
- https://www.exploreoutdoors.vic.gov.au/activities/camping/holding-paddock-campground (403) - camps: dv:205354
- https://www.exploreoutdoors.vic.gov.au/activities/camping/horse-shoe-lagoon (403) - camps: dv:4557
- https://www.exploreoutdoors.vic.gov.au/activities/camping/horseshoe-bend-campground (403) - camps: dv:1463
- https://www.exploreoutdoors.vic.gov.au/activities/camping/huggetts-crossing (403) - camps: dv:6096
- https://www.exploreoutdoors.vic.gov.au/activities/camping/jack-swasbrick-campground (403) - camps: dv:201838
- https://www.exploreoutdoors.vic.gov.au/activities/camping/james-reserve (403) - camps: dv:4620
- https://www.exploreoutdoors.vic.gov.au/activities/camping/jim-bullock (403) - camps: dv:1465
- https://www.exploreoutdoors.vic.gov.au/activities/camping/junction-hut (403) - camps: dv:5711
- https://www.exploreoutdoors.vic.gov.au/activities/camping/kendalls-campground (403) - camps: dv:1286
- https://www.exploreoutdoors.vic.gov.au/activities/camping/knockwood-reserve (403) - camps: dv:5344
- https://www.exploreoutdoors.vic.gov.au/activities/camping/latrobe-river-campground (403) - camps: dv:4358
- https://www.exploreoutdoors.vic.gov.au/activities/camping/meringtons-campground (403) - camps: dv:5719
- https://www.exploreoutdoors.vic.gov.au/activities/camping/mountain-dam (403) - camps: dv:1922
- https://www.exploreoutdoors.vic.gov.au/activities/camping/mugwamp-hut (403) - camps: dv:9964
- https://www.exploreoutdoors.vic.gov.au/activities/camping/new-ada-no2-mill (403) - camps: dv:9001
- https://www.exploreoutdoors.vic.gov.au/activities/camping/new-chum-campground (403) - camps: dv:205362
- https://www.exploreoutdoors.vic.gov.au/activities/camping/number-one-camp (403) - camps: dv:9055
- https://www.exploreoutdoors.vic.gov.au/activities/camping/ollies-jump-up (403) - camps: dv:6105
- https://www.exploreoutdoors.vic.gov.au/activities/camping/owens-hill (403) - camps: dv:8371
- https://www.exploreoutdoors.vic.gov.au/activities/camping/richards (403) - camps: dv:2136
- https://www.exploreoutdoors.vic.gov.au/activities/camping/rocklands-reservoir-camping (403) - camps: dv:9967
- https://www.exploreoutdoors.vic.gov.au/activities/camping/rocky-ned-campground (403) - camps: dv:203813, dv:203814
- https://www.exploreoutdoors.vic.gov.au/activities/camping/sawpit (403) - camps: dv:1656
- https://www.exploreoutdoors.vic.gov.au/activities/camping/sec-campground (403) - camps: dv:9967
- https://www.exploreoutdoors.vic.gov.au/activities/camping/shippens-flat (403) - camps: dv:120027
- https://www.exploreoutdoors.vic.gov.au/activities/camping/skipworth-reserve (403) - camps: dv:30104
- https://www.exploreoutdoors.vic.gov.au/activities/camping/smiths-bridge (403) - camps: dv:9963
- https://www.exploreoutdoors.vic.gov.au/activities/camping/south-maintongoon (403) - camps: dv:120573
- https://www.exploreoutdoors.vic.gov.au/activities/camping/starlings-gap (403) - camps: dv:4221
- https://www.exploreoutdoors.vic.gov.au/activities/camping/store-point-hut (403) - camps: dv:6022
- https://www.exploreoutdoors.vic.gov.au/activities/camping/stringybark-campground (403) - camps: dv:4671
- https://www.exploreoutdoors.vic.gov.au/activities/camping/tanners-road-campground (403) - camps: dv:20697
- https://www.exploreoutdoors.vic.gov.au/activities/camping/taylors (403) - camps: dv:8386
- https://www.exploreoutdoors.vic.gov.au/activities/camping/the-island (403) - camps: dv:208528
- https://www.exploreoutdoors.vic.gov.au/activities/camping/the-mill (403) - camps: dv:120243
- https://www.exploreoutdoors.vic.gov.au/activities/camping/toorongo-falls (403) - camps: dv:5585
- https://www.exploreoutdoors.vic.gov.au/activities/camping/turkey-neck (403) - camps: dv:203746
- https://www.exploreoutdoors.vic.gov.au/activities/camping/vennells-campground (403) - camps: dv:1147
- https://www.exploreoutdoors.vic.gov.au/activities/camping/waanyarra-recreation-site (403) - camps: dv:3546
- https://www.exploreoutdoors.vic.gov.au/activities/camping/walindjerri-redwoods-campground (403) - camps: dv:206286
- https://www.exploreoutdoors.vic.gov.au/activities/camping/yacakandandah-creek-campground-9 (403) - camps: dv:120236
- https://www.exploreoutdoors.vic.gov.au/activities/camping/yackandandah-creek-camping (403) - camps: dv:120221, dv:120228, dv:120229, dv:120241
- https://www.exploreoutdoors.vic.gov.au/activities/camping/yurluk-campground (403) - camps: dv:205363
- https://www.surfsidepark.com.au/ (403) - camps: w105278879

### Unreachable (7)

- http://www.karnkendi.pcsa.org.au/ (500) - camps: n8042117285
- http://www.shorehamforeshorereserve.com.au/ (500) - camps: n1808394541
- https://greatershepparton.com.au/assets/files/documents/tourism/venues/tatura_park/Tatura_Park_-_Hire_Charges_2025-2026.pdf (SSLError: HTTPSConnectionPool(host='grea) - camps: w283066583
- https://mansfieldshow.com.au/ (202) - camps: w200373284
- https://parkweb.vic.gov.au/explore/parks/french-island-national-park/things-to-do/fairhaven (SSLError: HTTPSConnectionPool(host='park) - camps: w242167583
- https://parkweb.vic.gov.au/explore/parks/mount-granya-state-park/things-to-do/cottontree-creek (SSLError: HTTPSConnectionPool(host='park) - camps: n1808392755
- https://sheppandgv.com.au/listing/tatura-rv-rest-stop-1126 (SSLError: HTTPSConnectionPool(host='shep) - camps: new:tatura-rv-rest-stop

### Broken (page gone or moved without redirect) (4)

- https://spatial.infrastructure.gov.au/server/rest/services/Hosted/RADAR_Curated_Prod_restareas/FeatureServer/1 (National Formal Rest Area dataset, VIC state data) (400) - camps: n12401266301, n13028144118, n1808391662, n1808391673
- https://visitgreaterhamilton.com.au/wp-content/uploads/2024/05/Southern-Grampians-Caravan-and-Camping-Guide.pdf (404) - camps: n1808391736
- https://www.colacotway.vic.gov.au/News-media/Forrest-Holiday-Park-re-opens-ahead-of-June-long-weekend (404) - camps: w280672060
- https://www.visitsoutherngrampians.com.au/sites-settings-the-ultimate-caravan-camping-guidefor-the-southern-grampians/ (404) - camps: n1808392048, n316599253

### Recovered on the 2 Dec retry (15), now in the fingerprint list

- https://www.exploreoutdoors.vic.gov.au/activities/camping/black-flat
- https://www.exploreoutdoors.vic.gov.au/activities/camping/bull-creek-campground
- https://www.exploreoutdoors.vic.gov.au/activities/camping/checking-station
- https://www.exploreoutdoors.vic.gov.au/activities/camping/coopers-creek
- https://www.exploreoutdoors.vic.gov.au/activities/camping/dandos-campground
- https://www.exploreoutdoors.vic.gov.au/activities/camping/dermodys-campground
- https://www.exploreoutdoors.vic.gov.au/activities/camping/firth-park
- https://www.exploreoutdoors.vic.gov.au/activities/camping/glendinning
- https://www.exploreoutdoors.vic.gov.au/activities/camping/jorgenson-hut
- https://www.exploreoutdoors.vic.gov.au/activities/camping/lightning-creek-campground
- https://www.exploreoutdoors.vic.gov.au/activities/camping/parkers-flat
- https://www.exploreoutdoors.vic.gov.au/activities/camping/running-creek
- https://www.exploreoutdoors.vic.gov.au/activities/camping/stockmans-campground
- https://www.exploreoutdoors.vic.gov.au/activities/camping/two-mile-creek
- https://www.exploreoutdoors.vic.gov.au/activities/camping/yackandandah-creek-campground-7

## New South Wales

### Blocked (21)

- https://balranald.nsw.gov.au/businesses/homebush-hotel-caravan-backpacker-accommodation/ (403) - camps: n1811178965
- https://www.dpi.nsw.gov.au/forests/locations/tallaganda (403) - camps: w40480404
- https://www.forestrycorporation.com.au/visit/forests/bago-state-forest (403) - camps: w1054684124
- https://www.forestrycorporation.com.au/visit/forests/barrington-tops (403) - camps: w405985967
- https://www.forestrycorporation.com.au/visit/forests/belanglo-state-forest (403) - camps: w1348652085
- https://www.forestrycorporation.com.au/visit/forests/bodalla-state-forest (403) - camps: w385238214
- https://www.forestrycorporation.com.au/visit/forests/campbells-island-state-forest (403) - camps: n1811163872
- https://www.forestrycorporation.com.au/visit/forests/chichester-state-forest-telegherry-river (403) - camps: w674855005, w674855006, w674855008, w674855010
- https://www.forestrycorporation.com.au/visit/forests/chichester-telegherry (403) - camps: w674855005, w674855006, w674855008, w674855010
- https://www.forestrycorporation.com.au/visit/forests/heaton-state-forest (403) - camps: w84727278
- https://www.forestrycorporation.com.au/visit/forests/kerewong (403) - camps: w614188701
- https://www.forestrycorporation.com.au/visit/forests/kerewong-state-forest (403) - camps: w614188701
- https://www.forestrycorporation.com.au/visit/forests/koondrook-state-forest (403) - camps: n1811181490
- https://www.forestrycorporation.com.au/visit/forests/mount-boss (403) - camps: w462465967
- https://www.forestrycorporation.com.au/visit/forests/mount-boss-state-forest (403) - camps: w462465967
- https://www.forestrycorporation.com.au/visit/forests/olney-state-forest (403) - camps: n1966069788, n3844014119, w362494219, w381160902
- https://www.forestrycorporation.com.au/visit/forests/wingello-state-forest (403) - camps: w395053759
- https://www.forestrycorporation.com.au/visiting/forests/styx-river-state-forest (403) - camps: n6173926785
- https://www.waternsw.com.au/nsw-dams/regional-nsw-dams/chaffey-dam (403) - camps: n4333617442
- https://www.waternsw.com.au/nsw-dams/regional-nsw-dams/split-rock-dam (403) - camps: n1811177104, n8444982326
- https://www.waternsw.com.au/supply/visit/bendeela-recreational-area (403) - camps: w97173128

### Unreachable (10)

- http://www.coolamon.nsw.gov.au/s/DAS-FOR-2025-g5h2.pdf (500) - camps: n8428297774
- https://blayneytouristpark.com.au/rooms-2/ (202) - camps: n1811162893
- https://gleninnesshowground.com/showground-camping/ (202) - camps: n4241002989
- https://huntervalleyvisitorcentre.com.au/businesses/detail/mcnamara-park-rest-area/ (SSLError: HTTPSConnectionPool(host='hunt) - camps: w498862737
- https://visitweddin.com.au/things-to-do/caravan-camping/ (520) - camps: n13538571286, w1544738178
- https://www.bmtp.com.au/katoomba-falls.html (SSLError: HTTPSConnectionPool(host='www.) - camps: w271446759
- https://www.orange.nsw.gov.au/showground (520) - camps: w38103443
- https://www.orange.nsw.gov.au/showground/ (520) - camps: w38103443
- https://www.orange.nsw.gov.au/site/scoutcamp (520) - camps: n7824468656
- https://www.shoalhaven.bookable.net.au (SSLError: HTTPSConnectionPool(host='www.) - camps: n8379725809

### Broken (page gone or moved without redirect) (9)

- https://visitbrewarrina.com.au/goodooga-artesian-baths-camping/ (404) - camps: n14246927146
- https://www.forestrycorporation.com.au/visit/forests/chichester (404) - camps: w631574150, w631574151, w631574152, w631574153
- https://www.forestrycorporation.com.au/visit/forests/coopernook (404) - camps: w675579702
- https://www.jingellic.org.au/camping (404) - camps: n12673939679
- https://www.kyogle.nsw.gov.au/recreation-community/community-facilities/bonalbo-caravan-park/ (404) - camps: n1811162975
- https://www.nambucca.nsw.gov.au/files/assets/public/v/2/community/nambucca-facilities-and-maps/gumma-brochure-february-2026.pdf (404) - camps: w1430442089
- https://www.snowymonaro.nsw.gov.au/947/Nimmitabel-Caravan-Park (404) - camps: w692665174
- https://www.snowyvalleys.nsw.gov.au/Community/Community-Venues-Parks-Recreation/Parks-Gardens/Find-You-Local-Park/Batlow-Showgrounds (404) - camps: w361094923
- https://www.yassvalley.nsw.gov.au/our-community/experience-yass-valley/yass-caravan-park/ (404) - camps: w87323612

### Recovered on the 2 Dec retry (9), now in the fingerprint list

- https://visitwagga.com/discover/seendo/product?productId=5aa211c20995eedc735cbd04
- https://www.forestrycorporation.com.au/visit/forests/barrington-tops-state-forest
- https://www.forestrycorporation.com.au/visit/forests/chichester-state-forest-allyn-river
- https://www.forestrycorporation.com.au/visit/forests/vittoria-state-forest
- https://www.forestrycorporation.com.au/visit/forests?camping=Yes
- https://www.forestrycorporation.com.au/visiting/forests/girard-state-forest
- https://www.waternsw.com.au/nsw-dams/regional-nsw-dams/copeton-dam
- https://www.waternsw.com.au/nsw-dams/regional-nsw-dams/pindari-dam
- https://www.waternsw.com.au/supply/visit/chaffey-dam

## Queensland

### Blocked (174)

- https://douglas.qld.gov.au/camping-grounds-caravan-parks/ (403) - camps: n1811205110
- https://parks.des.qld.gov.au/parks/bribie-island/camping/mission-point (403) - camps: n8617034405, n8638792904
- https://parks.des.qld.gov.au/parks/brooyar/camping/glastonbury-creek (403) - camps: w996739241
- https://parks.des.qld.gov.au/parks/culgoa-floodplain/camping/nebine-creek (403) - camps: n7940167827
- https://parks.des.qld.gov.au/parks/deepwater/camping/middle-rock (403) - camps: n8912471566
- https://parks.des.qld.gov.au/parks/deepwater/camping/wreck-rock (403) - camps: n8912446859
- https://parks.qld.gov.au/parks/apudthama/camping/south-jardine-river (403) - camps: 111009000001136
- https://parks.qld.gov.au/parks/apudthama/camping/ussher-point (403) - camps: 111009000001138
- https://parks.qld.gov.au/parks/bartle-frere/camping/bartle-frere-camping (403) - camps: 111009000001172
- https://parks.qld.gov.au/parks/beerburrum-beerwah/camping/coochin-creek (403) - camps: 111009000001490
- https://parks.qld.gov.au/parks/benarkin/camping/emu-creek (403) - camps: 111009000001523
- https://parks.qld.gov.au/parks/blackbraes/camping/moonstone (403) - camps: 111009000001225
- https://parks.qld.gov.au/parks/blackdown-tableland/camping/munall (403) - camps: 111009000001361
- https://parks.qld.gov.au/parks/boodjamulla-lawn-hill/camping/lawn-hill-gorge-trailer (403) - camps: 111009000001232
- https://parks.qld.gov.au/parks/bowling-green-bay/camping/mount-elliot-remote (403) - camps: 111009000001236
- https://parks.qld.gov.au/parks/bribie-island/camping/poverty-creek (403) - camps: 111009000001494
- https://parks.qld.gov.au/parks/broad-sound-islands/camping/hexham-island (403) - camps: 111009000001298
- https://parks.qld.gov.au/parks/broad-sound-islands/camping/high-peak-island (403) - camps: 111009000001297
- https://parks.qld.gov.au/parks/bunya-mountains/camping/westcott (403) - camps: 111009000001525
- https://parks.qld.gov.au/parks/burrum-coast/camping/kinkuna-section (403) - camps: 111009000001387
- https://parks.qld.gov.au/parks/byfield/camping/nine-mile-melaleuca (403) - camps: 111009000001351
- https://parks.qld.gov.au/parks/byfield/camping/water-park-point-headland-scouts (403) - camps: 111009000001354
- https://parks.qld.gov.au/parks/cape-hillsborough/camping/smalleys-beach (403) - camps: 111009000001279
- https://parks.qld.gov.au/parks/cape-palmerston/camping/cape-palmerston (403) - camps: 111009000001296
- https://parks.qld.gov.au/parks/cape-palmerston/camping/windmill-bay (403) - camps: 111009000001295
- https://parks.qld.gov.au/parks/carnarvon-great-walk/camping/big-bend-walkers (403) - camps: 111009000001330
- https://parks.qld.gov.au/parks/carnarvon-great-walk/camping/consuelo (403) - camps: 111009000001338
- https://parks.qld.gov.au/parks/carnarvon-mount-moffatt/camping/top-moffatt-mount-moffatt (403) - camps: 111009000001333
- https://parks.qld.gov.au/parks/cathu/camping/jaxut (403) - camps: 111009000001285
- https://parks.qld.gov.au/parks/conondale/camping/booloumba-creek-4 (403) - camps: 111009000001486
- https://parks.qld.gov.au/parks/conway/camping/bloodwood (403) - camps: 111009000001267
- https://parks.qld.gov.au/parks/conway/camping/repulse-creek (403) - camps: 111009000001266
- https://parks.qld.gov.au/parks/conway/camping/swamp-bay (403) - camps: 111009000001256
- https://parks.qld.gov.au/parks/cooloola/camping/freshwater (403) - camps: 111009000001449
- https://parks.qld.gov.au/parks/cooloola/camping/poverty-point-cooloola (403) - camps: 111009000001448
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-1 (403) - camps: 111009000001452
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-2 (403) - camps: 111009000001453
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-3 (403) - camps: 111009000001456
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-4 (403) - camps: 111009000001457
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-5 (403) - camps: 111009000001458
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-13 (403) - camps: 111009000001462
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-15 (403) - camps: 111009000001461
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-2 (403) - camps: 111009000001470
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-4 (403) - camps: 111009000001468
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-5 (403) - camps: 111009000001467
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-8 (403) - camps: 111009000001464
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-9 (403) - camps: 111009000001463
- https://parks.qld.gov.au/parks/crows-nest/camping/crows-nest-falls (403) - camps: 111009000001614
- https://parks.qld.gov.au/parks/culgoa-floodplain/camping/redbank-hut (403) - camps: 111009000001325
- https://parks.qld.gov.au/parks/currawinya/camping/ourimperee-waterhole (403) - camps: 111009000001323
- https://parks.qld.gov.au/parks/currawinya/camping/pump-hole (403) - camps: 111009000001321
- https://parks.qld.gov.au/parks/daguilar/camping/dundas-road-remote (403) - camps: 111009000001513
- https://parks.qld.gov.au/parks/daguilar/camping/light-line-remote (403) - camps: 111009000001512
- https://parks.qld.gov.au/parks/daguilar/camping/neurum-creek (403) - camps: 111009000001521
- https://parks.qld.gov.au/parks/daguilar/camping/scrub-road-remote (403) - camps: 111009000001511
- https://parks.qld.gov.au/parks/daintree/camping/noah-beach (403) - camps: 111009000001154
- https://parks.qld.gov.au/parks/dalrymple/camping/burdekin-river (403) - camps: 111009000001227
- https://parks.qld.gov.au/parks/danbulla/camping/curri-curri (403) - camps: 111009000001160
- https://parks.qld.gov.au/parks/danbulla/camping/downfall-creek (403) - camps: 111009000000880
- https://parks.qld.gov.au/parks/danbulla/camping/platypus (403) - camps: 111009000000883
- https://parks.qld.gov.au/parks/danbulla/camping/school-point (403) - camps: 111009000001161
- https://parks.qld.gov.au/parks/dryander/camping/grimston-point (403) - camps: 111009000001248
- https://parks.qld.gov.au/parks/eurimbula/camping/rodds-peninsula (403) - camps: 111009000001374
- https://parks.qld.gov.au/parks/expedition/camping/starkvale (403) - camps: 111009000001340
- https://parks.qld.gov.au/parks/family-islands/camping/coombe-island (403) - camps: 111009000001189
- https://parks.qld.gov.au/parks/family-islands/camping/dunk-island-camping-area (403) - camps: 111009000001187
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/ben-ewa-camping-area (403) - camps: 111009000001504
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/north-east-camping-zone (403) - camps: 111009000001502
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/north-point-trailer-site-camping-area (403) - camps: 111009000001497
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/south-west-camping-zone (403) - camps: 111009000001507
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/yellow-patch-camping-zone (403) - camps: 111009000001499
- https://parks.qld.gov.au/parks/girraween/camping/castle-rock-trailer (403) - camps: 111009000001593
- https://parks.qld.gov.au/parks/girraween/camping/dingo-swamp-remote (403) - camps: 111009000001591
- https://parks.qld.gov.au/parks/girraween/camping/haydens-flat-remote (403) - camps: 111009000001592
- https://parks.qld.gov.au/parks/girraween/camping/haydens-ridge-remote (403) - camps: 111009000001590
- https://parks.qld.gov.au/parks/girraween/camping/northern-management-trail-remote (403) - camps: 111009000001597
- https://parks.qld.gov.au/parks/girraween/camping/wallangarra-ridge-remote (403) - camps: 111009000001589
- https://parks.qld.gov.au/parks/gloucester-island/camping/bona-bay (403) - camps: 111009000001240
- https://parks.qld.gov.au/parks/goodedulla/camping/the-palms (403) - camps: 111009000001360
- https://parks.qld.gov.au/parks/goodedulla/camping/wadlows-yards (403) - camps: 111009000001358
- https://parks.qld.gov.au/parks/goold-island/camping/wilderness-cove (403) - camps: 111009000001197
- https://parks.qld.gov.au/parks/great-walks-conondale-range/camping/summer-falls-walkers (403) - camps: 111009000001483
- https://parks.qld.gov.au/parks/great-walks-conondale-range/camping/tallowwood-walkers (403) - camps: 111009000001488
- https://parks.qld.gov.au/parks/great-walks-cooloola/camping/brahminy-walkers (403) - camps: 111009000001474
- https://parks.qld.gov.au/parks/great-walks-cooloola/camping/kauri-walkers (403) - camps: 111009000001451
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/jabiru-swamp (403) - camps: 111009000001430
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/lake-benaroon (403) - camps: 111009000001426
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/valley-of-the-giants (403) - camps: 111009000001410
- https://parks.qld.gov.au/parks/great-walks-mackay-highlands/camping/moonlight-dam-walkers (403) - camps: 111009000001293
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-juwun-jabal/camping/herbert-river (403) - camps: 111009000001212
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-wallaman/camping/pack-trail-walkers (403) - camps: 111009000001213
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-wallaman/camping/yamanie (403) - camps: 111009000001211
- https://parks.qld.gov.au/parks/hell-hole-gorge/camping/powell-creek-camping-area (403) - camps: 111009000001315
- https://parks.qld.gov.au/parks/hinchinbrook/camping/banksia-bay (403) - camps: 111009000001203
- https://parks.qld.gov.au/parks/hinchinbrook/camping/north-macushla (403) - camps: 111009000001199
- https://parks.qld.gov.au/parks/hinchinbrook/camping/sea-kayaking (403) - camps: 111009000001202
- https://parks.qld.gov.au/parks/hinchinbrook/camping/south-macushla (403) - camps: 111009000001198
- https://parks.qld.gov.au/parks/hinchinbrook/camping/south-zoe-bay (403) - camps: 111009000001206
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/dorrigo-south-camping-area (403) - camps: 111009000001446
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/mv-beagle-camping-area (403) - camps: 111009000001443
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/pelican-bay (403) - camps: 111009000001447
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/ss-dorrigo-camping-area (403) - camps: 111009000001445
- https://parks.qld.gov.au/parks/isla-gorge/camping/isla-gorge (403) - camps: 111009000001343
- https://parks.qld.gov.au/parks/keppel-bay-islands/camping/humpy-island (403) - camps: 111009000001364
- https://parks.qld.gov.au/parks/keppel-bay-islands/camping/middle-island (403) - camps: 111009000001363
- https://parks.qld.gov.au/parks/keppel-bay-islands/camping/pelican-island (403) - camps: 111009000001365
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-2 (403) - camps: 111009000001419
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-3 (403) - camps: 111009000001412
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-7 (403) - camps: 111009000001433
- https://parks.qld.gov.au/parks/kgari-fraser/camping/bowarrady-creek (403) - camps: 111009000001403
- https://parks.qld.gov.au/parks/kgari-fraser/camping/central-station-tent (403) - camps: 111009000001417
- https://parks.qld.gov.au/parks/kgari-fraser/camping/dundubara-tent (403) - camps: 111009000001434
- https://parks.qld.gov.au/parks/kgari-fraser/camping/eli-camping-area-fenced (403) - camps: 111009000001439
- https://parks.qld.gov.au/parks/kgari-fraser/camping/moon-point (403) - camps: 111009000001407
- https://parks.qld.gov.au/parks/kgari-fraser/camping/one-tree-camping-area-fenced (403) - camps: 111009000001420
- https://parks.qld.gov.au/parks/kgari-fraser/camping/ungowa-trailer (403) - camps: 111009000001428
- https://parks.qld.gov.au/parks/kgari-fraser/camping/waddy-point-beachfront-tent (403) - camps: 111009000001395
- https://parks.qld.gov.au/parks/kgari-fraser/camping/waddy-point-beachfront-trailer (403) - camps: 111009000001393
- https://parks.qld.gov.au/parks/kgari-fraser/camping/waddy-point-top-trailer (403) - camps: 111009000001394
- https://parks.qld.gov.au/parks/kgari-fraser/camping/wongai-camping-area-fenced (403) - camps: 111009000001421
- https://parks.qld.gov.au/parks/kgari-fraser/camping/woralie-creek (403) - camps: 111009000001404
- https://parks.qld.gov.au/parks/kutini-payamu/camping/chilli-beach (403) - camps: 111009000001142
- https://parks.qld.gov.au/parks/kutini-payamu/camping/rainforest (403) - camps: 111009000001144
- https://parks.qld.gov.au/parks/lamington/camping/echo-point (403) - camps: 111009000001576
- https://parks.qld.gov.au/parks/lamington/camping/illinbah (403) - camps: 111009000001582
- https://parks.qld.gov.au/parks/lamington/camping/running-creek-remote (403) - camps: 111009000001572
- https://parks.qld.gov.au/parks/lindeman-islands/camping/boat-port (403) - camps: 111009000001268
- https://parks.qld.gov.au/parks/main-range-cp/camping/glen-rock (403) - camps: 111009000001528
- https://parks.qld.gov.au/parks/main-range/camping/manna-gum (403) - camps: 111009000001618
- https://parks.qld.gov.au/parks/main-range/camping/mount-steamer-saddle-remote (403) - camps: 111009000001547
- https://parks.qld.gov.au/parks/main-range/camping/poplar-flat (403) - camps: 111009000001619
- https://parks.qld.gov.au/parks/main-range/camping/spicers-gap (403) - camps: 111009000001534
- https://parks.qld.gov.au/parks/mapleton/camping/gheerulla (403) - camps: 111009000001478
- https://parks.qld.gov.au/parks/mariala/camping/mariala-rockpools (403) - camps: 111009000001318
- https://parks.qld.gov.au/parks/mia-mia/camping/mia-mia (403) - camps: 111009000001307
- https://parks.qld.gov.au/parks/molle-islands/camping/cockatoo-beach (403) - camps: 111009000001249
- https://parks.qld.gov.au/parks/molle-islands/camping/denman-island (403) - camps: 111009000001254
- https://parks.qld.gov.au/parks/moogerah-peaks/camping/frog-buttress (403) - camps: 111009000001615
- https://parks.qld.gov.au/parks/moogerah-peaks/camping/mount-french (403) - camps: 111009000001616
- https://parks.qld.gov.au/parks/mount-barney/camping/barney-gorge-junction-remote (403) - camps: 111009000001564
- https://parks.qld.gov.au/parks/mount-barney/camping/barrabool-remote (403) - camps: 111009000001561
- https://parks.qld.gov.au/parks/mount-barney/camping/boonah-border-gate-remote (403) - camps: 111009000001606
- https://parks.qld.gov.au/parks/mount-barney/camping/cleared-ridge-remote (403) - camps: 111009000001565
- https://parks.qld.gov.au/parks/mount-barney/camping/montserrat-lookout-remote (403) - camps: 111009000001557
- https://parks.qld.gov.au/parks/mount-barney/camping/old-hut-site-remote (403) - camps: 111009000001562
- https://parks.qld.gov.au/parks/mount-barney/camping/rum-jungle-remote (403) - camps: 111009000001563
- https://parks.qld.gov.au/parks/mount-barney/camping/yamahra-creek-remote (403) - camps: 111009000001566
- https://parks.qld.gov.au/parks/mount-walsh/camping/mount-walsh (403) - camps: 111009000001346
- https://parks.qld.gov.au/parks/newry-islands/camping/newry-island (403) - camps: 111009000001282
- https://parks.qld.gov.au/parks/newry-islands/camping/tugs-point-rabbit-island (403) - camps: 111009000001281
- https://parks.qld.gov.au/parks/orpheus-island/camping/south-beach (403) - camps: 111009000001218
- https://parks.qld.gov.au/parks/paluma-range/camping/big-crystal-creek (403) - camps: 111009000001222
- https://parks.qld.gov.au/parks/russell-river/camping/graham-range (403) - camps: 111009000001170
- https://parks.qld.gov.au/parks/scenic-rim-trail/camping/scenic-rim-trail-walkers-camps (403) - camps: 111009000001527
- https://parks.qld.gov.au/parks/south-cumberland-islands/camping/cockermouth-island (403) - camps: 111009000001272
- https://parks.qld.gov.au/parks/south-cumberland-islands/camping/refuge-bay-scawfell-island (403) - camps: 111009000001273
- https://parks.qld.gov.au/parks/sundown/camping/burrows-waterhole (403) - camps: 111009000001600
- https://parks.qld.gov.au/parks/sundown/camping/red-rock-gorge (403) - camps: 111009000001599
- https://parks.qld.gov.au/parks/teerk-roo-ra/camping/platypus-bay (403) - camps: 111009000001508
- https://parks.qld.gov.au/parks/thrushton/camping/thrushton-woolshed (403) - camps: 111009000001328
- https://parks.qld.gov.au/parks/tully/camping/tully-gorge (403) - camps: 111009000001183
- https://parks.qld.gov.au/parks/turtle-group/camping/nymph-island (403) - camps: 111009000001150
- https://parks.qld.gov.au/parks/turtle-group/camping/turtle-group-b (403) - camps: 111009000001148
- https://parks.qld.gov.au/parks/welford/camping/little-boomerang-waterhole (403) - camps: 111009000001314
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/chance-bay-whitsunday-island (403) - camps: 111009000001264
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/crayfish-beach-hook-island (403) - camps: 111009000001609
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/joes-beach-whitsunday-island (403) - camps: 111009000001260
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/northern-spit-henning-island (403) - camps: 111009000001257
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/steens-beach-hook-island (403) - camps: 111009000001611
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/whitehaven-beach-whitsunday-island (403) - camps: 111009000001263
- https://parks.qld.gov.au/parks/wongi/camping/wongi-waterholes (403) - camps: 111009000001390
- https://parks.qld.gov.au/parks/wooroonooran-goldsborough-valley/camping/goldsborough-valley (403) - camps: 111009000001166
- https://parks.qld.gov.au/parks/wooroonooran-goldsborough-valley/camping/goldsborough-valley-bora-ground (403) - camps: 111009000001167
- https://www.cairns.qld.gov.au/experience-cairns/parks-beaches-community-venues/camping-and-caravan (403) - camps: w499187866

### Unreachable (12)

- http://www.CMCA.net.au (500) - camps: n8034802485
- http://www.derm.qld.gov.au/parks/benarkin/camping.html#clancys_camping_area (500) - camps: w46604473
- http://www.derm.qld.gov.au/parks/girraween/camping.html (500) - camps: n1104735539, w566678126
- http://www.npsr.qld.gov.au/parks/palmer-goldfield (500) - camps: n8373474517
- https://boonahshowsociety.org.au/caravan-park/ (202) - camps: n1811163059
- https://goldcoasttouristparks.com.au/park/tallebudgera-creek-tourist-park/ (500) - camps: w190156085
- https://visitsouthburnett.com.au/directory/placestostay/wooroolin-48-hour-free-caravan-stop/ (202) - camps: n1811205160
- https://woodfordshow.com/show/ (202) - camps: w433804748
- https://woodfordshow.com/show/camping/ (202) - camps: w433804748
- https://www.npsr.qld.gov.au/parks/burrum-coast/camping.html (SSLError: HTTPSConnectionPool(host='www.) - camps: n3270481586
- https://www.npsr.qld.gov.au/parks/conondale/camping.html (SSLError: HTTPSConnectionPool(host='www.) - camps: w141003862, w142230751, w142230752
- https://www.npsr.qld.gov.au/parks/mapleton-forest/camping.html#gheerulla_camping_area (SSLError: HTTPSConnectionPool(host='www.) - camps: n1811176705

### Broken (page gone or moved without redirect) (14)

- https://malenyshowsociety.org.au/camping/ (404) - camps: n1811184970
- https://sandstonewonders.com/discover/camp-goovigen-recreation-grounds/ (404) - camps: n1811177436
- https://www.barcaldinerc.qld.gov.au/directory-record/5133/jericho-showgrounds (404) - camps: n1811179326
- https://www.barcoo.qld.gov.au/component/mtree/accommodation/windorah (404) - camps: w909457198
- https://www.barcoo.qld.gov.au/component/mtree/all/page1 (404) - camps: n1811196658
- https://www.goomerishow.com.au/camping (404) - camps: n1811177414
- https://www.gympie.qld.gov.au/directory-record/463/tansey-showgrounds (404) - camps: w1193278832
- https://www.isaac.qld.gov.au/greenhill-ilbilbie/greenhill-ilbilbie-1 (404) - camps: w1071359372
- https://www.mackay.qld.gov.au/facilities/fitness_and_health/camping_in_the_mackay_region/seaforth_camping_reserve (404) - camps: w161394687
- https://www.mackay.qld.gov.au/facilities/fitness_and_health/camping_in_the_mackay_region/st_helens_beach (404) - camps: n1811196390
- https://www.maranoa.qld.gov.au/downloads/file/501/showgrounds-camping-policy (404) - camps: w1313329240
- https://www.nparc.qld.gov.au/accomm (404) - camps: w867674936
- https://www.scenicrim.qld.gov.au/national-parks-and-camping (404) - camps: n442564690
- https://www.toogoolawahshowsociety.org.au/ (404) - camps: n12310897268

### Recovered on the 2 Dec retry (48), now in the fingerprint list

- https://parks.qld.gov.au/parks/bowling-green-bay/camping/cocoa-creek
- https://parks.qld.gov.au/parks/bribie-island/camping/ocean-beach
- https://parks.qld.gov.au/parks/broad-sound-islands/camping/flock-pigeon
- https://parks.qld.gov.au/parks/byfield/camping/red-rock-tent
- https://parks.qld.gov.au/parks/carnarvon-mount-moffatt/camping/dargonelly-rock-hole-mount-moffatt
- https://parks.qld.gov.au/parks/cooloola/camping/freshwater-trailer
- https://parks.qld.gov.au/parks/cooloola/camping/harrys-vehicle-access
- https://parks.qld.gov.au/parks/cooloola/camping/wandi-waterhole
- https://parks.qld.gov.au/parks/culgoa-floodplain/camping/nebine-creek
- https://parks.qld.gov.au/parks/currawinya/camping/myninya
- https://parks.qld.gov.au/parks/daguilar/camping/archer
- https://parks.qld.gov.au/parks/deepwater/camping/middle-rock
- https://parks.qld.gov.au/parks/expedition/camping/beilba
- https://parks.qld.gov.au/parks/family-islands/camping/wheeler-island
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/comboyuro-point-camping-area
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/north-point-tent-site-camping-area
- https://parks.qld.gov.au/parks/girringun-wairuna/camping/wairuna
- https://parks.qld.gov.au/parks/gloucester-island/camping/east-side-bay
- https://parks.qld.gov.au/parks/goodedulla/camping/kings-dam
- https://parks.qld.gov.au/parks/goold-island/camping/southern-beach
- https://parks.qld.gov.au/parks/great-walks-cooloola/camping/dutgee-walkers
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/lake-boomanjin-geat-walk
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/lake-wabby
- https://parks.qld.gov.au/parks/great-walks-sunshine-coast/camping/ubajee-walkers
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-juwun-jabal/camping/blanket-creek-walkers
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-wallaman/camping/stony-creek-walkers
- https://parks.qld.gov.au/parks/hinchinbrook/camping/sunset-beach
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/sarawak-west-camping-area
- https://parks.qld.gov.au/parks/jimna/camping/peach-trees-wheelchair-friendly
- https://parks.qld.gov.au/parks/keppel-bay-islands/camping/divided-island
- https://parks.qld.gov.au/parks/kgari-fraser/camping/awinya-creek
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-9
- https://parks.qld.gov.au/parks/kgari-fraser/camping/garrys-anchorage
- https://parks.qld.gov.au/parks/lamington/camping/point-lookout-remote
- https://parks.qld.gov.au/parks/lizard-island/camping/watsons-bay
- https://parks.qld.gov.au/parks/molle-islands/camping/planton-island
- https://parks.qld.gov.au/parks/naree-budjong-djara/camping/blaksley-camping-area
- https://parks.qld.gov.au/parks/newry-islands/camping/outer-newry-island
- https://parks.qld.gov.au/parks/nuga-nuga/camping/nuga-nuga-remote
- https://parks.qld.gov.au/parks/orpheus-island/camping/pioneer-bay
- https://parks.qld.gov.au/parks/porcupine-gorge/camping/pyramid
- https://parks.qld.gov.au/parks/smith-islands/camping/roylen-bay
- https://parks.qld.gov.au/parks/springbrook/camping/the-settlement
- https://parks.qld.gov.au/parks/sundown/camping/nundubbermere-falls
- https://parks.qld.gov.au/parks/tolderodden/camping/tolderodden
- https://parks.qld.gov.au/parks/tuan/camping/log-dump
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/dugong-beach-whitsunday-island
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/naris-beach-whitsunday-island

## South Australia

### Blocked (1)

- https://www.rapidbaycampground.com.au/ (403) - camps: way/354704448

### Unreachable (3)

- https://edithburghcaravanpark.com (SSLError: HTTPSConnectionPool(host='edit) - camps: way/1061043189
- https://gulfhavencaravanpark.com.au (SSLError: HTTPSConnectionPool(host='gulf) - camps: way/266076573
- https://stansburycaravanpark.com (SSLError: HTTPSConnectionPool(host='stan) - camps: way/1031115298

### Broken (page gone or moved without redirect) (2)

- https://www.parks.sa.gov.au/know-before-you-go/closures-and-alerts/mount-remarkable-national-park-15 (404) - camps: 67320, 69837
- https://www.parks.sa.gov.au/know-before-you-go/closures-and-alerts/ngarkat-conservation-park-15 (404) - camps: 73218
