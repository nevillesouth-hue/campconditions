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

# 11. Wiring in build.py: the visitor areas layer has retries and a saved copy.
#     Parks Victoria MapShare layer 4 is the seasonal-road closure source that
#     keeps a last good copy; other MapShare closure layers stay live-only.
build = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build.py"), encoding="utf-8").read()
match = re.search(r"^LAST_GOOD_SOURCES = \{([^}]*)\}", build, re.M)
names = set(re.findall(r'"([a-z0-9_]+)"', match.group(1))) if match else set()
if "npws_visitor_areas" not in names: bad.append(("visitor areas not in LAST_GOOD_SOURCES", names))
if "parksvic_mapshare_layer_4" not in names: bad.append(("seasonal road closures not in LAST_GOOD_SOURCES", names))
if any(n in names for n in ("parksvic_mapshare_layer_1", "parksvic_mapshare_layer_2", "parksvic_mapshare_layer_6")):
    bad.append(("other MapShare layers given a last good copy", names))
if any(n.startswith(("npws_alerts", "qpws_alerts", "cfa_fdr", "rfs_fdr")) for n in names): bad.append(("closure feed given a last good copy", names))
retry = re.search(r"^RETRY_ATTEMPTS = \{([^}]*)\}", build, re.M)
if not retry or '"npws_visitor_areas": 3' not in retry.group(1): bad.append(("visitor areas retries", retry and retry.group(1)))
if retry and "parksvic_mapshare_layer_4" in retry.group(1): bad.append(("seasonal road closures retries", retry.group(1)))

# 12. The exact CI path, using build.py's own fetch(), save and load code with the Actions cache
#     simulated by copying data/.last-good between "runs" (each run is a fresh checkout).
import datetime as dt
import hashlib
import shutil
import tempfile

def build_namespace(cache_dir, now, reader):
    text = build
    block = text[text.index("def _read_response"):text.index("def coords(g):")]
    block = block.replace('os.path.dirname(os.path.dirname(os.path.abspath(__file__)))', 'ROOT')
    ns = {"os": os, "sys": sys, "json": json, "dt": dt, "hashlib": hashlib, "urllib": urllib, "SRC": {},
          "NOW": now, "ROOT": cache_dir, "source_fetch": sf, "gzip": __import__("gzip")}
    exec(block, ns)
    ns["_read_response"] = reader
    return ns

class Layer:
    """A fake ArcGIS layer: serves queued answers, one per request."""
    def __init__(self, *answers):
        self.answers, self.calls = list(answers), 0
    def __call__(self, url, headers=None, timeout=90):
        item = self.answers[min(self.calls, len(self.answers) - 1)]
        self.calls += 1
        if isinstance(item, Exception):
            raise item
        return item

