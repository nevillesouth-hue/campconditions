#!/usr/bin/env python3
"""B3 town pages v2 checks (Rank spec section 7 item 8, phase 1, plus Micky's and George's rules)."""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import town_pages_v2 as v2  # noqa: E402

bad = []


def expect(cond, msg):
    if not cond:
        bad.append(msg)


# Flag defaults on; an explicit off value restores the previous layout.
os.environ.pop("TOWN_PAGES_V2", None)
expect(v2.enabled(), "flag should default on")
for _value in ("0", "false", "no", "off"):
    os.environ["TOWN_PAGES_V2"] = _value
    expect(not v2.enabled(), "explicit off: " + _value)
os.environ["TOWN_PAGES_V2"] = "1"
expect(v2.enabled(), "explicit on")
os.environ.pop("TOWN_PAGES_V2", None)

# Threshold is one constant; 6 is indexable, 5, 1 and 0 are not.
expect(v2.TOWN_INDEX_MIN_VERIFIED == 6, "threshold constant")
for n, noindex in ((6, False), (5, True), (1, True), (0, True)):
    expect((n < v2.TOWN_INDEX_MIN_VERIFIED) == noindex, f"threshold {n}")

# Road notice wording never contradicts itself.
for raw, want_start in (
    ("Open Road closed due to flood impacts Feb 2025", "Road closed"),
    ("Open Road closed for mine rehabilitation", "Road closed"),
    ("Closed - Full Road closed due to landslip", "Road closed"),
):
    got = v2.clean_road_reason(raw)
    expect(got.startswith(want_start), f"road reason {raw!r} -> {got!r}")
    expect(not re.match(r"open\b", got, re.I), f"road reason still starts with Open: {got!r}")

# Descriptions never say "0 camps".
d0 = v2.town_description("Nowhere", "VIC", 0, False, False, False, False, 0, 0, False)
expect("0 camp" not in d0, "description 0 camps: " + d0)

# Trail names are not parks.
expect(v2._park_label("Wild South Coast Way") == "", "trail name suppressed")
expect(v2._park_label("Deep Creek National Park") == "Deep Creek National Park", "park kept")

# George's corrections are stored with his sources and dates.
nsw = json.load(open(os.path.join(ROOT, "data", "manual-corrections-nsw.json"), encoding="utf-8"))
qld = json.load(open(os.path.join(ROOT, "data", "manual-corrections-qld.json"), encoding="utf-8"))
tas_path = os.path.join(ROOT, "data", "manual-corrections-tas.json")
tas = json.load(open(tas_path, encoding="utf-8")) if os.path.exists(tas_path) else {}
expect(nsw.get("w1029925192", {}).get("fee_type") == "donation", "manilla donation")
expect(nsw.get("w1029925192", {}).get("checked_date") == "2027-01-02", "manilla checked date")
for key in ("currabubula",):
    pass
for row in nsw.values():
    if isinstance(row, dict) and row.get("name", "").startswith(("Currabubula", "David Taylor", "First Fleet", "Spring Ridge", "Willow Tree")):
        expect(row.get("fee_type") == "free", "liverpool plains stays free: " + row.get("name", ""))
for data, key in ((nsw, "closure:gillard-s-campground"), (nsw, "closure:lobs-hole-ravine-campground"),
                  (nsw, "closure:doon-goonge-camp"), (qld, "closure:sandy-bay-south-molle-island")):
    row = data.get(key) or {}
    expect(bool(row.get("closure_desc")) and bool(row.get("source_url")) and row.get("checked_date") == "2027-01-02", key)
expect((nsw.get("closure:doon-goonge-camp") or {}).get("closure_reopen") == "", "doon goonge reopen dropped")

