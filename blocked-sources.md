# Blocked sources

Pages the monthly recheck and quarterly rescan could not read. Rule: **never bypass a block.** No browser tricks, no challenge solving, no proxies, no alternate hosts. A plain request is retried each run, and a page that starts working moves back into the normal fingerprint list.

Rewritten 1 Jan 2027 (AEDT) from the January 2027 recheck. Each blocked or failed page was retried once with the same plain request. Previous good hashes are retained in council-fingerprints.json.

## Summary

| State | Blocked (403/401/429/challenge/timeout) | Unreachable (TLS, connection, 5xx, other) | Gone (404/410/400) | Recovered on retry |
|---|---:|---:|---:|---:|
| VIC | 124 | 5 | 3 | 2 |
| NSW | 36 | 9 | 6 | 1 |
| QLD | 318 | 12 | 15 | 4 |
| SA | 0 | 3 | 3 | 1 |
| TAS | 0 | 0 | 0 | 0 |
| WA | 0 | 0 | 0 | 0 |
| NT | 0 | 0 | 0 | 2 |

## Victoria

### Blocked (124)

- https://spatial.infrastructure.gov.au/server/rest/services/Hosted/RADAR_Curated_Prod_restareas/FeatureServer/1 (403) - camps: n12401266301, n13028144118, n1808391662, n1808391673, n1808391676 (+73)
- https://www.buloke.vic.gov.au/contract-no-c129-2024/25 (403) - camps: w220415142
- https://www.exploreoutdoors.vic.gov.au/activities/camping/ah-youngs-campground (403) - camps: dv:120028
- https://www.exploreoutdoors.vic.gov.au/activities/camping/andersons-campground (403) - camps: dv:5674
- https://www.exploreoutdoors.vic.gov.au/activities/camping/annya-campground-walk (403) - camps: dv:1525
- https://www.exploreoutdoors.vic.gov.au/activities/camping/avondale-gardens (403) - camps: dv:80006
- https://www.exploreoutdoors.vic.gov.au/activities/camping/beauchamp-falls-campground (403) - camps: dv:8327
- https://www.exploreoutdoors.vic.gov.au/activities/camping/bee-tree (403) - camps: dv:120553
- https://www.exploreoutdoors.vic.gov.au/activities/camping/beeripmo (403) - camps: dv:2366
- https://www.exploreoutdoors.vic.gov.au/activities/camping/bentley-plain (403) - camps: dv:4794
- https://www.exploreoutdoors.vic.gov.au/activities/camping/berrookcampground (403) - camps: dv:203508
- https://www.exploreoutdoors.vic.gov.au/activities/camping/big-billy-bore-campground (403) - camps: dv:2977
- https://www.exploreoutdoors.vic.gov.au/activities/camping/big-pats-recreation-area (403) - camps: dv:4213
- https://www.exploreoutdoors.vic.gov.au/activities/camping/black-flat (403) - camps: dv:6103
- https://www.exploreoutdoors.vic.gov.au/activities/camping/blue-gum-flat (403) - camps: dv:8201
- https://www.exploreoutdoors.vic.gov.au/activities/camping/blue-pool-campground (403) - camps: dv:6145
- https://www.exploreoutdoors.vic.gov.au/activities/camping/brodies-campground (403) - camps: dv:1939
- https://www.exploreoutdoors.vic.gov.au/activities/camping/bruntons-bridge-campground (403) - camps: dv:6081
- https://www.exploreoutdoors.vic.gov.au/activities/camping/buckland-valley-camping (403) - camps: dv:120658
- https://www.exploreoutdoors.vic.gov.au/activities/camping/bull-creek-campground (403) - camps: dv:9969
- https://www.exploreoutdoors.vic.gov.au/activities/camping/bullocky-creek (403) - camps: dv:120359
- https://www.exploreoutdoors.vic.gov.au/activities/camping/butchers-campground (403) - camps: dv:3681
- https://www.exploreoutdoors.vic.gov.au/activities/camping/carters-mill (403) - camps: dv:4607
- https://www.exploreoutdoors.vic.gov.au/activities/camping/chaffe-camp (403) - camps: dv:1429
- https://www.exploreoutdoors.vic.gov.au/activities/camping/checking-station (403) - camps: dv:60099
- https://www.exploreoutdoors.vic.gov.au/activities/camping/cheynes-bridge (403) - camps: dv:10342
- https://www.exploreoutdoors.vic.gov.au/activities/camping/chinamans-campground (403) - camps: dv:2434
- https://www.exploreoutdoors.vic.gov.au/activities/camping/collins-flat (403) - camps: dv:6100
- https://www.exploreoutdoors.vic.gov.au/activities/camping/coopers-creek (403) - camps: dv:5869
- https://www.exploreoutdoors.vic.gov.au/activities/camping/dandos-campground (403) - camps: dv:8313
- https://www.exploreoutdoors.vic.gov.au/activities/camping/delatite-arm (403) - camps: dv:120523, dv:120528, dv:120534, dv:120543, dv:120556 (+40)
- https://www.exploreoutdoors.vic.gov.au/activities/camping/dermodys-campground (403) - camps: dv:10340
- https://www.exploreoutdoors.vic.gov.au/activities/camping/ditchfield-camp (403) - camps: dv:2243
- https://www.exploreoutdoors.vic.gov.au/activities/camping/doctors-creek-reserve-campground (403) - camps: dv:30118
- https://www.exploreoutdoors.vic.gov.au/activities/camping/federal-mill (403) - camps: dv:4480
- https://www.exploreoutdoors.vic.gov.au/activities/camping/fergusons-campsite (403) - camps: dv:2568
- https://www.exploreoutdoors.vic.gov.au/activities/camping/firth-park (403) - camps: dv:2107
- https://www.exploreoutdoors.vic.gov.au/activities/camping/five-sleeper-campground (403) - camps: dv:4568
- https://www.exploreoutdoors.vic.gov.au/activities/camping/flat-spur-campground (403) - camps: dv:203364
- https://www.exploreoutdoors.vic.gov.au/activities/camping/frenchmans-creek-campground (403) - camps: dv:1165
- https://www.exploreoutdoors.vic.gov.au/activities/camping/froam (403) - camps: dv:6281
- https://www.exploreoutdoors.vic.gov.au/activities/camping/glendinning (403) - camps: dv:1951
- https://www.exploreoutdoors.vic.gov.au/activities/camping/goat-island (403) - camps: dv:4509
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
- https://www.exploreoutdoors.vic.gov.au/activities/camping/ingrams-campground (403) - camps: dv:205355
- https://www.exploreoutdoors.vic.gov.au/activities/camping/italian-flat (403) - camps: dv:6117
- https://www.exploreoutdoors.vic.gov.au/activities/camping/jack-swasbrick-campground (403) - camps: dv:201838
- https://www.exploreoutdoors.vic.gov.au/activities/camping/james-reserve (403) - camps: dv:4620
- https://www.exploreoutdoors.vic.gov.au/activities/camping/jim-bullock (403) - camps: dv:1465
- https://www.exploreoutdoors.vic.gov.au/activities/camping/jimmy-iversons (403) - camps: dv:6109
- https://www.exploreoutdoors.vic.gov.au/activities/camping/jones-reserve (403) - camps: dv:4639
- https://www.exploreoutdoors.vic.gov.au/activities/camping/jorgenson-hut (403) - camps: dv:5690
- https://www.exploreoutdoors.vic.gov.au/activities/camping/junction-hut (403) - camps: dv:5711
- https://www.exploreoutdoors.vic.gov.au/activities/camping/katie-peters-reserve (403) - camps: dv:121010
- https://www.exploreoutdoors.vic.gov.au/activities/camping/kendalls-campground (403) - camps: dv:1286
- https://www.exploreoutdoors.vic.gov.au/activities/camping/kimbolton-campground (403) - camps: dv:8669
- https://www.exploreoutdoors.vic.gov.au/activities/camping/knockwood-reserve (403) - camps: dv:5344
- https://www.exploreoutdoors.vic.gov.au/activities/camping/latrobe-river-campground (403) - camps: dv:4358
- https://www.exploreoutdoors.vic.gov.au/activities/camping/lightning-creek-campground (403) - camps: dv:120262
- https://www.exploreoutdoors.vic.gov.au/activities/camping/little-otooles-campground (403) - camps: dv:5693
- https://www.exploreoutdoors.vic.gov.au/activities/camping/manna-gum (403) - camps: dv:120036
- https://www.exploreoutdoors.vic.gov.au/activities/camping/meringtons-campground (403) - camps: dv:5719
- https://www.exploreoutdoors.vic.gov.au/activities/camping/moscow-villa (403) - camps: dv:10257
- https://www.exploreoutdoors.vic.gov.au/activities/camping/mountain-dam (403) - camps: dv:1922
- https://www.exploreoutdoors.vic.gov.au/activities/camping/mugwamp-hut (403) - camps: dv:9964
- https://www.exploreoutdoors.vic.gov.au/activities/camping/new-ada-no2-mill (403) - camps: dv:9001
- https://www.exploreoutdoors.vic.gov.au/activities/camping/new-chum-campground (403) - camps: dv:205362
- https://www.exploreoutdoors.vic.gov.au/activities/camping/number-one-camp (403) - camps: dv:9055
- https://www.exploreoutdoors.vic.gov.au/activities/camping/ollies-jump-up (403) - camps: dv:6105
- https://www.exploreoutdoors.vic.gov.au/activities/camping/otooles-campground (403) - camps: dv:5699
- https://www.exploreoutdoors.vic.gov.au/activities/camping/owens-hill (403) - camps: dv:8371
- https://www.exploreoutdoors.vic.gov.au/activities/camping/parkers-flat (403) - camps: dv:8375
- https://www.exploreoutdoors.vic.gov.au/activities/camping/picnic-point-campground (403) - camps: dv:8208
- https://www.exploreoutdoors.vic.gov.au/activities/camping/pinnibar-gibsons-hut (403) - camps: dv:120357
- https://www.exploreoutdoors.vic.gov.au/activities/camping/poplars-reserve (403) - camps: dv:5555
- https://www.exploreoutdoors.vic.gov.au/activities/camping/razorback-hut (403) - camps: dv:4731
- https://www.exploreoutdoors.vic.gov.au/activities/camping/richards (403) - camps: dv:2136
- https://www.exploreoutdoors.vic.gov.au/activities/camping/rocklands-reservoir-camping (403) - camps: dv:9967
- https://www.exploreoutdoors.vic.gov.au/activities/camping/rocky-ned-campground (403) - camps: dv:203813, dv:203814
- https://www.exploreoutdoors.vic.gov.au/activities/camping/running-creek (403) - camps: dv:4689
- https://www.exploreoutdoors.vic.gov.au/activities/camping/sawpit (403) - camps: dv:1656
- https://www.exploreoutdoors.vic.gov.au/activities/camping/sec-campground (403) - camps: dv:9967
- https://www.exploreoutdoors.vic.gov.au/activities/camping/shippens-flat (403) - camps: dv:120027
- https://www.exploreoutdoors.vic.gov.au/activities/camping/ski-hut (403) - camps: dv:120365
- https://www.exploreoutdoors.vic.gov.au/activities/camping/skipworth-reserve (403) - camps: dv:30104
- https://www.exploreoutdoors.vic.gov.au/activities/camping/smiths-bridge (403) - camps: dv:9963
- https://www.exploreoutdoors.vic.gov.au/activities/camping/south-maintongoon (403) - camps: dv:120573
- https://www.exploreoutdoors.vic.gov.au/activities/camping/starlings-gap (403) - camps: dv:4221
- https://www.exploreoutdoors.vic.gov.au/activities/camping/stevensons-falls (403) - camps: dv:20025
- https://www.exploreoutdoors.vic.gov.au/activities/camping/stockmans-campground (403) - camps: dv:203590
- https://www.exploreoutdoors.vic.gov.au/activities/camping/store-point-hut (403) - camps: dv:6022
- https://www.exploreoutdoors.vic.gov.au/activities/camping/stringybark-campground (403) - camps: dv:4671
- https://www.exploreoutdoors.vic.gov.au/activities/camping/tanners-road-campground (403) - camps: dv:20697
- https://www.exploreoutdoors.vic.gov.au/activities/camping/taponga (403) - camps: dv:1466
- https://www.exploreoutdoors.vic.gov.au/activities/camping/taylors (403) - camps: dv:8386
- https://www.exploreoutdoors.vic.gov.au/activities/camping/tea-tree (403) - camps: dv:120039
- https://www.exploreoutdoors.vic.gov.au/activities/camping/the-island (403) - camps: dv:208528
- https://www.exploreoutdoors.vic.gov.au/activities/camping/the-mill (403) - camps: dv:120243
- https://www.exploreoutdoors.vic.gov.au/activities/camping/thomson-bridge-campground (403) - camps: dv:121113
- https://www.exploreoutdoors.vic.gov.au/activities/camping/toorongo-falls (403) - camps: dv:5585
- https://www.exploreoutdoors.vic.gov.au/activities/camping/turkey-neck (403) - camps: dv:203746
- https://www.exploreoutdoors.vic.gov.au/activities/camping/two-mile-creek (403) - camps: dv:6119
- https://www.exploreoutdoors.vic.gov.au/activities/camping/upper-goulburn-and-big-river-camping (403) - camps: dv:1142, dv:1143, dv:1146, dv:1157, dv:1170 (+14)
- https://www.exploreoutdoors.vic.gov.au/activities/camping/vennells-campground (403) - camps: dv:1147
- https://www.exploreoutdoors.vic.gov.au/activities/camping/waanyarra-recreation-site (403) - camps: dv:3546
- https://www.exploreoutdoors.vic.gov.au/activities/camping/walindjerri-redwoods-campground (403) - camps: dv:206286
- https://www.exploreoutdoors.vic.gov.au/activities/camping/woods-point-campground (403) - camps: dv:10120
- https://www.exploreoutdoors.vic.gov.au/activities/camping/yacakandandah-creek-campground-9 (403) - camps: dv:120236
- https://www.exploreoutdoors.vic.gov.au/activities/camping/yackandandah-creek-campground-7 (403) - camps: dv:120233
- https://www.exploreoutdoors.vic.gov.au/activities/camping/yackandandah-creek-camping (403) - camps: dv:120221, dv:120228, dv:120229, dv:120241, dv:204114 (+1)
- https://www.exploreoutdoors.vic.gov.au/activities/camping/yurluk-campground (403) - camps: dv:205363
- https://www.exploreoutdoors.vic.gov.au/activities/paddling/gunbower-island-canoe-trail (403) - camps: dv:4527
- https://www.exploreoutdoors.vic.gov.au/activities/paddling/lake-burrumbeet (403) - camps: dv:201427, dv:201428, dv:201505, dv:201506, dv:201508
- https://www.surfsidepark.com.au/ (403) - camps: w105278879
- https://www.yoursaywarrnambool.com.au/engagement/warrnambool-holiday-parks-strategic-plan (403) - camps: w105278879