PAGE = "https://example.invalid/arcgis/FeatureServer/24/query?where=SubtypeCD%3D5001&resultOffset=0&resultRecordCount=5000"
good730 = json.dumps({"features": [{"attributes": {"AssetName": f"C{i}"}} for i in range(730)]}).encode()
empty200 = json.dumps({"features": []}).encode()
t0 = dt.datetime(2026, 12, 10, 2, 45, tzinfo=dt.timezone.utc)
real_sleep = sf.time.sleep
sf.time.sleep = lambda s: None
try:
    with tempfile.TemporaryDirectory() as tmp:
        old_cache = os.path.join(tmp, "cache-from-before-the-fix")   # restored cache with no visitor copy
        os.makedirs(os.path.join(old_cache, "data", ".last-good"))
        # Run A: cache has no visitor-areas copy, layer down: nothing to fall back on, blocks as before.
        ns = build_namespace(old_cache, t0, Layer(http_error(503)))
        with redirect_stderr(io.StringIO()) as log:
            got = ns["fetch"]("npws_visitor_areas", PAGE)
        if got is not None or "fallback" in ns["SRC"]["npws_visitor_areas"]: bad.append(("CI: no copy blocks", got))
        if "no last good copy to fall back on" not in log.getvalue(): bad.append(("CI: no copy is logged", log.getvalue()))
        # Run B: layer up: good data, copy saved into data/.last-good.
        run_b = os.path.join(tmp, "run-b"); shutil.copytree(old_cache, run_b)
        ns = build_namespace(run_b, t0, Layer(good730))
        got = ns["fetch"]("npws_visitor_areas", PAGE)
        saved = os.listdir(os.path.join(run_b, "data", ".last-good"))
        if len(got["features"]) != 730 or len(saved) != 1: bad.append(("CI: good run saves a copy", saved))
        # Run C: new checkout, cache restored from run B, layer 503 every time: fallback, count kept.
        run_c = os.path.join(tmp, "run-c"); shutil.copytree(run_b, run_c)
        layer = Layer(http_error(503))
        ns = build_namespace(run_c, t0 + dt.timedelta(hours=3), layer)
        with redirect_stderr(io.StringIO()):
            got = ns["fetch"]("npws_visitor_areas", PAGE)
        entry = ns["SRC"]["npws_visitor_areas"]
        if got is None or len(got["features"]) != 730 or layer.calls != 3: bad.append(("CI: 503 falls back", got and len(got["features"]), layer.calls))
        if entry["ok"] or "fallback" not in entry or entry.get("retries") != 2: bad.append(("CI: fallback reported", entry))
        # Run D: HTTP 200 with zero features is a failure: retried, falls back, and is not saved over the good copy.
        run_d = os.path.join(tmp, "run-d"); shutil.copytree(run_b, run_d)
        layer = Layer(empty200)
        ns = build_namespace(run_d, t0 + dt.timedelta(hours=6), layer)
        with redirect_stderr(io.StringIO()):
            got = ns["fetch"]("npws_visitor_areas", PAGE)
        if got is None or len(got["features"]) != 730 or layer.calls != 3 or "fallback" not in ns["SRC"]["npws_visitor_areas"]:
            bad.append(("CI: empty 200 falls back", got and len(got["features"]), layer.calls))
        again = build_namespace(run_d, t0 + dt.timedelta(hours=6), Layer(http_error(503)))["_last_good_load"](PAGE)
        if len(again[0]["features"]) != 730: bad.append(("CI: empty 200 not saved", again[0]))
        # Run E: empty 200 and no copy at all: blocks (None), not a silent zero.
        ns = build_namespace(old_cache, t0, Layer(empty200))
        with redirect_stderr(io.StringIO()):
            got = ns["fetch"]("npws_visitor_areas", PAGE)
        if got is not None or ns["SRC"]["npws_visitor_areas"]["ok"]: bad.append(("CI: empty 200 without copy", got))
        # Run F: a later page that is empty is fine (only the first page is checked).
        ns = build_namespace(old_cache, t0, Layer(empty200))
        later = PAGE.replace("resultOffset=0", "resultOffset=5000")
        got = ns["fetch"]("npws_visitor_areas", later)
        if got != {"features": []} or not ns["SRC"]["npws_visitor_areas"]["ok"]: bad.append(("CI: empty later page ok", got))
        # Run G: a copy older than 30 days is not used.
        ns = build_namespace(run_b, t0 + dt.timedelta(days=31), Layer(http_error(503)))
        with redirect_stderr(io.StringIO()):
            got = ns["fetch"]("npws_visitor_areas", PAGE)
        if got is not None: bad.append(("CI: expired copy used", got and len(got["features"])))
finally:
    sf.time.sleep = real_sleep

# 13. The workflow keeps data/.last-good between runs: restored by prefix and saved even when the job fails.
workflow = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".github", "workflows", "build-deploy.yml"), encoding="utf-8").read()
if workflow.count("data/.last-good") < 2 or "restore-keys: source-pages-" not in workflow: bad.append(("workflow caches last good copies",))
save_step = workflow[workflow.index("Save Parks Victoria page cache and last good"):]
if "if: always()" not in save_step.split("- name:")[0]: bad.append(("workflow saves the cache on failure",))

# 14. The committed seed copy, on the CI path: a fresh checkout with an empty or missing Actions cache.
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
nsw_cfg = json.load(open(os.path.join(ROOT_DIR, "config", "states", "nsw.json"), encoding="utf-8"))["sources"]["npws_visitor_areas"]
SEED_URL = sf.npws_visitor_areas_url(nsw_cfg["url"], nsw_cfg["camping_subtype"], 0)
seed_name = hashlib.sha256(SEED_URL.encode("utf-8")).hexdigest() + ".json"
seed_path = os.path.join(ROOT_DIR, "data", "last-good-seed", seed_name)
if not os.path.exists(seed_path):
    bad.append(("seed file for the live request URL is missing", seed_name))
