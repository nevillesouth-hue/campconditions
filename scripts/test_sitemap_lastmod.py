#!/usr/bin/env python3
"""Sitemap lastmod: content hashes ignore build stamps, and dates follow the committed record."""
import json
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import sitemap_lastmod as sl

failures = []


def expect(cond, label):
    if not cond:
        failures.append(label)


def page(built, stamp, body, checked=None):
    checked = checked or built
    return f'''<html><head><meta name="campconditions-built" content="{built}">
<script type="application/ld+json">{{"@type": "Dataset", "dateModified": "{built}"}}</script></head><body>
<p class="freshness"><span id="updated-line">Updated {stamp}</span></p>
<p><span class="muted" id="checked-line">Checked {stamp}</span></p>
<p class="muted alerts-updated" data-updated="2026-12-24T10:46:00+11:00" data-checked="{checked}">Park alerts checked {stamp}.</p>
<script type="application/json" data-url="/map-points/home.json?v={built[0:4]}{built[5:7]}{built[8:10]}1200"></script>
<main>{body}</main></body></html>'''


a = page("2027-01-02T19:36:21.836072+11:00", "2 Jan 2027, 7:36 PM AEDT", "<h1>Camp</h1><p>Closed until 5 January 2027.</p>")
b = page("2027-01-03T04:10:02.000001+11:00", "3 Jan 2027, 4:10 AM AEDT", "<h1>Camp</h1><p>Closed until 5 January 2027.</p>")
c = page("2027-01-03T04:10:02.000001+11:00", "3 Jan 2027, 4:10 AM AEDT", "<h1>Camp</h1><p>Closed until 9 January 2027.</p>")
expect(sl.normalise(a) == sl.normalise(b), "build stamps ignored")
expect(sl.normalise(a) != sl.normalise(c), "real content change detected")
expect("5 January 2027" in sl.normalise(a), "closure dates kept")

with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, "dist", "vic", "camp", "x")
    os.makedirs(out)
    dist = os.path.join(tmp, "dist")
    open(os.path.join(out, "index.html"), "w").write(a)
    url = "/vic/camp/x/"
    h1 = sl.content_hash(dist, url)
    open(os.path.join(out, "index.html"), "w").write(b)
    expect(sl.content_hash(dist, url) == h1, "same hash after rebuild")
    os.makedirs(os.path.join(tmp, "data"))
    json.dump({"pages": {url: {"hash": h1, "date": "2026-12-20"}}}, open(os.path.join(tmp, "data", "sitemap-lastmod.json"), "w"))
    got = sl.lastmod_dates(tmp, dist, [url], "2027-01-03")
    expect(got[url] == "2026-12-20", "unchanged page keeps recorded date " + got[url])
    open(os.path.join(out, "index.html"), "w").write(c)
    got = sl.lastmod_dates(tmp, dist, [url, "/vic/camp/new/"], "2027-01-03")
    head = sl.head_commit_date(tmp, "2027-01-03")  # not a git checkout: falls back to today
    expect(got[url] == max("2026-12-20", head), "changed page gets change date " + got[url])
    expect(got["/vic/camp/new/"] == head, "new page gets commit date")
    again = sl.lastmod_dates(tmp, dist, [url], "2027-01-03")
    expect(again == {url: got[url]}, "deterministic across rebuilds")

if failures:
    print("FAIL test_sitemap_lastmod:")
    for f in failures:
        print("  -", f)
    sys.exit(1)
print("OK test_sitemap_lastmod")
