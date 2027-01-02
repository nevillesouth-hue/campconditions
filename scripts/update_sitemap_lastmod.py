#!/usr/bin/env python3
"""Write data/sitemap-lastmod.json from a built dist and its sitemap.

Usage: python3 scripts/update_sitemap_lastmod.py [dist] [YYYY-MM-DD]

Existing records keep their date while the content hash is unchanged. New or
changed pages get the given date (default: today in Melbourne). Run it after an
intentional content change and commit the result, so later builds keep the
recorded dates.
"""
import datetime as dt
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import sitemap_lastmod  # noqa: E402

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dist")
date = sys.argv[2] if len(sys.argv) > 2 else dt.datetime.now(ZoneInfo("Australia/Melbourne")).date().isoformat()
sm = open(os.path.join(out, "sitemap.xml"), encoding="utf-8").read()
if "<sitemapindex" in sm:
    sm = "".join(open(os.path.join(out, child), encoding="utf-8").read() for child in __import__("re").findall(r"<loc>https://campconditions.au/(sitemap-[a-z]+\.xml)</loc>", sm))
urls = list(dict.fromkeys(re.findall(r"<loc>https://campconditions\.au(.*?)</loc>", sm)))
old = sitemap_lastmod.load_ledger(ROOT)
pages = {}
changed = 0
for url in urls:
    digest = sitemap_lastmod.content_hash(out, url)
    record = old.get(url) if isinstance(old.get(url), dict) else None
    if record and record.get("hash") == digest and record.get("date"):
        pages[url] = {"hash": digest, "date": record["date"]}
    else:
        pages[url] = {"hash": digest, "date": max(date, (record or {}).get("date") or "")}
        changed += 1
path = os.path.join(ROOT, sitemap_lastmod.LEDGER_NAME)
with open(path, "w", encoding="utf-8") as handle:
    json.dump({"pages": dict(sorted(pages.items()))}, handle, indent=1, ensure_ascii=False)
    handle.write("\n")
print(f"{len(pages)} pages, {changed} new or changed, written to {sitemap_lastmod.LEDGER_NAME}")
