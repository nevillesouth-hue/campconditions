#!/usr/bin/env python3
"""IndexNow: tell search engines which campconditions.au URLs changed after a production deploy.

The ledger (outside dist, kept in the Actions cache) records each URL's content
hash and indexable state as last successfully submitted, or as the baseline.
Each run compares the current build with that ledger:
  * new indexable page, or indexable page whose content changed: submit;
  * page that became noindex, was redirected or was deleted: submit once;
  * page already noindex: later changes are not submitted.
The first run, or a run with no ledger, records a baseline and submits nothing.

Usage: python3 scripts/indexnow_submit.py [--dist dist] [--ledger PATH] [--dry-run] [--allow-large]
The key comes from INDEXNOW_KEY and is never printed.
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import sitemap_lastmod  # noqa: E402

SITE = "https://campconditions.au"
ENDPOINT = "https://api.indexnow.org/indexnow"
BATCH = 10000
LARGE_LIMIT = 1000
EXCLUDED = {"/unsubscribe/", "/report/", "/llms.txt"}
KEY_RE = re.compile(r"^[A-Za-z0-9-]{8,128}$")


def sitemap_urls(dist):
    urls = []
    index = os.path.join(dist, "sitemap.xml")
    text = open(index, encoding="utf-8").read() if os.path.isfile(index) else ""
    files = [index]
    if "<sitemapindex" in text:
        files = [os.path.join(dist, child) for child in re.findall(r"<loc>https://campconditions\.au/(sitemap-[a-z]+\.xml)</loc>", text)]
    for path in files:
        if os.path.isfile(path):
            urls += re.findall(r"<loc>https://campconditions\.au(.*?)</loc>", open(path, encoding="utf-8").read())
    return list(dict.fromkeys(urls))


def page_state(dist, url):
    path = sitemap_lastmod.page_file(dist, url)
    if not os.path.isfile(path):
        return None
    text = open(path, encoding="utf-8", errors="replace").read()
    bits = []
    for pattern in (
        r"<title>(.*?)</title>",
        r'<meta name="description" content="([^"]*)"',
        r'<link rel="canonical" href="([^"]*)"',
        r'<meta name="robots" content="([^"]*)"',
    ):
        m = re.search(pattern, text, re.S)
        bits.append(m.group(1) if m else "")
    robots = bits[3].lower()
    digest = hashlib.sha256((sitemap_lastmod.content_hash(dist, url) + "\n" + "\n".join(bits)).encode("utf-8")).hexdigest()[:16]
    return {"hash": digest, "indexable": "noindex" not in robots}


def current_pages(dist):
    pages = {}
    for url in sitemap_urls(dist):
        if url in EXCLUDED or not url.endswith("/"):
            continue
        state = page_state(dist, url)
        if state:
            pages[url] = state
    # QLD camp pages hidden by the thin-page noindex test are not in the sitemap.
    for path in glob.glob(os.path.join(dist, "qld", "camp", "*", "index.html")):
        url = "/" + os.path.relpath(os.path.dirname(path), dist).replace(os.sep, "/") + "/"
        if url in pages:
            continue
        state = page_state(dist, url)
        if state and not state["indexable"]:
            pages[url] = state
    return pages


def select_changes(previous, current):
    """URLs to submit, given the ledger pages and the current pages."""
    out = []
    for url, state in current.items():
        before = previous.get(url)
        if state["indexable"]:
            if before is None or not before.get("indexable") or before.get("hash") != state["hash"]:
                out.append(url)
        elif before is not None and before.get("indexable"):
            out.append(url)
    for url, before in previous.items():
        if url not in current and before.get("submitted", True):
            out.append(url)
    return sorted(dict.fromkeys(out))


def load_ledger(path):
    if not path or not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def save_ledger(path, pages, pending):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump({"pages": pages, "pending": sorted(pending)}, handle, indent=0, sort_keys=True)
    os.replace(tmp, path)


def post_batch(key, urls, opener=urllib.request.urlopen):
    body = json.dumps({
        "host": "campconditions.au",
        "key": key,
        "keyLocation": f"{SITE}/{key}.txt",
        "urlList": [SITE + u for u in urls],
    }).encode("utf-8")
    req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with opener(req, timeout=15) as resp:
            return resp.status
    except urllib.error.HTTPError as err:
        return err.code
    except Exception:
        return 0


def send(key, urls, post=post_batch, sleep=time.sleep, deadline=None):
    """Submit urls in batches. Returns (submitted urls, remaining urls, codes)."""
    submitted, codes = [], []
    queue = list(urls)
    started = time.time()
    while queue:
        if deadline and time.time() - started > deadline:
            print("::warning::IndexNow step time cap reached; remaining URLs stay queued.")
            break
        batch, queue = queue[:BATCH], queue[BATCH:]
        status = post(key, batch)
        if status in (0,) or status >= 500:
            for wait in (5, 20):
                sleep(wait)
                status = post(key, batch)
                if status not in (0,) and status < 500:
                    break
        codes.append(status)
        print(f"IndexNow batch of {len(batch)} URLs: HTTP {status}")
        if status in (200, 202):
            submitted += batch
            continue
        queue = batch + queue
        if status == 403:
            print("::warning::IndexNow 403: key not valid or key file missing. Remaining batches stopped.")
        elif status == 429:
            print("::warning::IndexNow 429: too many requests. Stopped for this run.")
        elif status == 400:
            print("::warning::IndexNow 400: bad request. URLs kept pending.")
        elif status == 422:
            print("::warning::IndexNow 422: URLs or key do not match. URLs kept pending.")
        else:
            print("::warning::IndexNow server or network error after retries. URLs kept pending.")
        break
    return submitted, queue, codes


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", default=os.path.join(ROOT, "dist"))
    parser.add_argument("--ledger", default=os.environ.get("INDEXNOW_LEDGER", os.path.join(ROOT, ".indexnow", "ledger.json")))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-large", action="store_true", default=os.environ.get("INDEXNOW_ALLOW_LARGE") == "1")
    parser.add_argument("--deployed", default=os.environ.get("INDEXNOW_DEPLOYED", ""))
    args = parser.parse_args(argv)

    key = os.environ.get("INDEXNOW_KEY", "").strip()
    key_file = os.path.join(ROOT, "config", "indexnow-key.txt")
    if not key and os.path.isfile(key_file):
        key = open(key_file, encoding="utf-8").read().strip()
    current = current_pages(args.dist)
    ledger = load_ledger(args.ledger)
    if ledger is None:
        print(f"IndexNow: no ledger found; recording {len(current)} URLs as the baseline and submitting nothing.")
        save_ledger(args.ledger, current, [])
        return 0
    previous = ledger.get("pages", {})
    pending = set(ledger.get("pending", []))
    changed = select_changes(previous, current)
    urls = sorted(set(changed) | {u for u in pending})
    print(f"IndexNow: {len(changed)} changed URLs, {len(pending)} pending, {len(urls)} to submit.")
    if args.dry_run or args.deployed != "true":
        print("IndexNow: dry run (no production deployment confirmed or --dry-run); nothing submitted.")
        for u in urls[:50]:
            print("  ", u)
        return 0
    if not key or not KEY_RE.match(key):
        print("::warning::IndexNow: INDEXNOW_KEY missing or invalid; skipping submission.")
        return 0
    if len(urls) > LARGE_LIMIT and not args.allow_large:
        print(f"::warning::IndexNow: {len(urls)} URLs is more than {LARGE_LIMIT}; not submitting without INDEXNOW_ALLOW_LARGE=1.")
        save_ledger(args.ledger, previous, set(urls))
        return 0
    if not urls:
        return 0
    submitted, remaining, codes = send(key, urls, deadline=110)
    done = set(submitted)
    new_pages = dict(previous)
    for url in done:
        if url in current:
            new_pages[url] = current[url]
        else:
            new_pages.pop(url, None)
    # Pages that stayed noindex are tracked without submission so later changes stay quiet.
    # New pages that are already noindex are recorded too, so they are not "new" next time.
    for url, state in current.items():
        if url not in done and not state["indexable"] and (url not in previous or not previous[url].get("indexable")):
            new_pages[url] = state
    # Pages that are still waiting to be submitted keep their previous record.
    for url in remaining:
        if url in previous:
            new_pages[url] = previous[url]
        else:
            new_pages.pop(url, None)
    save_ledger(args.ledger, new_pages, set(remaining))
    print(f"IndexNow: submitted {len(done)}, still pending {len(remaining)}, responses {codes}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