### Unreachable (5)

- https://greatershepparton.com.au/assets/files/documents/tourism/venues/tatura_park/Tatura_Park_-_Hire_Charges_2025-2026.pdf (TLS error) - camps: w283066583
- https://mansfieldshow.com.au/ (connection error) - camps: w200373284
- https://parkweb.vic.gov.au/explore/parks/french-island-national-park/things-to-do/fairhaven (TLS error) - camps: w242167583
- https://parkweb.vic.gov.au/explore/parks/mount-granya-state-park/things-to-do/cottontree-creek (TLS error) - camps: n1808392755
- https://sheppandgv.com.au/listing/tatura-rv-rest-stop-1126 (TLS error) - camps: new:tatura-rv-rest-stop

### Broken (page gone or moved without redirect) (3)

- https://www.colacotway.vic.gov.au/News-media/Forrest-Holiday-Park-re-opens-ahead-of-June-long-weekend (404) - camps: w280672060
- https://www.parks.vic.gov.au/places-to-see/sites/the-gulf-camping-area-2 (404) - camps: n7650872823
- https://www.parks.vic.gov.au/places-to-see/sites/the-gulf-camping-area-4 (404) - camps: n7650872824

### Recovered on retry, now in the fingerprint list (2)

- https://lakecharlegrark.com.au (200) - camps: n1808391934
- https://www.exploreoutdoors.vic.gov.au/activities/camping/pioneer-bridges (200) - camps: dv:206597

## New South Wales

### Blocked (36)

- https://balranald.nsw.gov.au/businesses/homebush-hotel-caravan-backpacker-accommodation/ (403) - camps: n1811178965
- https://visitwagga.com/discover/seendo/product?productId=5aa211c20995eedc735cbd04 (403) - camps: n1811191154
- https://visitwagga.com/plan-your-trip/wagga-wagga-visitor-information-centre/faqs/recreational-vehicle-rv-useful-information (403) - camps: w183095961
- https://www.bmtp.com.au/katoomba-falls.html (403) - camps: w271446759
- https://www.dpi.nsw.gov.au/forests/locations/tallaganda (403) - camps: w40480404
- https://www.forestrycorporation.com.au/visit/forests/bago-state-forest (403) - camps: w1054684124
- https://www.forestrycorporation.com.au/visit/forests/barrington-tops (403) - camps: w405985967
- https://www.forestrycorporation.com.au/visit/forests/barrington-tops-state-forest (403) - camps: w405985967
- https://www.forestrycorporation.com.au/visit/forests/belanglo-state-forest (403) - camps: w1348652085
- https://www.forestrycorporation.com.au/visit/forests/bodalla-state-forest (403) - camps: w385238214
- https://www.forestrycorporation.com.au/visit/forests/campbells-island-state-forest (403) - camps: n1811163872
- https://www.forestrycorporation.com.au/visit/forests/chichester (403) - camps: w631574150, w631574151, w631574152, w631574153
- https://www.forestrycorporation.com.au/visit/forests/chichester-state-forest-allyn-river (403) - camps: w631574150, w631574151, w631574153
- https://www.forestrycorporation.com.au/visit/forests/chichester-state-forest-telegherry-river (403) - camps: w674855005, w674855006, w674855008, w674855010
- https://www.forestrycorporation.com.au/visit/forests/chichester-telegherry (403) - camps: w674855005, w674855006, w674855008, w674855010
- https://www.forestrycorporation.com.au/visit/forests/coopernook (403) - camps: w675579702
- https://www.forestrycorporation.com.au/visit/forests/coopernook-state-forest (403) - camps: w675579702
- https://www.forestrycorporation.com.au/visit/forests/heaton-state-forest (403) - camps: w84727278
- https://www.forestrycorporation.com.au/visit/forests/kerewong (403) - camps: w614188701
- https://www.forestrycorporation.com.au/visit/forests/kerewong-state-forest (403) - camps: w614188701
- https://www.forestrycorporation.com.au/visit/forests/mount-boss (403) - camps: w462465967
- https://www.forestrycorporation.com.au/visit/forests/mount-boss-state-forest (403) - camps: w462465967
- https://www.forestrycorporation.com.au/visit/forests/olney-state-forest (403) - camps: n1966069788, n3844014119, w362494219, w381160902, w599220115
- https://www.forestrycorporation.com.au/visit/forests/vittoria-state-forest (403) - camps: n1811184550
- https://www.forestrycorporation.com.au/visit/forests/wingello-state-forest (403) - camps: w395053759
- https://www.forestrycorporation.com.au/visit/forests?camping=Yes (403) - camps: w395053759
- https://www.forestrycorporation.com.au/visiting/forests/styx-river-state-forest (403) - camps: n6173926785
- https://www.hawkesbury.nsw.gov.au/your-spaces/book-a-space/camping/upper-colo-reserve (403) - camps: w1125966259
- https://www.waternsw.com.au/nsw-dams/greater-sydney-dams/bendeela-recreation-area (403) - camps: w97173128
- https://www.waternsw.com.au/nsw-dams/regional-nsw-dams/carcoar-dam (403) - camps: n316587616
- https://www.waternsw.com.au/nsw-dams/regional-nsw-dams/chaffey-dam (403) - camps: n4333617442
- https://www.waternsw.com.au/nsw-dams/regional-nsw-dams/copeton-dam (403) - camps: n1811168287
- https://www.waternsw.com.au/nsw-dams/regional-nsw-dams/pindari-dam (403) - camps: n1811192207
- https://www.waternsw.com.au/nsw-dams/regional-nsw-dams/split-rock-dam (403) - camps: n1811177104, n8444982326
- https://www.waternsw.com.au/supply/visit/bendeela-recreational-area (403) - camps: w97173128
- https://www.waternsw.com.au/supply/visit/chaffey-dam (403) - camps: n4333617442

### Unreachable (9)

- https://blayneytouristpark.com.au/rooms-2/ (connection error) - camps: n1811162893
- https://gleninnesshowground.com/showground-camping/ (connection error) - camps: n4241002989
- https://huntervalleyvisitorcentre.com.au/businesses/detail/mcnamara-park-rest-area/ (TLS error) - camps: w498862737
- https://visitweddin.com.au/things-to-do/caravan-camping/ (520) - camps: n13538571286, w1544738178
- https://www.coonambleshire.nsw.gov.au/visit/faqs (TLS error) - camps: n7915674769, w257379779
- https://www.orange.nsw.gov.au/showground (520) - camps: w38103443
- https://www.orange.nsw.gov.au/showground/ (520) - camps: w38103443
- https://www.orange.nsw.gov.au/site/scoutcamp (520) - camps: n7824468656
- https://www.shoalhaven.bookable.net.au (TLS error) - camps: n8379725809