else:
    seed_row = json.load(open(seed_path, encoding="utf-8"))
    seed_features = seed_row["doc"]["features"]
    ids = [f["attributes"]["OBJECTID"] for f in seed_features]
    if seed_row["url"] != SEED_URL: bad.append(("seed url matches the request", seed_row["url"]))
    if len(seed_features) < 700 or len(set(ids)) != len(ids): bad.append(("seed size and unique ids", len(seed_features), len(set(ids))))
    if any(not f["attributes"].get("AssetName") or not f["attributes"].get("SAPFLID") for f in seed_features): bad.append(("seed names and asset ids",))
    if any(not (140 < f["geometry"]["x"] < 155 and -38 < f["geometry"]["y"] < -27) for f in seed_features): bad.append(("seed points inside NSW",))
    if any(f["attributes"].get("SubtypeCD") != nsw_cfg["camping_subtype"] for f in seed_features): bad.append(("seed subtype",))
    sf.time.sleep = lambda s: None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            def checkout(with_cache_copy=None, now=t0):
                """A fresh checkout holding the committed seed, plus an optional restored cache copy."""
                root = os.path.join(tmp, f"co{len(os.listdir(tmp))}")
                os.makedirs(os.path.join(root, "data", "last-good-seed")); os.makedirs(os.path.join(root, "data", ".last-good"))
                shutil.copy(seed_path, os.path.join(root, "data", "last-good-seed", seed_name))
                if with_cache_copy is not None:
                    with open(os.path.join(root, "data", ".last-good", seed_name), "w") as handle:
                        json.dump(with_cache_copy, handle)
                return build_namespace(root, now, Layer(http_error(503)))
            # No cache, committed seed, layer down: the seed is used and the count is above 0.
            ns = checkout()
            with redirect_stderr(io.StringIO()) as log:
                got = ns["fetch"]("npws_visitor_areas", SEED_URL)
            entry = ns["SRC"]["npws_visitor_areas"]
            if got is None or len(got["features"]) < 700: bad.append(("CI: seed used when no cache", got and len(got["features"])))
            if entry["ok"] or "committed seed" not in entry.get("fallback", "") or entry.get("retries") != 2: bad.append(("CI: seed reported in sources", entry))
            if "using last good boundary copy" not in log.getvalue(): bad.append(("CI: seed warning logged", log.getvalue()))
            # Layer returns HTTP 200 with no features and there is no cache: the seed is used too.
            ns = checkout(); ns["_read_response"] = Layer(empty200)
            with redirect_stderr(io.StringIO()):
                got = ns["fetch"]("npws_visitor_areas", SEED_URL)
            if got is None or len(got["features"]) < 700: bad.append(("CI: seed used for an empty 200", got and len(got["features"])))
            # A fresh cached copy wins over the seed.
            fresh = {"url": SEED_URL, "fetched": t0.isoformat(), "doc": {"features": seed_features[:5]}}
            ns = checkout(fresh)
            with redirect_stderr(io.StringIO()):
                got = ns["fetch"]("npws_visitor_areas", SEED_URL)
            if got is None or len(got["features"]) != 5 or "seed" in ns["SRC"]["npws_visitor_areas"].get("fallback", ""): bad.append(("CI: cache preferred over seed",))
            # A cached copy older than 30 days falls through to the seed.
            stale = {"url": SEED_URL, "fetched": (t0 - dt.timedelta(days=40)).isoformat(), "doc": {"features": seed_features[:5]}}
            ns = checkout(stale)
            with redirect_stderr(io.StringIO()):
                got = ns["fetch"]("npws_visitor_areas", SEED_URL)
            if got is None or len(got["features"]) < 700: bad.append(("CI: expired cache falls to seed", got and len(got["features"])))
            # A live success never writes the seed, and refreshes the cached copy.
            ns = checkout(); ns["_read_response"] = Layer(good730)
            before = open(os.path.join(ns["ROOT"] if "ROOT" in ns else "", "data", "last-good-seed", seed_name), "rb").read()
            got = ns["fetch"]("npws_visitor_areas", SEED_URL)
            cached = json.load(open(ns["_last_good_path"](SEED_URL)))
            if len(got["features"]) != 730 or cached["fetched"] != t0.isoformat() or len(cached["doc"]["features"]) != 730: bad.append(("CI: success refreshes the cached copy",))
            if before != open(seed_path, "rb").read() or open(os.path.join(ns["ROOT"], "data", "last-good-seed", seed_name), "rb").read() != before: bad.append(("CI: seed untouched by a success",))
            # A seed whose url does not match the request is ignored.
            ns = checkout()
            with redirect_stderr(io.StringIO()):
                got = ns["fetch"]("npws_visitor_areas", SEED_URL.replace("resultOffset=0", "resultOffset=0&x=1"))
            if got is not None: bad.append(("CI: seed for a different url is ignored",))
    finally:
        sf.time.sleep = real_sleep

