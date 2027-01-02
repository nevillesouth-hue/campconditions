#!/usr/bin/env python3
"""IndexNow changed-URL selection and response handling."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import indexnow_submit as ix

FAILS = []


def expect(cond, label):
    if not cond:
        FAILS.append(label)
        print(" FAIL", label)


def page(h, indexable=True):
    return {"hash": h, "indexable": indexable}


prev = {
    "/a/": page("1"),
    "/b/": page("1"),
    "/gone/": page("1"),
    "/hidden/": page("1"),
    "/already-hidden/": page("1", False),
}
cur = {
    "/a/": page("1"),
    "/b/": page("2"),
    "/new/": page("1"),
    "/hidden/": page("1", False),
    "/already-hidden/": page("9", False),
    "/new-hidden/": page("1", False),
}
got = ix.select_changes(prev, cur)
expect(got == ["/b/", "/gone/", "/hidden/", "/new/"], f"selection {got}")
expect(ix.select_changes(cur, cur) == [], "unchanged rebuild submits nothing")

calls = []


def fake(status):
    def post(key, urls):
        calls.append(len(urls))
        return status
    return post

calls.clear()
submitted, remaining, codes = ix.send("k", [f"/p{i}/" for i in range(10001)], post=fake(200), sleep=lambda s: None)
expect(calls == [10000, 1] and len(submitted) == 10001 and not remaining, f"batches {calls}")

calls.clear()
submitted, remaining, codes = ix.send("k", ["/a/", "/b/"], post=fake(429), sleep=lambda s: None)
expect(not submitted and remaining == ["/a/", "/b/"] and len(calls) == 1, "429 keeps queue and stops")

calls.clear()
submitted, remaining, codes = ix.send("k", ["/a/"], post=fake(503), sleep=lambda s: None)
expect(not submitted and remaining == ["/a/"] and len(calls) == 3, f"5xx retried twice {calls}")

calls.clear()
submitted, remaining, codes = ix.send("k", ["/a/"], post=fake(403), sleep=lambda s: None)
expect(not submitted and remaining == ["/a/"], "403 keeps queue")

if FAILS:
    print(f"FAIL test_indexnow: {len(FAILS)}")
    sys.exit(1)
print("OK test_indexnow")