### Broken (page gone or moved without redirect) (6)

- https://www.jingellic.org.au/camping (404) - camps: n12673939679
- https://www.kyogle.nsw.gov.au/recreation-community/community-facilities/bonalbo-caravan-park/ (404) - camps: n1811162975
- https://www.nambucca.nsw.gov.au/files/assets/public/v/2/community/nambucca-facilities-and-maps/gumma-brochure-february-2026.pdf (404) - camps: w1430442089
- https://www.snowymonaro.nsw.gov.au/947/Nimmitabel-Caravan-Park (404) - camps: w692665174
- https://www.snowyvalleys.nsw.gov.au/Community/Community-Venues-Parks-Recreation/Parks-Gardens/Find-You-Local-Park/Batlow-Showgrounds (404) - camps: w361094923
- https://www.yassvalley.nsw.gov.au/our-community/experience-yass-valley/yass-caravan-park/ (404) - camps: w87323612

### Recovered on retry, now in the fingerprint list (1)

- https://www.bathurstregion.com.au/operators/bridle-track/ (200) - camps: n316586464, w1121940605

## Queensland

### Blocked (318)

- https://douglas.qld.gov.au/camping-grounds-caravan-parks/ (403) - camps: n1811205110
- https://msc.qld.gov.au/community/facilities/caravan-parks-camping/ (403) - camps: n286722406
- https://parks.des.qld.gov.au/parks/bribie-island/camping/mission-point (403) - camps: n8617034405, n8638792904
- https://parks.des.qld.gov.au/parks/brooyar/camping/glastonbury-creek (403) - camps: w996739241
- https://parks.des.qld.gov.au/parks/culgoa-floodplain/camping/nebine-creek (403) - camps: n7940167827
- https://parks.des.qld.gov.au/parks/deepwater/camping/middle-rock (403) - camps: n8912471566
- https://parks.des.qld.gov.au/parks/deepwater/camping/wreck-rock (403) - camps: n8912446859
- https://parks.qld.gov.au/parks/amamoor/camping/amamoor-creek (403) - camps: 111009000001476
- https://parks.qld.gov.au/parks/apudthama/camping/captain-billy-landing (403) - camps: 111009000001140, w865789357
- https://parks.qld.gov.au/parks/apudthama/camping/south-jardine-river (403) - camps: 111009000001136
- https://parks.qld.gov.au/parks/apudthama/camping/ussher-point (403) - camps: 111009000001138
- https://parks.qld.gov.au/parks/barakula/camping/dogwood-creek (403) - camps: 111009000001347
- https://parks.qld.gov.au/parks/bartle-frere/camping/bartle-frere-camping (403) - camps: 111009000001172
- https://parks.qld.gov.au/parks/beerburrum-beerwah/camping/coochin-creek (403) - camps: 111009000001490
- https://parks.qld.gov.au/parks/benarkin/camping/clancys (403) - camps: 111009000001522
- https://parks.qld.gov.au/parks/benarkin/camping/emu-creek (403) - camps: 111009000001523
- https://parks.qld.gov.au/parks/blackbraes/camping/emu-swamp (403) - camps: 111009000001224
- https://parks.qld.gov.au/parks/blackbraes/camping/moonstone (403) - camps: 111009000001225
- https://parks.qld.gov.au/parks/blackdown-tableland/camping/munall (403) - camps: 111009000001361
- https://parks.qld.gov.au/parks/boodjamulla-lawn-hill/camping/lawn-hill-gorge-tent (403) - camps: 111009000001231
- https://parks.qld.gov.au/parks/boodjamulla-lawn-hill/camping/lawn-hill-gorge-trailer (403) - camps: 111009000001232
- https://parks.qld.gov.au/parks/bowling-green-bay/camping/barratta-creek (403) - camps: 111009000001237
- https://parks.qld.gov.au/parks/bowling-green-bay/camping/cocoa-creek (403) - camps: 111009000001229
- https://parks.qld.gov.au/parks/bowling-green-bay/camping/mount-elliot-remote (403) - camps: 111009000001236
- https://parks.qld.gov.au/parks/bribie-island/camping/gallagher-point (403) - camps: 111009000001496
- https://parks.qld.gov.au/parks/bribie-island/camping/ocean-beach (403) - camps: 111009000001491
- https://parks.qld.gov.au/parks/bribie-island/camping/poverty-creek (403) - camps: 111009000001494
- https://parks.qld.gov.au/parks/bribie-island/camping/poverty-creek-trailer-group (403) - camps: 111009000001495
- https://parks.qld.gov.au/parks/broad-sound-islands/camping/flock-pigeon (403) - camps: 111009000001305
- https://parks.qld.gov.au/parks/broad-sound-islands/camping/hexham-island (403) - camps: 111009000001298
- https://parks.qld.gov.au/parks/broad-sound-islands/camping/high-peak-island (403) - camps: 111009000001297
- https://parks.qld.gov.au/parks/broadwater-abergowrie/camping/broadwater (403) - camps: 111009000001209
- https://parks.qld.gov.au/parks/bulburin/camping/zamia (403) - camps: 111009000001382
- https://parks.qld.gov.au/parks/bunya-mountains/camping/burtons-well (403) - camps: 111009000001526
- https://parks.qld.gov.au/parks/bunya-mountains/camping/dandabah (403) - camps: 111009000001524
- https://parks.qld.gov.au/parks/bunya-mountains/camping/westcott (403) - camps: 111009000001525
- https://parks.qld.gov.au/parks/burrum-coast/camping/burrum-point (403) - camps: 111009000001388
- https://parks.qld.gov.au/parks/burrum-coast/camping/kinkuna-section (403) - camps: 111009000001387
- https://parks.qld.gov.au/parks/byfield/camping/five-rocks (403) - camps: 111009000001349
- https://parks.qld.gov.au/parks/byfield/camping/nine-mile-melaleuca (403) - camps: 111009000001351
- https://parks.qld.gov.au/parks/byfield/camping/nine-mile-myrtella (403) - camps: 111009000001350
- https://parks.qld.gov.au/parks/byfield/camping/red-rock-tent (403) - camps: 111009000001623
- https://parks.qld.gov.au/parks/byfield/camping/water-park-point-headland-scouts (403) - camps: 111009000001354
- https://parks.qld.gov.au/parks/cape-hillsborough/camping/smalleys-beach (403) - camps: 111009000001279
- https://parks.qld.gov.au/parks/cape-palmerston/camping/cape-palmerston (403) - camps: 111009000001296
- https://parks.qld.gov.au/parks/cape-palmerston/camping/windmill-bay (403) - camps: 111009000001295
- https://parks.qld.gov.au/parks/capricornia-cays/camping/lady-musgrave-island (403) - camps: 111009000001617
- https://parks.qld.gov.au/parks/carnarvon-gorge/camping/carnarvon-gorge (403) - camps: 111009000001329
- https://parks.qld.gov.au/parks/carnarvon-great-walk/camping/big-bend-walkers (403) - camps: 111009000001330
- https://parks.qld.gov.au/parks/carnarvon-great-walk/camping/west-branch-walkers (403) - camps: 111009000001335
- https://parks.qld.gov.au/parks/carnarvon-ka-ka-mundi/camping/bunbuncundoo-springs-ka-ka-mundi (403) - camps: 111009000001607
- https://parks.qld.gov.au/parks/carnarvon-mount-moffatt/camping/dargonelly-rock-hole-mount-moffatt (403) - camps: 111009000001334
- https://parks.qld.gov.au/parks/carnarvon-mount-moffatt/camping/top-moffatt-mount-moffatt (403) - camps: 111009000001333
- https://parks.qld.gov.au/parks/cathu/camping/jaxut (403) - camps: 111009000001285
- https://parks.qld.gov.au/parks/charon-point-cp/camping/boat-ramp (403) - camps: 111009000001303
- https://parks.qld.gov.au/parks/conondale/camping/booloumba-creek-1 (403) - camps: 111009000001484
- https://parks.qld.gov.au/parks/conondale/camping/booloumba-creek-4 (403) - camps: 111009000001486
- https://parks.qld.gov.au/parks/conway/camping/bloodwood (403) - camps: 111009000001267
- https://parks.qld.gov.au/parks/conway/camping/repulse-creek (403) - camps: 111009000001266
- https://parks.qld.gov.au/parks/conway/camping/swamp-bay (403) - camps: 111009000001256
- https://parks.qld.gov.au/parks/cooloola/camping/freshwater (403) - camps: 111009000001449
- https://parks.qld.gov.au/parks/cooloola/camping/freshwater-trailer (403) - camps: 111009000001450
- https://parks.qld.gov.au/parks/cooloola/camping/harrys-river-access (403) - camps: 111009000001471
- https://parks.qld.gov.au/parks/cooloola/camping/harrys-vehicle-access (403) - camps: 111009000001472
- https://parks.qld.gov.au/parks/cooloola/camping/neebs-waterhole (403) - camps: 111009000001622
- https://parks.qld.gov.au/parks/cooloola/camping/poverty-point-cooloola (403) - camps: 111009000001448
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-1 (403) - camps: 111009000001452
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-2 (403) - camps: 111009000001453
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-3 (403) - camps: 111009000001456
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-4 (403) - camps: 111009000001457
- https://parks.qld.gov.au/parks/cooloola/camping/teewah-beach-5 (403) - camps: 111009000001458
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-13 (403) - camps: 111009000001462
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-15 (403) - camps: 111009000001461
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-2 (403) - camps: 111009000001470
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-3 (403) - camps: 111009000001469
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-4 (403) - camps: 111009000001468
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-5 (403) - camps: 111009000001467
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-8 (403) - camps: 111009000001464
- https://parks.qld.gov.au/parks/cooloola/camping/upper-noosa-river-9 (403) - camps: 111009000001463
- https://parks.qld.gov.au/parks/cooloola/camping/wandi-waterhole (403) - camps: 111009000001465
- https://parks.qld.gov.au/parks/crows-nest/camping/crows-nest-falls (403) - camps: 111009000001614
- https://parks.qld.gov.au/parks/culgoa-floodplain/camping/nebine-creek (403) - camps: 111009000001324
- https://parks.qld.gov.au/parks/culgoa-floodplain/camping/redbank-hut (403) - camps: 111009000001325
- https://parks.qld.gov.au/parks/currawinya/camping/myninya (403) - camps: 111009000001319
- https://parks.qld.gov.au/parks/currawinya/camping/ourimperee-waterhole (403) - camps: 111009000001323
- https://parks.qld.gov.au/parks/currawinya/camping/pump-hole (403) - camps: 111009000001321
- https://parks.qld.gov.au/parks/curtis-island/camping/joey-lees (403) - camps: 111009000001370
- https://parks.qld.gov.au/parks/curtis-island/camping/turtle-street (403) - camps: 111009000001371
- https://parks.qld.gov.au/parks/daguilar/camping/archer (403) - camps: 111009000001520
- https://parks.qld.gov.au/parks/daguilar/camping/dundas-road-remote (403) - camps: 111009000001513
- https://parks.qld.gov.au/parks/daguilar/camping/light-line-remote (403) - camps: 111009000001512
- https://parks.qld.gov.au/parks/daguilar/camping/neurum-creek (403) - camps: 111009000001521
- https://parks.qld.gov.au/parks/daguilar/camping/scrub-road-remote (403) - camps: 111009000001511
- https://parks.qld.gov.au/parks/daintree/camping/noah-beach (403) - camps: 111009000001154
- https://parks.qld.gov.au/parks/dalrymple/camping/burdekin-river (403) - camps: 111009000001227
- https://parks.qld.gov.au/parks/danbulla/camping/curri-curri (403) - camps: 111009000001160
- https://parks.qld.gov.au/parks/danbulla/camping/downfall-creek (403) - camps: 111009000000880
- https://parks.qld.gov.au/parks/danbulla/camping/fong-on-bay (403) - camps: 111009000000852
- https://parks.qld.gov.au/parks/danbulla/camping/platypus (403) - camps: 111009000000883
- https://parks.qld.gov.au/parks/danbulla/camping/school-point (403) - camps: 111009000001161
- https://parks.qld.gov.au/parks/davies-dinden-bare-hill/camping/upper-davies-creek (403) - camps: 111009000001158
- https://parks.qld.gov.au/parks/deepwater/camping/middle-rock (403) - camps: 111009000001377
- https://parks.qld.gov.au/parks/deepwater/camping/wreck-rock (403) - camps: 111009000001378
- https://parks.qld.gov.au/parks/diamantina/camping/gum-hole (403) - camps: 111009000001313
- https://parks.qld.gov.au/parks/dryander/camping/grimston-point (403) - camps: 111009000001248
- https://parks.qld.gov.au/parks/eungella/camping/fern-flat (403) - camps: 111009000001289
- https://parks.qld.gov.au/parks/eurimbula/camping/rodds-peninsula (403) - camps: 111009000001374
- https://parks.qld.gov.au/parks/expedition/camping/beilba (403) - camps: 111009000001605
- https://parks.qld.gov.au/parks/expedition/camping/expedition-remote (403) - camps: 111009000001341
- https://parks.qld.gov.au/parks/expedition/camping/starkvale (403) - camps: 111009000001340
- https://parks.qld.gov.au/parks/family-islands/camping/coombe-island (403) - camps: 111009000001189
- https://parks.qld.gov.au/parks/family-islands/camping/dunk-island-camping-area (403) - camps: 111009000001187
- https://parks.qld.gov.au/parks/family-islands/camping/wheeler-island (403) - camps: 111009000001188
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/ben-ewa-camping-area (403) - camps: 111009000001504
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/blue-lagoon-camping-area (403) - camps: 111009000001501
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/comboyuro-point-camping-area (403) - camps: 111009000001500
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/north-east-camping-zone (403) - camps: 111009000001502
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/north-point-tent-site-camping-area (403) - camps: 111009000001498
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/north-point-trailer-site-camping-area (403) - camps: 111009000001497
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/north-west-camping-zone (403) - camps: 111009000001503
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/south-west-camping-zone (403) - camps: 111009000001507
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/the-wrecks-camping-area (403) - camps: 111009000001505
- https://parks.qld.gov.au/parks/gheebulum-kunungai-moreton-island/camping/yellow-patch-camping-zone (403) - camps: 111009000001499
- https://parks.qld.gov.au/parks/girraween/camping/castle-rock-trailer (403) - camps: 111009000001593
- https://parks.qld.gov.au/parks/girraween/camping/dingo-swamp-remote (403) - camps: 111009000001591
- https://parks.qld.gov.au/parks/girraween/camping/haydens-flat-remote (403) - camps: 111009000001592
- https://parks.qld.gov.au/parks/girraween/camping/haydens-ridge-remote (403) - camps: 111009000001590
- https://parks.qld.gov.au/parks/girraween/camping/kambuwal-trailer-sites (403) - camps: 111009000001596
- https://parks.qld.gov.au/parks/girraween/camping/northern-management-trail-remote (403) - camps: 111009000001597
- https://parks.qld.gov.au/parks/girraween/camping/south-bald-rock-remote (403) - camps: 111009000001587
- https://parks.qld.gov.au/parks/girraween/camping/wallangarra-ridge-remote (403) - camps: 111009000001589
- https://parks.qld.gov.au/parks/girringun-princess-hills/camping/princess-hills (403) - camps: 111009000001193
- https://parks.qld.gov.au/parks/girringun-wairuna/camping/wairuna (403) - camps: 111009000001214
- https://parks.qld.gov.au/parks/gloucester-island/camping/armit-island (403) - camps: 111009000001247
- https://parks.qld.gov.au/parks/gloucester-island/camping/bona-bay (403) - camps: 111009000001240
- https://parks.qld.gov.au/parks/gloucester-island/camping/east-side-bay (403) - camps: 111009000001239
- https://parks.qld.gov.au/parks/gloucester-island/camping/saddleback-island (403) - camps: 111009000001241
- https://parks.qld.gov.au/parks/goodedulla/camping/kings-dam (403) - camps: 111009000001359
- https://parks.qld.gov.au/parks/goodedulla/camping/the-palms (403) - camps: 111009000001360
- https://parks.qld.gov.au/parks/goodedulla/camping/wadlows-yards (403) - camps: 111009000001358
- https://parks.qld.gov.au/parks/goold-island/camping/southern-beach (403) - camps: 111009000001196
- https://parks.qld.gov.au/parks/goold-island/camping/wilderness-cove (403) - camps: 111009000001197
- https://parks.qld.gov.au/parks/great-walks-conondale-range/camping/summer-falls-walkers (403) - camps: 111009000001483
- https://parks.qld.gov.au/parks/great-walks-conondale-range/camping/tallowwood-walkers (403) - camps: 111009000001488
- https://parks.qld.gov.au/parks/great-walks-conondale-range/camping/wongai-walkers (403) - camps: 111009000001487
- https://parks.qld.gov.au/parks/great-walks-cooloola/camping/brahminy-walkers (403) - camps: 111009000001474
- https://parks.qld.gov.au/parks/great-walks-cooloola/camping/dutgee-walkers (403) - camps: 111009000001466
- https://parks.qld.gov.au/parks/great-walks-cooloola/camping/kauri-walkers (403) - camps: 111009000001451
- https://parks.qld.gov.au/parks/great-walks-cooloola/camping/litoria-walkers (403) - camps: 111009000001455
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/central-station (403) - camps: 111009000001416
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/jabiru-swamp (403) - camps: 111009000001430
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/lake-benaroon (403) - camps: 111009000001426
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/lake-boomanjin-geat-walk (403) - camps: 111009000001424
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/lake-mckenzie (403) - camps: 111009000001415
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/lake-wabby (403) - camps: 111009000001414
- https://parks.qld.gov.au/parks/great-walks-kgari-fraser/camping/valley-of-the-giants (403) - camps: 111009000001410
- https://parks.qld.gov.au/parks/great-walks-mackay-highlands/camping/moonlight-dam-walkers (403) - camps: 111009000001293
- https://parks.qld.gov.au/parks/great-walks-sunshine-coast/camping/ubajee-walkers (403) - camps: 111009000001480
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-juwun-jabal/camping/blanket-creek-walkers (403) - camps: 111009000001192
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-juwun-jabal/camping/herbert-river (403) - camps: 111009000001212
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-wallaman/camping/pack-trail-walkers (403) - camps: 111009000001213
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-wallaman/camping/stony-creek-walkers (403) - camps: 111009000001210
- https://parks.qld.gov.au/parks/great-walks-wet-tropics-wallaman/camping/yamanie (403) - camps: 111009000001211
- https://parks.qld.gov.au/parks/hell-hole-gorge/camping/powell-creek-camping-area (403) - camps: 111009000001315
- https://parks.qld.gov.au/parks/hinchinbrook-thorsborne/camping/thorsborne-trail (403) - camps: 111009000001624
- https://parks.qld.gov.au/parks/hinchinbrook/camping/banksia-bay (403) - camps: 111009000001203
- https://parks.qld.gov.au/parks/hinchinbrook/camping/mulligan-bay (403) - camps: 111009000001207
- https://parks.qld.gov.au/parks/hinchinbrook/camping/north-macushla (403) - camps: 111009000001199
- https://parks.qld.gov.au/parks/hinchinbrook/camping/north-zoe-bay (403) - camps: 111009000001205
- https://parks.qld.gov.au/parks/hinchinbrook/camping/sea-kayaking (403) - camps: 111009000001202
- https://parks.qld.gov.au/parks/hinchinbrook/camping/south-macushla (403) - camps: 111009000001198
- https://parks.qld.gov.au/parks/hinchinbrook/camping/sunset-beach (403) - camps: 111009000001200
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/dorrigo-south-camping-area (403) - camps: 111009000001446
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/mv-beagle-camping-area (403) - camps: 111009000001443
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/mv-natone-camping-area (403) - camps: 111009000001444
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/pelican-bay (403) - camps: 111009000001447
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/sarawak-west-camping-area (403) - camps: 111009000001442
- https://parks.qld.gov.au/parks/inskip-peninsula/camping/ss-dorrigo-camping-area (403) - camps: 111009000001445
- https://parks.qld.gov.au/parks/isla-gorge/camping/isla-gorge (403) - camps: 111009000001343
- https://parks.qld.gov.au/parks/jimna/camping/peach-trees-wheelchair-friendly (403) - camps: 111009000001489
- https://parks.qld.gov.au/parks/keppel-bay-islands/camping/divided-island (403) - camps: 111009000001367
- https://parks.qld.gov.au/parks/keppel-bay-islands/camping/humpy-island (403) - camps: 111009000001364
- https://parks.qld.gov.au/parks/keppel-bay-islands/camping/miall-island (403) - camps: 111009000001362
- https://parks.qld.gov.au/parks/keppel-bay-islands/camping/middle-island (403) - camps: 111009000001363
- https://parks.qld.gov.au/parks/keppel-bay-islands/camping/pelican-island (403) - camps: 111009000001365
- https://parks.qld.gov.au/parks/kgari-fraser/camping/awinya-creek (403) - camps: 111009000001402
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-1 (403) - camps: 111009000001425
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-2 (403) - camps: 111009000001419
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-3 (403) - camps: 111009000001412
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-6 (403) - camps: 111009000001436
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-7 (403) - camps: 111009000001433
- https://parks.qld.gov.au/parks/kgari-fraser/camping/beach-camping-zone-9 (403) - camps: 111009000001391
- https://parks.qld.gov.au/parks/kgari-fraser/camping/bowal-creek (403) - camps: 111009000001401
- https://parks.qld.gov.au/parks/kgari-fraser/camping/bowarrady-creek (403) - camps: 111009000001403
- https://parks.qld.gov.au/parks/kgari-fraser/camping/central-station-tent (403) - camps: 111009000001417
- https://parks.qld.gov.au/parks/kgari-fraser/camping/coolooloi-creek (403) - camps: 111009000001432
- https://parks.qld.gov.au/parks/kgari-fraser/camping/cornwells-camping-area-fenced (403) - camps: 111009000001413
- https://parks.qld.gov.au/parks/kgari-fraser/camping/dundubara-tent (403) - camps: 111009000001434
- https://parks.qld.gov.au/parks/kgari-fraser/camping/dundubara-trailer (403) - camps: 111009000001435
- https://parks.qld.gov.au/parks/kgari-fraser/camping/eli-camping-area-fenced (403) - camps: 111009000001439
- https://parks.qld.gov.au/parks/kgari-fraser/camping/garrys-anchorage (403) - camps: 111009000001429
- https://parks.qld.gov.au/parks/kgari-fraser/camping/moon-point (403) - camps: 111009000001407
- https://parks.qld.gov.au/parks/kgari-fraser/camping/one-tree-camping-area-fenced (403) - camps: 111009000001420
- https://parks.qld.gov.au/parks/kgari-fraser/camping/ungowa-trailer (403) - camps: 111009000001428
- https://parks.qld.gov.au/parks/kgari-fraser/camping/waddy-point-beachfront-tent (403) - camps: 111009000001395
- https://parks.qld.gov.au/parks/kgari-fraser/camping/waddy-point-beachfront-trailer (403) - camps: 111009000001393
- https://parks.qld.gov.au/parks/kgari-fraser/camping/waddy-point-top-trailer (403) - camps: 111009000001394
- https://parks.qld.gov.au/parks/kgari-fraser/camping/wathumba-tent (403) - camps: 111009000001400
- https://parks.qld.gov.au/parks/kgari-fraser/camping/wathumba-trailer (403) - camps: 111009000001398
- https://parks.qld.gov.au/parks/kgari-fraser/camping/wongai-camping-area-fenced (403) - camps: 111009000001421
- https://parks.qld.gov.au/parks/kgari-fraser/camping/woralie-creek (403) - camps: 111009000001404
- https://parks.qld.gov.au/parks/koombooloomba/camping/koombooloomba-conservation-park (403) - camps: 111009000001185
- https://parks.qld.gov.au/parks/koombooloomba/camping/koombooloomba-national-park (403) - camps: 111009000001184
- https://parks.qld.gov.au/parks/kroombit-tops/camping/razorback (403) - camps: 111009000001386
- https://parks.qld.gov.au/parks/kutini-payamu/camping/chilli-beach (403) - camps: 111009000001142
- https://parks.qld.gov.au/parks/kutini-payamu/camping/cooks-hut (403) - camps: 111009000001143
- https://parks.qld.gov.au/parks/kutini-payamu/camping/gordon-creek (403) - camps: 111009000001145
- https://parks.qld.gov.au/parks/kutini-payamu/camping/rainforest (403) - camps: 111009000001144
- https://parks.qld.gov.au/parks/lamington/camping/darlington-remote (403) - camps: 111009000001583
- https://parks.qld.gov.au/parks/lamington/camping/echo-point (403) - camps: 111009000001576
- https://parks.qld.gov.au/parks/lamington/camping/illinbah (403) - camps: 111009000001582
- https://parks.qld.gov.au/parks/lamington/camping/lost-world-creek-remote (403) - camps: 111009000001580
- https://parks.qld.gov.au/parks/lamington/camping/point-lookout-remote (403) - camps: 111009000001573
- https://parks.qld.gov.au/parks/lamington/camping/running-creek-remote (403) - camps: 111009000001572
- https://parks.qld.gov.au/parks/lamington/camping/stinson-remote (403) - camps: 111009000001574
- https://parks.qld.gov.au/parks/lindeman-islands/camping/boat-port (403) - camps: 111009000001268
- https://parks.qld.gov.au/parks/lindeman-islands/camping/neck-bay (403) - camps: 111009000001269
- https://parks.qld.gov.au/parks/lochern/camping/broadwater-waterhole (403) - camps: 111009000001311
- https://parks.qld.gov.au/parks/main-range-cp/camping/glen-rock (403) - camps: 111009000001528
- https://parks.qld.gov.au/parks/main-range/camping/manna-gum (403) - camps: 111009000001618
- https://parks.qld.gov.au/parks/main-range/camping/mount-steamer-saddle-remote (403) - camps: 111009000001547
- https://parks.qld.gov.au/parks/main-range/camping/poplar-flat (403) - camps: 111009000001619
- https://parks.qld.gov.au/parks/main-range/camping/spicers-gap (403) - camps: 111009000001534
- https://parks.qld.gov.au/parks/mapleton/camping/gheerulla (403) - camps: 111009000001478
- https://parks.qld.gov.au/parks/mariala/camping/mariala-rockpools (403) - camps: 111009000001318
- https://parks.qld.gov.au/parks/mariala/camping/no3-bore (403) - camps: 111009000001317
- https://parks.qld.gov.au/parks/mia-mia/camping/mia-mia (403) - camps: 111009000001307
- https://parks.qld.gov.au/parks/misty-mountains/camping/downey-creek (403) - camps: 111009000001176
- https://parks.qld.gov.au/parks/misty-mountains/camping/hinson-creek (403) - camps: 111009000001177
- https://parks.qld.gov.au/parks/misty-mountains/camping/walters-waterhole (403) - camps: 111009000001180
- https://parks.qld.gov.au/parks/molle-islands/camping/cockatoo-beach (403) - camps: 111009000001249
- https://parks.qld.gov.au/parks/molle-islands/camping/denman-island (403) - camps: 111009000001254
- https://parks.qld.gov.au/parks/molle-islands/camping/planton-island (403) - camps: 111009000001251
- https://parks.qld.gov.au/parks/molle-islands/camping/sandy-bay-long-island (403) - camps: 111009000001265
- https://parks.qld.gov.au/parks/molle-islands/camping/sandy-bay-south-molle-island (403) - camps: 111009000001253
- https://parks.qld.gov.au/parks/molle-islands/camping/tancred-island (403) - camps: 111009000001255
- https://parks.qld.gov.au/parks/moogerah-peaks/camping/frog-buttress (403) - camps: 111009000001615
- https://parks.qld.gov.au/parks/moogerah-peaks/camping/mount-french (403) - camps: 111009000001616
- https://parks.qld.gov.au/parks/mount-barney/camping/ballow-creek-junction-remote (403) - camps: 111009000001558
- https://parks.qld.gov.au/parks/mount-barney/camping/barney-gorge-junction-remote (403) - camps: 111009000001564
- https://parks.qld.gov.au/parks/mount-barney/camping/barrabool-remote (403) - camps: 111009000001561
- https://parks.qld.gov.au/parks/mount-barney/camping/boonah-border-gate-remote (403) - camps: 111009000001606
- https://parks.qld.gov.au/parks/mount-barney/camping/burrajum-peak-remote-bush-camp (403) - camps: 111009000001560
- https://parks.qld.gov.au/parks/mount-barney/camping/cleared-ridge-remote (403) - camps: 111009000001565
- https://parks.qld.gov.au/parks/mount-barney/camping/montserrat-lookout-remote (403) - camps: 111009000001557
- https://parks.qld.gov.au/parks/mount-barney/camping/mount-may-saddle-remote (403) - camps: 111009000001571
- https://parks.qld.gov.au/parks/mount-barney/camping/old-hut-site-remote (403) - camps: 111009000001562
- https://parks.qld.gov.au/parks/mount-barney/camping/paddys-plain-remote (403) - camps: 111009000001570
- https://parks.qld.gov.au/parks/mount-barney/camping/rum-jungle-remote (403) - camps: 111009000001563
- https://parks.qld.gov.au/parks/mount-barney/camping/skull-camp-remote (403) - camps: 111009000001569
- https://parks.qld.gov.au/parks/mount-barney/camping/t-junction-remote (403) - camps: 111009000001559
- https://parks.qld.gov.au/parks/mount-barney/camping/yamahra-creek-remote (403) - camps: 111009000001566
- https://parks.qld.gov.au/parks/mount-walsh/camping/mount-walsh (403) - camps: 111009000001346
- https://parks.qld.gov.au/parks/naree-budjong-djara/camping/blaksley-camping-area (403) - camps: 111009000001510
- https://parks.qld.gov.au/parks/newry-islands/camping/newry-island (403) - camps: 111009000001282
- https://parks.qld.gov.au/parks/newry-islands/camping/outer-newry-island (403) - camps: 111009000001283
- https://parks.qld.gov.au/parks/newry-islands/camping/tugs-point-rabbit-island (403) - camps: 111009000001281
- https://parks.qld.gov.au/parks/nuga-nuga/camping/nuga-nuga-remote (403) - camps: 111009000001339
- https://parks.qld.gov.au/parks/orpheus-island/camping/pioneer-bay (403) - camps: 111009000001216
- https://parks.qld.gov.au/parks/orpheus-island/camping/south-beach (403) - camps: 111009000001218
- https://parks.qld.gov.au/parks/paluma-range/camping/big-crystal-creek (403) - camps: 111009000001222
- https://parks.qld.gov.au/parks/porcupine-gorge/camping/pyramid (403) - camps: 111009000001226
- https://parks.qld.gov.au/parks/russell-river/camping/graham-range (403) - camps: 111009000001170
- https://parks.qld.gov.au/parks/scenic-rim-trail/camping/scenic-rim-trail-walkers-camps (403) - camps: 111009000001527
- https://parks.qld.gov.au/parks/smith-islands/camping/roylen-bay (403) - camps: 111009000001271
- https://parks.qld.gov.au/parks/south-cumberland-islands/camping/cockermouth-island (403) - camps: 111009000001272
- https://parks.qld.gov.au/parks/south-cumberland-islands/camping/refuge-bay-scawfell-island (403) - camps: 111009000001273
- https://parks.qld.gov.au/parks/south-cumberland-islands/camping/singapore-bay (403) - camps: 111009000001274
- https://parks.qld.gov.au/parks/south-cumberland-islands/camping/turtle-beach-st-bees-island (403) - camps: 111009000001277
- https://parks.qld.gov.au/parks/springbrook/camping/the-settlement (403) - camps: 111009000001585
- https://parks.qld.gov.au/parks/sundown/camping/burrows-waterhole (403) - camps: 111009000001600
- https://parks.qld.gov.au/parks/sundown/camping/nundubbermere-falls (403) - camps: 111009000001598
- https://parks.qld.gov.au/parks/sundown/camping/red-rock-gorge (403) - camps: 111009000001599
- https://parks.qld.gov.au/parks/sundown/camping/sundown-remote (403) - camps: 111009000001603
- https://parks.qld.gov.au/parks/teerk-roo-ra/camping/platypus-bay (403) - camps: 111009000001508
- https://parks.qld.gov.au/parks/thrushton/camping/thrushton-homestead (403) - camps: 111009000001327
- https://parks.qld.gov.au/parks/thrushton/camping/thrushton-woolshed (403) - camps: 111009000001328
- https://parks.qld.gov.au/parks/tolderodden/camping/tolderodden (403) - camps: 111009000001344
- https://parks.qld.gov.au/parks/tuan/camping/log-dump (403) - camps: 111009000001441
- https://parks.qld.gov.au/parks/tully/camping/cochable-creek (403) - camps: 111009000001181
- https://parks.qld.gov.au/parks/tully/camping/tully-gorge (403) - camps: 111009000001183
- https://parks.qld.gov.au/parks/turtle-group/camping/nymph-island (403) - camps: 111009000001150
- https://parks.qld.gov.au/parks/turtle-group/camping/turtle-group-a (403) - camps: 111009000001147
- https://parks.qld.gov.au/parks/turtle-group/camping/turtle-group-b (403) - camps: 111009000001148
- https://parks.qld.gov.au/parks/turtle-group/camping/turtle-group-f (403) - camps: 111009000001149
- https://parks.qld.gov.au/parks/welford/camping/little-boomerang-waterhole (403) - camps: 111009000001314
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/chance-bay-whitsunday-island (403) - camps: 111009000001264
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/crayfish-beach-hook-island (403) - camps: 111009000001609
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/curlew-beach-hook-island (403) - camps: 111009000001612
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/dugong-beach-whitsunday-island (403) - camps: 111009000001261
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/joes-beach-whitsunday-island (403) - camps: 111009000001260
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/naris-beach-whitsunday-island (403) - camps: 111009000001259
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/northern-spit-henning-island (403) - camps: 111009000001257
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/steens-beach-hook-island (403) - camps: 111009000001611
- https://parks.qld.gov.au/parks/whitsunday-islands/camping/whitehaven-beach-whitsunday-island (403) - camps: 111009000001263
- https://parks.qld.gov.au/parks/wild-cattle-island/camping/wild-cattle-island-remote (403) - camps: 111009000001372
- https://parks.qld.gov.au/parks/wongi/camping/wongi-waterholes (403) - camps: 111009000001390
- https://parks.qld.gov.au/parks/wooroonooran-goldsborough-valley/camping/goldsborough-valley (403) - camps: 111009000001166
- https://parks.qld.gov.au/parks/wooroonooran-goldsborough-valley/camping/goldsborough-valley-bora-ground (403) - camps: 111009000001167
- https://parks.qld.gov.au/parks/wooroonooran-palmerston/camping/henrietta-creek (403) - camps: 111009000000884
- https://parks.qld.gov.au/parks/wuthara-cypal/camping/wuthura-island (403) - camps: 111009000001141
- https://townsville.qld.gov.au/ (403) - camps: n316605165
- https://www.cairns.qld.gov.au/experience-cairns/parks-beaches-community-venues/camping-and-caravan (403) - camps: w499187866
- https://www.cairns.qld.gov.au/experience-cairns/parks-beaches-community-venues/camping-and-caravan/conditions-of-use-for-council-campgrounds (403) - camps: n1811160119, n316605067
- https://www.townsville.qld.gov.au/facilities-and-recreation/parks-beaches-and-community-venues/gardens-trails-and-camping/camping-caravan-and-rv-sites (403) - camps: n1811162953, n1811163634, n316605165, w484486229, w484667060
- https://www.townsville.qld.gov.au/facilities-and-recreation/parks-beaches-and-community-venues/gardens-trails-and-camping/lake-paluma (403) - camps: w451709218
- https://www.townsville.qld.gov.au/facilities-and-recreation/parks-beaches-and-community-venues/parks-trails-and-camping/lake-paluma (403) - camps: w451709218
- https://www.townsville.qld.gov.au/facilities-and-recreation/parks-beaches-and-community-venues/popular-parks-and-playgrounds/parks/bluewater-park-and-urban-forest (403) - camps: n1811162953