# build.py asks for the layer through the same URL helper the seed is named after.
if "source_fetch.npws_visitor_areas_url(base, subtype, offset)" not in build: bad.append(("build.py uses the shared visitor areas URL",))

# 15. Parks Victoria MapShare layer 4 uses the same last-good cache path as the
#     other LAST_GOOD_SOURCES: a successful fetch is saved, and an HTTP 500 on a
#     later build reuses that copy, logs the fallback, and records it on the source
#     row that status.json publishes. Other MapShare layers stay live-only.
vic_cfg = json.load(open(os.path.join(ROOT_DIR, "config", "states", "vic.json"), encoding="utf-8"))
layer4 = next(layer for layer in vic_cfg["sources"]["closures"]["layers"] if layer["key"] == "parksvic_mapshare_layer_4")
LAYER4_URL = vic_cfg["sources"]["closures"]["url_template"].format(layer4["id"])
layer1 = next(layer for layer in vic_cfg["sources"]["closures"]["layers"] if layer["key"] == "parksvic_mapshare_layer_1")
LAYER1_URL = vic_cfg["sources"]["closures"]["url_template"].format(layer1["id"])
seasonal = {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": {"name": "Seasonal track"}, "geometry": {"type": "LineString", "coordinates": [[146.0, -37.0], [146.1, -37.1]]}}]}
seasonal_bytes = json.dumps(seasonal).encode()
layer4_500 = urllib.error.HTTPError(LAYER4_URL, 500, "Internal Server Error", {}, None)
layer1_500 = urllib.error.HTTPError(LAYER1_URL, 500, "Internal Server Error", {}, None)
with tempfile.TemporaryDirectory() as tmp:
    empty = os.path.join(tmp, "empty")
    os.makedirs(os.path.join(empty, "data", ".last-good"))
    ns = build_namespace(empty, t0, Layer(layer4_500))
    with redirect_stderr(io.StringIO()) as log:
        got = ns["fetch"]("parksvic_mapshare_layer_4", LAYER4_URL)
    if got is not None or "fallback" in ns["SRC"]["parksvic_mapshare_layer_4"]:
        bad.append(("CI: layer 4 without copy", got, ns["SRC"]["parksvic_mapshare_layer_4"]))
    if "no last good copy to fall back on" not in log.getvalue():
        bad.append(("CI: layer 4 missing copy is logged", log.getvalue()))
    run_ok = os.path.join(tmp, "layer4-ok"); shutil.copytree(empty, run_ok)
    ns = build_namespace(run_ok, t0, Layer(seasonal_bytes))
    got = ns["fetch"]("parksvic_mapshare_layer_4", LAYER4_URL)
    saved = os.listdir(os.path.join(run_ok, "data", ".last-good"))
    if got != seasonal or len(saved) != 1 or not ns["SRC"]["parksvic_mapshare_layer_4"]["ok"]:
        bad.append(("CI: layer 4 success saves a copy", saved, ns["SRC"]["parksvic_mapshare_layer_4"]))
    run_fail = os.path.join(tmp, "layer4-500"); shutil.copytree(run_ok, run_fail)
    ns = build_namespace(run_fail, t0 + dt.timedelta(hours=3), Layer(layer4_500))
    with redirect_stderr(io.StringIO()) as log:
        got = ns["fetch"]("parksvic_mapshare_layer_4", LAYER4_URL)
    entry = ns["SRC"]["parksvic_mapshare_layer_4"]
    if got != seasonal: bad.append(("CI: layer 4 500 falls back", got))
    if entry.get("ok") is not False or "last good boundary copy fetched" not in entry.get("fallback", "") or "HTTP Error 500" not in entry.get("error", ""):
        bad.append(("CI: layer 4 fallback reported", entry))
    if "using last good boundary copy" not in log.getvalue():
        bad.append(("CI: layer 4 fallback warning", log.getvalue()))
    ns = build_namespace(run_ok, t0, Layer(seasonal_bytes))
    ns["fetch"]("parksvic_mapshare_layer_1", LAYER1_URL)
    ns = build_namespace(run_ok, t0 + dt.timedelta(hours=3), Layer(layer1_500))
    with redirect_stderr(io.StringIO()):
        got = ns["fetch"]("parksvic_mapshare_layer_1", LAYER1_URL)
    if got is not None or "fallback" in ns["SRC"]["parksvic_mapshare_layer_1"]:
        bad.append(("CI: layer 1 stays live-only", got, ns["SRC"]["parksvic_mapshare_layer_1"]))

for item in bad:
    print(item)
print("source fetch checks passed" if not bad else f"source fetch checks failed: {len(bad)}")
sys.exit(1 if bad else 0)
