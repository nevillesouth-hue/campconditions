"""Unit tests for scripts/source_fetch.py and its wiring in build.py. No network, no build."""
import io
import json
import os
import re
import sys
import urllib.error
from contextlib import redirect_stderr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import source_fetch as sf

bad = []
URL = "https://example.invalid/arcgis/FeatureServer/24/query?offset=0"
GOOD = {"features": [{"attributes": {"AssetName": "A"}}] * 730}


def http_error(code):
    return urllib.error.HTTPError(URL, code, "x", {}, None)


class Reader:
    """Returns the queued outcomes in turn: bytes, or an exception to raise."""
    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def __call__(self, url, timeout):
        self.calls += 1
        item = self.outcomes[min(self.calls - 1, len(self.outcomes) - 1)]
        if isinstance(item, Exception):
            raise item
        return item


class Copy:
    def __init__(self, doc=None, fetched="2026-12-10T02:45:00+11:00"):
        self.doc, self.fetched, self.saved = doc, fetched, []

    def save(self, url, doc):
        self.saved.append((url, doc)); self.doc = doc

    def load(self, url):
        return (self.doc, self.fetched) if self.doc is not None else (None, "")


def run(reader, copy, attempts=3, last_good=True, use_copy=None):
    src, sleeps = {}, []
    err = io.StringIO()
    with redirect_stderr(err):
        got = sf.fetch_json("npws_visitor_areas", URL, 90, read=reader, src=src, stamp="NOW",
                            last_good=last_good, use_copy=use_copy, save=copy.save, load=copy.load,
                            attempts=attempts, sleep=sleeps.append)
    return got, src["npws_visitor_areas"], sleeps, err.getvalue()


ok_bytes = json.dumps(GOOD).encode()

# 1. A 503 then success: retried once, the good data is returned and saved.
reader, copy = Reader(http_error(503), ok_bytes), Copy()
got, src, sleeps, log = run(reader, copy)
if got != GOOD or reader.calls != 2: bad.append(("503 then ok", reader.calls))
if not src["ok"] or src.get("retries") != 1 or "fallback" in src: bad.append(("503 then ok source", src))
if sleeps != [5]: bad.append(("backoff", sleeps))
if len(copy.saved) != 1: bad.append(("good copy saved", len(copy.saved)))

# 2. Timeouts and dropped connections are retried; two failures then success uses all 3 attempts.
reader = Reader(TimeoutError("timed out"), urllib.error.URLError("connection reset"), ok_bytes)
got, src, sleeps, _ = run(reader, Copy())
if got != GOOD or reader.calls != 3 or src.get("retries") != 2 or sleeps != [5, 15]: bad.append(("two retries", reader.calls, src, sleeps))

# 3. An ArcGIS 200 with a 503 error body is retried; one with a 400 body is not.
body_503 = json.dumps({"error": {"code": 503, "message": "Service unavailable"}}).encode()
reader = Reader(body_503, ok_bytes)
got, src, _, _ = run(reader, Copy())
if got != GOOD or reader.calls != 2: bad.append(("error body 503 retried", reader.calls))
body_400 = json.dumps({"error": {"code": 400, "message": "Bad query"}}).encode()
reader = Reader(body_400, ok_bytes)
got, src, _, _ = run(reader, Copy())
if got is not None or reader.calls != 1: bad.append(("error body 400 not retried", reader.calls, got))

# 4. A 404 is not transient: one call, no retry.
reader = Reader(http_error(404), ok_bytes)
got, src, _, _ = run(reader, Copy())
if got is not None or reader.calls != 1 or src["ok"]: bad.append(("404 not retried", reader.calls, src))

# 5. Fails every time with a copy saved: the copy is used, the source says so, the count is kept.
old = {"features": [{"attributes": {"AssetName": "B"}}] * 730}
reader, copy = Reader(http_error(503)), Copy(old)
got, src, sleeps, log = run(reader, copy)
if got != old or len(got["features"]) != 730: bad.append(("fallback copy used", got and len(got["features"])))
if reader.calls != 3 or sleeps != [5, 15]: bad.append(("fallback after 3 attempts", reader.calls, sleeps))
if src["ok"] is not False or "last good boundary copy fetched 2026-12-10T02:45:00+11:00" not in src.get("fallback", ""): bad.append(("fallback marked", src))
if src.get("retries") != 2 or "HTTP Error 503" not in src.get("error", ""): bad.append(("fallback keeps error and retries", src))
if "using last good boundary copy" not in log: bad.append(("fallback warning", log))
if copy.saved: bad.append(("failed fetch saved a copy", copy.saved))

# 6. Fails every time with no copy: None (the build's empty-source checks then block).
reader, copy = Reader(http_error(503)), Copy()
got, src, _, _ = run(reader, copy)
if got is not None or src["ok"] is not False or "fallback" in src: bad.append(("no copy", got, src))

# 7. One attempt (the default for other sources) never retries or sleeps.
reader = Reader(http_error(503), ok_bytes)
got, src, sleeps, _ = run(reader, Copy(), attempts=1)
if got is not None or reader.calls != 1 or sleeps: bad.append(("single attempt", reader.calls, sleeps))

# 8. A source without a saved copy (last_good false) never falls back.
got, src, _, _ = run(Reader(http_error(503)), Copy(old), attempts=2, last_good=False)
if got is not None or "fallback" in src: bad.append(("no fallback when not allowed", src))

# 9. use_copy false with last_good true still saves good responses but never serves the old copy
#    (npws_reserves keeps its own fallback in nsw_conditions).
copy = Copy(old)
got, src, _, _ = run(Reader(ok_bytes), copy, use_copy=False)
if got != GOOD or len(copy.saved) != 1: bad.append(("save without copy fallback", len(copy.saved)))
got, src, _, _ = run(Reader(http_error(503)), Copy(old), attempts=1, use_copy=False)
if got is not None: bad.append(("use_copy false serves nothing", got))

# 10. call_with_retry gives up on a non-transient error straight away and re-raises the last one.
calls = []
def flaky():
    calls.append(1); raise http_error(502)
try:
    with redirect_stderr(io.StringIO()):
        sf.call_with_retry(flaky, attempts=3, backoff=(0,), sleep=lambda s: None)
    bad.append(("retry exhausted should raise",))
except urllib.error.HTTPError:
    if len(calls) != 3: bad.append(("three attempts", len(calls)))

# 11. Wiring in build.py: the visitor areas layer has retries and a saved copy; closures never do.
build = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build.py"), encoding="utf-8").read()
match = re.search(r"^LAST_GOOD_SOURCES = \{([^}]*)\}", build, re.M)
names = set(re.findall(r'"([a-z_]+)"', match.group(1))) if match else set()
if "npws_visitor_areas" not in names: bad.append(("visitor areas not in LAST_GOOD_SOURCES", names))
if any(n.startswith(("npws_alerts", "qpws_alerts", "cfa_fdr", "rfs_fdr")) for n in names): bad.append(("closure feed given a last good copy", names))
retry = re.search(r"^RETRY_ATTEMPTS = \{([^}]*)\}", build, re.M)
if not retry or '"npws_visitor_areas": 3' not in retry.group(1): bad.append(("visitor areas retries", retry and retry.group(1)))

for item in bad:
    print(item)
print("source fetch checks passed" if not bad else f"source fetch checks failed: {len(bad)}")
sys.exit(1 if bad else 0)