### Unreachable (12)

- http://www.derm.qld.gov.au/parks/benarkin/camping.html#clancys_camping_area (connection error) - camps: w46604473
- http://www.derm.qld.gov.au/parks/girraween/camping.html (connection error) - camps: n1104735539, w566678126
- http://www.npsr.qld.gov.au/parks/palmer-goldfield (connection error) - camps: n8373474517
- https://boonahshowsociety.org.au/caravan-park/ (connection error) - camps: n1811163059
- https://centralqueenslandhighlands.com.au/wp-content/uploads/2025/10/202526-Central-Queensland-Highlands-Visitor-Guide-SP.pdf (connection error) - camps: n14158694301, n1811196499, n1811201104, n4431729189, w1292002291
- https://prostongolfclub.org.au/camping/ (TLS error) - camps: n12311836631
- https://visitsouthburnett.com.au/directory/placestostay/wooroolin-48-hour-free-caravan-stop/ (connection error) - camps: n1811205160
- https://woodfordshow.com/show/ (connection error) - camps: w433804748
- https://woodfordshow.com/show/camping/ (connection error) - camps: w433804748
- https://www.npsr.qld.gov.au/parks/burrum-coast/camping.html (TLS error) - camps: n3270481586
- https://www.npsr.qld.gov.au/parks/conondale/camping.html (TLS error) - camps: w141003862, w142230751, w142230752
- https://www.npsr.qld.gov.au/parks/mapleton-forest/camping.html#gheerulla_camping_area (TLS error) - camps: n1811176705