# Built output, when present.
D = os.path.join(ROOT, "dist")
pages = sorted(glob.glob(os.path.join(D, "*", "near", "*", "index.html")))
v2_pages = [p for p in pages if "town-v2-summary" in open(p, encoding="utf-8").read()]
if os.path.isdir(D) and pages and v2.enabled() and "--legacy-output" not in sys.argv:
    expect(len(v2_pages) == len(pages), f"all town pages use v2 by default, found {len(v2_pages)} of {len(pages)}")

if v2_pages:
    sitemap = "".join(open(f, encoding="utf-8").read() for f in sorted(glob.glob(os.path.join(D, "sitemap*.xml"))))
    llms = open(os.path.join(D, "llms.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(D, "llms.txt")) else ""
    expect(len(pages) == 76, f"76 town pages, found {len(pages)}")
    for p in v2_pages:
        s = open(p, encoding="utf-8").read()
        rel = "/" + os.path.relpath(p, D).replace(os.sep, "/")[: -len("index.html")]
        body = re.sub(r"<script.*?<\/script>|<style.*?</style>", "", s, flags=re.S)
        expect("Open Road closed" not in body, rel + " Open Road closed")
        expect("Wild South Coast Way" not in body, rel + " trail name")
        expect(not re.search(r"\b0 camps?\b", body), rel + " 0 camps")
        expect(not re.search(r">\s*unknown\s*<", body, re.I), rel + " unknown")
        expect(not re.search(r'class="badge[^"]*"[^>]*>\s*Open\s*<', body), rel + " Open badge")
        m = re.search(r"(\d+) camps? within 30 km of", body)
        n = int(m.group(1)) if m else 0
        noindex = 'content="noindex,follow"' in s
        expect(noindex == (n < v2.TOWN_INDEX_MIN_VERIFIED), f"{rel} noindex={noindex} verified={n}")
        if sitemap:
            expect((rel in sitemap) != noindex, rel + " sitemap")
        if llms:
            expect((rel in llms) != noindex, rel + " llms")
        # Donation is never filed under free.
        for tr in re.findall(r"<tr[^>]*data-cost=\"([^\"]*)\"[^>]*>(.*?)</tr>", body, re.S):
            if re.search(r">\s*Donation\s*<|;\s*Donation\s*<", tr[1]):
                expect(tr[0] == "donation", rel + " donation row cost " + tr[0])
        roads = re.search(r"<h2>Nearby road closures</h2>(.*?)<h2>", body, re.S)
        if roads:
            names = [re.sub(r"<[^>]+>", "", li).split(" — ")[0].strip().casefold() for li in re.findall(r"<li>(.*?)</li>", roads.group(1), re.S)]
            expect(len(names) == len(set(names)), rel + " duplicate road " + str(names))
        for park in re.findall(r'<span class="park">(.*?)</span>', body):
            expect(not park.lower().startswith("open"), rel)

# Richardsons Beach: both records say near Coles Bay and have different titles and H1s.
rich = [os.path.join(D, "tas", "camp", s, "index.html") for s in
        ("richardsons-beach-campground", "richardsons-beach-campground-tas-list-ca-25686")]
if all(os.path.exists(p) for p in rich):
    titles, h1s = [], []
    for p in rich:
        s = open(p, encoding="utf-8").read()
        titles.append(re.search(r"<title>(.*?)</title>", s, re.S).group(1))
        h1s.append(re.search(r"<h1>(.*?)</h1>", s, re.S).group(1))
    expect(all("near Coles Bay" in h for h in h1s), "richardsons near Coles Bay " + str(h1s))
    expect(not any("Dolphin Sands" in h for h in h1s + titles), "richardsons dolphin sands")
    expect(titles[0] != titles[1], "richardsons titles differ " + str(titles))
    expect(h1s[0] != h1s[1], "richardsons h1 differ " + str(h1s))

for b in bad:
    print("FAIL", b)
print("town pages v2:", "ok" if not bad else f"{len(bad)} failures", f"({len(v2_pages)} v2 pages checked)")
sys.exit(1 if bad else 0)
