#!/usr/bin/env python3
"""QLD thin-page noindex test: rule checks, plus built-site checks when dist/ exists."""
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import qld_thin_noindex as q

FAILS = []


def expect(cond, label):
    if not cond:
        FAILS.append(label)
        print(" FAIL", label)


TODAY = datetime.date(2027, 1, 2)
thin_row = {"category": "free", "operator": "check", "source_url": "", "checked_date": ""}
camp = {"slug": "example-thin-camp", "source": "osm", "status": "check"}

expect(q.qld_noindex("qld", camp, thin_row, TODAY) is True, "thin QLD OSM camp is noindexed")
expect(q.qld_noindex("nsw", camp, thin_row, TODAY) is False, "other states are never noindexed by this rule")
expect(q.qld_noindex("qld", dict(camp, source="qpws"), thin_row, TODAY) is False, "QPWS camps stay indexable")
for slug in ("walkers-creek", "adder-rock-camping-ground", "sandy-creek-hotel", "atherton-showgrounds", "somerset-park-campground"):
    pass
for slug in ("walkers-creek", "adder-rock-camping-ground", "sandy-creek-hotel", "atherton-showgrounds"):
    expect(q.qld_noindex("qld", dict(camp, slug=slug), thin_row, TODAY) is False, f"Bing exception {slug} stays indexable")
somerset = {"category": "council_park", "operator": "Seqwater", "source_url": "https://experiencesomerset.com.au/stay/caravan-and-camping/", "checked_date": "2026-12-02"}
expect(q.qld_noindex("qld", dict(camp, slug="somerset-park-campground"), somerset, TODAY) is False, "Somerset Park Campground stays indexable")
sunwater = {"category": "free", "operator": "Sunwater", "source_url": "https://www.experiencesomerset.com.au/x", "checked_date": "2026-12-02"}
expect(q.official("https://experiencesomerset.com.au/x", "Sunwater") is True, "Sunwater operator counts on a council domain")
expect(q.official("https://www.goldcoasttouristparks.com.au/parks/x", "Gold Coast Tourist Parks (City of Gold Coast)") is False, "City of Gold Coast is not added")
expect("seqwater.com.au" not in q.COUNCIL_DOMAINS, "seqwater.com.au is not listed as a council domain")

saved = q.QLD_THIN_NOINDEX
q.QLD_THIN_NOINDEX = False
expect(q.qld_noindex("qld", camp, thin_row, TODAY) is False, "flag off reverses the test")
q.QLD_THIN_NOINDEX = saved

dist = os.path.join(ROOT, "dist")
qld = os.path.join(dist, "qld", "camp")
if os.path.isdir(qld):
    def robots(path):
        return 'name="robots" content="noindex' in open(path, encoding="utf-8").read()
    flagged = [s for s in os.listdir(qld) if robots(os.path.join(qld, s, "index.html"))]
    if q.QLD_THIN_NOINDEX:
        expect(len(flagged) > 0, "built QLD camp pages include noindexed pages")
    sitemap = ""
    sm_path = os.path.join(dist, "sitemap-qld.xml")
    if os.path.isfile(sm_path):
        sitemap = open(sm_path, encoding="utf-8").read()
    for s in flagged:
        expect(f"/qld/camp/{s}/" not in sitemap, f"noindexed {s} is out of the QLD sitemap")
        break
    for slug in ("walkers-creek", "adder-rock-camping-ground", "sandy-creek-hotel", "atherton-showgrounds", "somerset-park-campground"):
        p = os.path.join(qld, slug, "index.html")
        if os.path.isfile(p):
            expect(not robots(p), f"{slug} built page is indexable")
    for slug in q.GEORGE_SLUGS:
        p = os.path.join(qld, slug, "index.html")
        if os.path.isfile(p):
            expect(not robots(p), f"council camp {slug} stays indexable")
    for st in ("vic", "nsw", "sa", "tas", "wa", "nt"):
        d = os.path.join(dist, st, "camp")
        if os.path.isdir(d):
            expect(not any(robots(os.path.join(d, s, "index.html")) for s in os.listdir(d)), f"{st} camp pages are not noindexed")
    llms = os.path.join(dist, "llms.txt")
    if os.path.isfile(llms):
        text = open(llms, encoding="utf-8").read()
        expect(not any(f"/qld/camp/{s}/" in text for s in flagged), "noindexed QLD camps are not in llms.txt")

if FAILS:
    print(f"FAIL test_qld_thin_noindex: {len(FAILS)}")
    sys.exit(1)
print("OK test_qld_thin_noindex")