### Broken (page gone or moved without redirect) (15)

- https://malenyshowsociety.org.au/camping/ (404) - camps: n1811184970
- https://quilpie.qld.gov.au/wp-content/uploads/2019/06/C.03-Caravan-and-camping-policy.pdf (404) - camps: n12167193460, n13959604101, n9143678790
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

### Recovered on retry, now in the fingerprint list (4)

- https://parks.qld.gov.au/parks/broad-sound-islands/camping/aquila-island (200) - camps: 111009000001306
- https://parks.qld.gov.au/parks/carnarvon-great-walk/camping/consuelo (200) - camps: 111009000001338
- https://parks.qld.gov.au/parks/danbulla/camping/kauri-creek (200) - camps: 111009000000882
- https://parks.qld.gov.au/parks/hinchinbrook/camping/south-zoe-bay (200) - camps: 111009000001206

## South Australia

### Unreachable (3)

- https://edithburghcaravanpark.com (TLS error) - camps: way/1061043189
- https://gulfhavencaravanpark.com.au (TLS error) - camps: way/266076573
- https://stansburycaravanpark.com (TLS error) - camps: way/1031115298

### Broken (page gone or moved without redirect) (3)

- https://southaustralia.com/products/murray-river-lakes-and-coorong/accommodation/narrung-ferry-camp-ground (404) - camps: way/1570524274
- https://www.parks.sa.gov.au/know-before-you-go/closures-and-alerts/mount-remarkable-national-park-15 (404) - camps: 67320, 69837
- https://www.parks.sa.gov.au/know-before-you-go/closures-and-alerts/ngarkat-conservation-park-15 (404) - camps: 73218

### Recovered on retry, now in the fingerprint list (1)

- https://www.karoonda.com/stay/caravan-tourist-parks (200) - camps: node/1811180131

## Tasmania

## Western Australia

## Northern Territory

### Recovered on retry, now in the fingerprint list (2)

- https://nt.gov.au/leisure/parks-reserves/find-a-park/find-a-park-to-visit/limmen-national-park (200) - camps: NT-BOOK-109, NT-BOOK-110, NT-BOOK-111, NT-BOOK-113, NT-BOOK-114 (+9)
- https://nt.gov.au/parks/find-a-park/watarrka-national-park (200) - camps: NT-BOOK-200

## Quarterly rescan 2027-Q1 — 1 January 2027

The summary table above is from the January monthly recheck. No block below was bypassed.

### Blocked

- https://parks.qld.gov.au/robots.txt (403) - QLD park links
- https://parks.qld.gov.au/sitemap.xml (403) - QLD park links
- https://www.exploreoutdoors.vic.gov.au/robots.txt (403) - VIC park links
- https://www.exploreoutdoors.vic.gov.au/sitemap.xml (403) - VIC park links
- https://www.austrade.gov.au/en/site-information/site-disclaimer (403) - TRA tourism regions licence check

### Unavailable

- https://geo.abs.gov.au/arcgis/rest/services/ASGS2021/TR/FeatureServer/0?f=json (503) - NSW and QLD tourism regions
- https://geo.abs.gov.au/arcgis/rest/services?f=json (503) - NSW and QLD tourism regions

## Quarterly rescan 2027-Q1 — 2 January 2027

The summary table above is from the January monthly recheck. No block below was bypassed.

### Blocked

- https://bcs-prod-assets.s3.ap-southeast-2.amazonaws.com/robots.txt (403) - Bass Coast supplementary local-law document; read from the council's own domain instead.
- https://hdp-au-prod-app-blrt-mysay-files.s3.ap-southeast-2.amazonaws.com/robots.txt (403) - Ballarat supplementary local-law review report.
- https://www.boroondara.vic.gov.au/media/file/amenity-local-law-2019-2029.pdf - not requested; disallowed by robots.txt.

### Unavailable

- https://www.benalla.vic.gov.au/ (TLS certificate verification failed: unable to get local issuer certificate) - Benalla Rural City; council remains pending.
- https://www.benalla.vic.gov.au/robots.txt (TLS certificate verification failed) - Benalla Rural City.
- https://alp-dev.symphony3.com/sites/default/files/Community_Local_Law_0.pdf (TLS error) - Alpine Shire development-host link; local law read from the official council domain.

## Quarterly rescan 2027-Q1 — 2 January 2027, remaining councils (one-shot finish)

The remaining 374 councils were checked in parallel by state on 2 January 2027 (AEDT). Plain requests only; each failure was retried once. No block was bypassed, and robots.txt rules were respected. Councils below could not be checked from an official source. The summary table at the top of this file is from the January monthly recheck and is unchanged.

| State | Blocked councils |
|---|---:|
| Victoria | 7 |
| New South Wales | 10 |
| Queensland | 6 |
| South Australia | 47 |
| Tasmania | 5 |
| Total | 75 |

### VIC and TAS (from the vic-tas part)


2 January 2027 (AEDT). No blocks were bypassed.

#### Councils that could not be checked

- **VIC — Benalla Rural City**: <https://www.benalla.vic.gov.au> — TLS certificate verification failed on the single retry today.
- **VIC — Greater Shepparton City**: <https://greatershepparton.com.au> — TLS connection failed after a retry.
- **VIC — Latrobe City**: <https://www.latrobe.vic.gov.au> — Requests timed out, and the sitemap returned HTTP 403 after retries.
- **VIC — Maribyrnong City**: <https://www.maribyrnong.vic.gov.au> — HTTP 403 after a retry.
- **VIC — Warrnambool City**: <https://www.warrnambool.vic.gov.au> — HTTP 403 after a retry.
- **VIC — Port Phillip City**: <https://www.portphillip.vic.gov.au> — HTTP 429 (too many requests) after a retry.
- **VIC — Moonee Valley City**: <https://www.mvcc.vic.gov.au> — Homepage returned HTTP 200 with no readable content, including on retry; sitemaps returned HTTP 404.
- **TAS — Circular Head**: <https://www.circularhead.tas.gov.au> — HTTP 403 after a retry.
- **TAS — Derwent Valley**: <https://www.derwentvalley.tas.gov.au> — HTTP 403 after a retry.
- **TAS — Latrobe**: <https://www.latrobe.tas.gov.au> — HTTP 403 after a retry.
- **TAS — King Island**: <https://www.kingisland.tas.gov.au> — HTTP 202 with no readable content, including on retry.
- **TAS — Kingborough**: <https://www.kingborough.tas.gov.au> — Pages returned HTTP 200 with no readable content, including on retry.

#### Blocked requests

- **VIC — Benalla Rural City**: <https://www.benalla.vic.gov.au/robots.txt> — TLS certificate verification failed; single retry today.
- **VIC — Brimbank City**: <https://serviceapi.brimbank.vic.gov.au:7064/robots.txt> — TLS connection error; 2 attempt(s). Other pages on this council website were readable.
- **VIC — Buloke Shire**: <https://www.buloke.vic.gov.au/contract-no-c129-2024/25> — HTTP 403; 2 attempt(s). Other pages on this council website were readable.
- **VIC — Greater Shepparton City**: <https://greatershepparton.com.au/robots.txt> — TLS connection error; 2 attempt(s).
- **VIC — Latrobe City**: <https://www.latrobe.vic.gov.au/> — Connection timed out; 2 attempt(s).
- **VIC — Latrobe City**: <https://www.latrobe.vic.gov.au/robots.txt> — Connection timed out; 2 attempt(s).
- **VIC — Latrobe City**: <https://www.latrobe.vic.gov.au/sitemap.xml> — HTTP 403; 2 attempt(s).
- **VIC — Maribyrnong City**: <https://www.maribyrnong.vic.gov.au/> — HTTP 403; 2 attempt(s).
- **VIC — Port Phillip City**: <https://www.portphillip.vic.gov.au/robots.txt> — HTTP 429; 2 attempt(s).
- **VIC — South Gippsland Shire**: <https://www.southgippsland.vic.gov.au/wp-sitemap.xml> — HTTP 403; 2 attempt(s). Other pages on this council website were readable.
- **VIC — Warrnambool City**: <https://www.warrnambool.vic.gov.au/> — HTTP 403; 2 attempt(s).
- **TAS — Circular Head**: <https://www.circularhead.tas.gov.au/robots.txt> — HTTP 403; 2 attempt(s).
- **TAS — Derwent Valley**: <https://www.derwentvalley.tas.gov.au/robots.txt> — HTTP 403; 2 attempt(s).
- **TAS — Kentish**: <https://www.kentish.tas.gov.au/community/community-safety/emergency-accommodation-and-support> — HTTP 403; 2 attempt(s). Other pages on this council website were readable.
- **TAS — Kentish**: <https://www.kentish.tas.gov.au/council/major-projects/kentish-park-camping> — HTTP 403; 2 attempt(s). Other pages on this council website were readable.
- **TAS — Kentish**: <https://www.kentish.tas.gov.au/search?query=camping> — HTTP 403; 2 attempt(s). Other pages on this council website were readable.
- **TAS — King Island**: <https://www.kingisland.tas.gov.au/> — HTTP 202; also returned HTTP 202.
- **TAS — King Island**: <https://www.kingisland.tas.gov.au/robots.txt> — HTTP 202; retried.
- **TAS — King Island**: <https://www.kingisland.tas.gov.au/sitemap.xml> — HTTP 202; also returned HTTP 202.
- **TAS — King Island**: <https://www.kingisland.tas.gov.au/sitemap_index.xml> — HTTP 202; also returned HTTP 202.
- **TAS — King Island**: <https://www.kingisland.tas.gov.au/wp-sitemap.xml> — HTTP 202; also returned HTTP 202.
- **TAS — Latrobe**: <https://www.latrobe.tas.gov.au/> — HTTP 403; 2 attempt(s).

#### Empty responses

- **VIC — Moonee Valley**: <https://www.mvcc.vic.gov.au/> — HTTP 200 with empty extracted content; same on retry.
- **TAS — Kingborough**: <https://www.kingborough.tas.gov.au/kingborough/about/tourism/> and other pages — HTTP 200 with no readable content; same on retry.

#### Not requested because of robots.txt

- **VIC — Campaspe Shire**: <https://www.campaspe.vic.gov.au/SchoolHolidays> — disallowed by robots.txt.
- **VIC — Golden Plains Shire**: <https://www.goldenplains.vic.gov.au/search/content?csq=camping> — disallowed by robots.txt.
- **VIC — Golden Plains Shire**: <https://www.goldenplains.vic.gov.au/sites/default/files/2026-07/Camping%20On%20Private%20Land%20with%20a%20Dwelling%20Application%20Form.pdf> — disallowed by robots.txt.
- **VIC — Golden Plains Shire**: <https://www.goldenplains.vic.gov.au/sites/default/files/2026-07/Camping%20On%20Private%20Vacant%20Land%20Application%20Form.pdf> — disallowed by robots.txt.
- **VIC — Greater Dandenong City**: <https://www.greaterdandenong.vic.gov.au/search/content?keys=camping> — disallowed by robots.txt.
- **VIC — Manningham City**: <https://www.manningham.vic.gov.au/search?keys=camping> — disallowed by robots.txt.
- **VIC — Mansfield Shire**: <https://www.mansfield.vic.gov.au/search?search_api_fulltext=camping> — disallowed by robots.txt.
- **VIC — Whitehorse City**: <https://www.whitehorse.vic.gov.au/search/global?keys=camping> — disallowed by robots.txt.
- **VIC — Wodonga City**: <https://www.wodonga.vic.gov.au/Portals/0/Documents/2024/Designated Overnight Rest areas.pdf?ver=5TNLQlmW2RdV7yUR7miv4w%3d%3d> — disallowed by robots.txt.
- **VIC — Wyndham City**: <https://www.wyndham.vic.gov.au/search?query=camping> — disallowed by robots.txt.
- **VIC — Wyndham City**: <https://www.wyndham.vic.gov.au/venues/werribee-visitor-information-centre> — disallowed by robots.txt.
- **VIC — Wyndham City**: <https://www.wyndham.vic.gov.au/whats-on/e2-young-engineers-summer-holiday-stem-lego-robotics-camps-tarneit> — disallowed by robots.txt.
- **VIC — Wyndham City**: <https://www.wyndham.vic.gov.au/whats-on/e2-young-engineers-summer-holiday-stem-lego-robotics-camps-truganina> — disallowed by robots.txt.
- **VIC — Wyndham City**: <https://www.wyndham.vic.gov.au/whats-on/outdoors-all-inclusive-camping-experience> — disallowed by robots.txt.
- **VIC — Yarra City**: <https://www.yarracity.vic.gov.au/search/content?search_api_fulltext=camping> — disallowed by robots.txt.

### NSW (from the nsw part)


Plain requests only; each failure retried once. No block was bypassed. robots.txt rules were respected.

| Council | URL | Reason | Live camps in council |
|---|---|---|---|
| Balranald Shire | https://www.balranald.nsw.gov.au/ | Homepage and sitemap HTTP 403. A later business page also HTTP 403. robots.txt HTTP 200. | 11 |
| Eurobodalla Shire | https://www.esc.nsw.gov.au/robots.txt | robots.txt HTTP 403. Council pages not requested. | 21 |
| Hawkesbury City | https://www.hawkesbury.nsw.gov.au/ | Homepage and camping pages (Upper Colo Reserve, fees and charges, make a booking, FAQs, terms) HTTP 403. Sitemap readable. One camping index page returned 200 but had no camp details. | 13 |
| Maitland City | https://www.maitland.nsw.gov.au/robots.txt | First attempt timed out; retry robots.txt HTTP 403. Pages not requested. | 1 |
| Moree Plains Shire | https://www.mpsc.nsw.gov.au/ | Homepage HTTP 500, retried, still HTTP 500. Sitemap listed only the homepage and a markets page. | 16 |
| Orange City | https://www.orange.nsw.gov.au/ | Homepage and showground pages HTTP 520, including retry. | 2 |
| Port Stephens | https://www.portstephens.nsw.gov.au/community/community-venues/holiday-parks | Homepage HTTP 200, but holiday parks, caravan parks and tourism pages HTTP 403. | 4 |
| Randwick City | https://www.randwick.nsw.gov.au/robots.txt | robots.txt HTTP 403. Pages not requested. | 0 |
| Sutherland Shire | https://www.sutherlandshire.nsw.gov.au/robots.txt | robots.txt HTTP 403. Pages not requested. | 7 |
| Wollongong City | https://www.wollongong.nsw.gov.au/robots.txt | robots.txt HTTP 403. Pages not requested. | 6 |

#### Other source failures that did not block the council

| Council | URL | Reason |
|---|---|---|
| Carrathool Shire | https://carrathool.nsw.gov.au/wp-content/uploads/Council-Policy/075-Caravan-Parks-Long-Term-Residents-Policy-v6.pdf | Disallowed by robots.txt; not fetched. |
| Forbes Shire | ArticleDocuments tourism PDFs | Disallowed by robots.txt; not fetched. |
| Liverpool City | https://www.liverpool.nsw.gov.au/venues/places-to-visit | HTTP 403. Homepage readable. |
| Narromine Shire | https://narromine.nsw.gov.au/community/showground-hall | SSL error, retried. Other Narromine pages were read. |
| Nambucca Valley | Gumma brochure February 2026 PDF | HTTP 404. Older Gumma brochure was read. |
| Snowy Valleys | Batlow Showgrounds page | HTTP 404. |
| Tenterfield Shire | https://www.tenterfield.nsw.gov.au/about-tenterfield/visit-tenterfield | Connection aborted, retried, aborted again. Parks page was readable. |
| Walgett Shire | Walgett and Collarenebri camping ground pages | HTTP 200 but no extractable text. |
| Yass Valley | Yass caravan park page | HTTP 404. |
| Tamworth Regional | Manilla Showground committee page | HTTP 403. Other Tamworth pages readable. |

### QLD (from the qld part)


Plain requests only; each failure retried once. No block was bypassed.

| Council | URL | Reason | Live camps in council |
|---|---|---|---|
| Cairns Regional | https://www.cairns.qld.gov.au/robots.txt | robots.txt HTTP 403, twice. Council camping pages not requested. CMCA operator page for Greenpatch was readable. | 13 |
| Townsville City | https://www.townsville.qld.gov.au/robots.txt | robots.txt HTTP 403, twice. Camping pages not requested. | 26 |
| Mareeba Shire | https://msc.qld.gov.au/robots.txt | robots.txt HTTP 403, twice. Camping page not requested. | 24 |
| Douglas Shire | https://douglas.qld.gov.au/camping-grounds-caravan-parks/ | HTTP 403, twice. | 11 |
| Palm Island Aboriginal Shire | https://www.palmisland.qld.gov.au/ | TLS SSLError, twice. | 0 |
| Cherbourg Aboriginal Shire | https://www.cherbourg.qld.gov.au/ | HTTP 202, then connection aborted on retry. | 0 |

#### Other source failures that did not block the council

| Council | URL | Reason |
|---|---|---|
| Central Highlands Regional | https://www.centralhighlands.qld.gov.au/ | TLS failure. Council pages on https://chrc.qld.gov.au/ were read. |
| Central Highlands Regional | https://centralqueenslandhighlands.com.au/ | Connection aborted, including visitor guide PDF. |
| Moreton Bay City | https://woodfordshow.com/show/camping/ | Connection aborted. Council pages were read. |
| Scenic Rim Regional | https://boonahshowsociety.org.au/caravan-park/ | Connection aborted. Council campgrounds page was read. |
| Rockhampton Regional | https://www.explorerockhampton.com.au/ listing pages | Three accommodation listing pages returned 502 or connection aborted after retry. Kershaw Gardens and council showgrounds pages were read. |
| Moreton Bay City | https://cabooltureshowgrounds.com.au/ | Bot-check HTTP 403. Not bypassed. |
| Gympie Regional | https://www.goomerishow.com.au/camping | HTTP 404. |
| Quilpie Shire | camping policy PDF | HTTP 404. |
| Barcoo Shire | old mtree URLs | HTTP 404; replacement Visit Barcoo pages read. |
| Mackay Regional | old camping URLs | HTTP 404; replacement council pages read. |

robots.txt disallowed, not requested: Goondiwindi show Newbook booking pages; Mackay openforms booking form. parks.des.qld.gov.au and parks.qld.gov.au robots.txt HTTP 403; those QPWS pages were not requested.

### SA (from the sa part)


Plain requests only; each failure retried once. No block was bypassed.

| Council | URL | Reason | Live camps in council |
|---|---|---|---|
| Adelaide Plains Council | https://www.apc.sa.gov.au/ | robots.txt HTTP 403, twice | port-parham-foreshore |
| Alexandrina Council | https://www.alexandrina.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| Campbelltown City Council | https://www.campbelltown.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | 0 |
| City of Charles Sturt | https://www.charlessturt.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | 0 |
| City of Mitcham | https://www.mitchamcouncil.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| City of Port Adelaide Enfield | https://www.cityofpae.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| City of Prospect | https://www.prospect.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| City of Tea Tree Gully | https://www.cttg.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| City of Victor Harbor | https://www.victor.sa.gov.au/ | robots.txt HTTP 403, twice | natunyuru-ngawanthi-sand-dunes-campground, waitpinga-campground |
| Clare and Gilbert Valleys Council | https://www.claregilbertvalleys.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| Coorong District Council | https://www.coorong.sa.gov.au/ | robots.txt HTTP 403, twice | bucks-camp-campground, kartoo-road-campsites, long-point-campground-71638, loop-road-hooded-plover-campground, loop-road-malleefowl-campground, mark-point-campground, narrung-ferry-campground, parnka-point-pelican-campground |
| Copper Coast Council | https://www.coppercoast.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| District Council of Elliston | https://www.elliston.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| District Council of Robe | https://www.council.robe.sa.gov.au/ | TLS failure on robots.txt (SSL unexpected EOF), twice | old-man-lake-campground, the-gums-campground |
| Kangaroo Island Council | https://www.kangarooisland.sa.gov.au/ | robots.txt HTTP 403, twice | american-river-campground, antechamber-bay-campground, brown-beach-campground, chapman-river-campground, discovery-lagoon-campsite, duck-lagoon-campground, d-estrees-bay-campground, harvey-s-return-campground, murray-lagoon-campground, rocky-river-campground, stokes-bay-campground, vivonne-bay-campground, western-river-campground |
| Kingston District Council | https://www.kingstondc.sa.gov.au/ | robots.txt HTTP 403, twice | 28-mile-crossing-campground, 42-mile-crossing-campground, wreck-crossing-campground |
| Light Regional Council | https://www.light.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| Mid Murray Council | https://www.mid-murray.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| Municipal Council of Roxby Downs | https://www.roxbydowns.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | 0 |
| Naracoorte Lucindale Council | https://www.naracoortelucindale.sa.gov.au/ | robots.txt HTTP 403, twice | black-cockatoo-bush-camp, lucindale-caravan-park |
| Northern Areas Council | https://www.nacouncil.sa.gov.au/ | robots.txt HTTP 403, twice | laura-community-caravan-park |
| Port Augusta City Council | https://www.portaugusta.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | 0 |
| Port Pirie Regional Council | https://www.pirie.sa.gov.au/ | robots.txt HTTP 403, twice | crystal-brook-community-caravan-park |
| Renmark Paringa Council | https://www.renmarkparinga.sa.gov.au/ | robots.txt HTTP 403, twice | border-cliffs-campground |
| Southern Mallee District Council | https://www.southernmallee.sa.gov.au/ | robots.txt HTTP 403, twice | box-flat-campground, comet-bore-campground, coxs-windmill-campground, karte-campground, lameroo-lakeside-caravan-park, pertendi-hut-campground, pine-hut-soak-campground |
| Tatiara District Council | https://www.tatiara.sa.gov.au/ | robots.txt HTTP 403, twice | doggers-hut-campground |
| The Berri Barmera Council | https://www.berribarmera.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The Corporation of the City of Whyalla | https://www.whyalla.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | 0 |
| The Corporation of the Town of Walkerville | https://www.walkerville.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The District Council of Ceduna | https://www.ceduna.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The District Council of Cleve | https://www.cleve.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The District Council of Coober Pedy | https://www.cooberpedy.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The District Council of Franklin Harbour | https://www.franklinharbour.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | 0 |
| The District Council of Karoonda East Murray | https://www.karoonda.sa.gov.au/ | TLS failure on robots.txt (SSL unexpected EOF), twice | karoonda-tourist-park |
| The District Council of Kimba | https://www.kimba.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The District Council of Loxton Waikerie | https://www.loxtonwaikerie.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The District Council of Mount Remarkable | https://www.mtr.sa.gov.au/ | robots.txt HTTP 403, twice | baroota-campground, booleroo-centre-rv-park, mambray-creek-campground |
| The District Council of Orroroo Carrieton | https://www.orroroo.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | 0 |
| The District Council of Peterborough | https://www.peterborough.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The District Council of Streaky Bay | https://www.streakybay.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The District Council of Tumby Bay | https://www.tumbybay.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| The Flinders Ranges Council | https://www.frc.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | flinders-bush-retreats-willow-waters-gorge-bush-camping |
| The Rural City of Murray Bridge | https://www.murraybridge.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |
| Town of Gawler | https://www.gawler.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | 0 |
| Wakefield Regional Council | https://www.wakefieldrc.sa.gov.au/ | TLS failure on robots.txt (SSL unexpected EOF), twice | 0 |
| Wattle Range Council | https://www.wattlerange.sa.gov.au/ | homepage HTTP 403, twice (robots.txt readable) | kotgee-campground, nalawort-campground |
| Wudinna District Council | https://www.wudinna.sa.gov.au/ | robots.txt HTTP 403, twice | 0 |

Other blocked or skipped pages:

- https://www.barungawest.sa.gov.au/tourism: HTTP 403 twice (homepage readable).
- https://www.gawler.sa.gov.au/explore/things-to-do-and-see/accommodation/caravan-parks: HTTP 403 (homepage 403 twice).
- https://www.cityofadelaide.com.au/sitemap.xml and https://www.npsp.sa.gov.au/sitemap.xml: HTTP 403 (homepages readable).
- https://www.barungawest.sa.gov.au/sitemap.xml: HTTP 403 (homepage readable).
- https://book.kangarooisland.sa.gov.au/: disallowed by robots.txt (Disallow: /), not requested.
- https://www.karoonda.com/stay/caravan-tourist-parks (Karoonda East Murray council tourism): TLS failure, twice.
- https://exploremidmurray.com.au/ (Mid Murray): connection closed by remote end, twice.
- https://www.visittatiara.com.au/ (Tatiara): robots.txt HTTP 403.
- https://www.kem.sa.gov.au/robots.txt (Karoonda East Murray): TLS failure.
- https://robe.sa.gov.au/robots.txt: HTTP 403.
- Councils whose own site was blocked but which were checked through an official alternative: Goyder (visitburra.com.au), Yankalilla (visitfleurieucoast.com.au), Port Lincoln (portlincoln.com.au), Lower Eyre (book.bookeasy.com council booking pages), Southern Limestone Coast (book.roommanager.com.au council booking page), Barossa and Mount Barker (ForestrySA campground pages).
