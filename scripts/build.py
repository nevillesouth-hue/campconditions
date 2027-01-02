#!/usr/bin/env python3
"""Build CampConditions.au. Python 3 stdlib only.

Each enabled state in config/states supplies its name, sources, regions, labels
and page copy. Victoria and New South Wales are both enabled. Victoria stays
the primary state: /map.js, the about page and the top-level digest draft.
"""
import hashlib, importlib, io, json, math, os, re, html, shutil, sys, urllib.parse, urllib.request, gzip, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import contacts
import source_fetch
import facts
import notice_phase
import seo
import states as statecfg
import town_pages
import town_pages_v2
import weekday_note
SITE = "https://campconditions.au"
# Trip Check waitlist switch (config/trip-check.json, shared with functions/_lib/trip-check.js).
# false: the page is not built, /trip-check/ redirects to /, and nothing links to it.
def _trip_check_enabled():
    try:
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "trip-check.json"), encoding="utf-8") as fh:
            return json.load(fh).get("enabled") is True
    except (OSError, ValueError):
        return False
TRIP_CHECK_ENABLED = _trip_check_enabled()
ORG_SAME_AS = (
    "https://www.youtube.com/@OptimumQuestforBigThings",
    "https://x.com/CampConditions",
    "https://www.facebook.com/profile.php?id=61595649879828",
)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_OUT_ENV = (os.environ.get("CAMPCONDITIONS_OUT") or "").strip()
OUT = os.path.abspath(_OUT_ENV if os.path.isabs(_OUT_ENV) else os.path.join(ROOT, _OUT_ENV)) if _OUT_ENV else os.path.join(ROOT, "dist")
TZ = facts.MELBOURNE
NOW = dt.datetime.now(TZ)
STAMP = NOW.strftime("%-d %B %Y, %-I:%M %p %Z")
STAMP_SHORT = NOW.strftime("%-d %b %Y, %-I:%M %p %Z")  # status row: 3-letter month
MAP_V = NOW.strftime("%Y%m%d%H%M")
SRC = {}
STATE = None
CREDIT = PV_LABEL = SAFETY = SLUG = ""
LABELS, LINKS, COPY, REGIONS = {}, {}, {}, {}
WFS = MS = ""
# NSW alerts freshness per state slug: {"updated": ISO or "", "feed": url}.
ALERTS_UPDATED = {}
# Per-record problems found while loading data (see scripts/quarantine.py). One bad
# record is logged and handled here instead of failing the whole build.
QUARANTINE = []
# Parks Victoria manual closures cleared or left unread, filled by apply_closed_override.
CLOSURE_NOTICE_WARNINGS = []
ALERTS_STALE_DAYS = 2
# Filled while each state is emitted. Sitemap and llms.txt read it afterwards.
TOWN_PAGES = []
import qld_thin_noindex
QLD_NOINDEX_PATHS = set()

def alerts_line(slug):
    """Visible alert-feed line, with a warning past two days.

    NSW and Queensland name the newest alert update. Tasmania names when this
    build checked the feed, and warns separately when the newest alert in that
    feed was last reviewed more than two days ago. A small script rechecks the
    age in the browser, so a page served from a stalled build still warns."""
    info = ALERTS_UPDATED.get(slug)
    if not info:
        return ""
    label = html.escape(str(info.get("label") or "Alerts"))
    feed = html.escape(str(info.get("feed") or ""))
    agency = html.escape(str(info.get("agency") or "NPWS"))
    link = f' <a href="{feed}">{agency} alerts</a>' if feed.startswith("https://") else ""
    when = info.get("updated") or ""
    checked = None
    if info.get("wording") == "checked":
        if info.get("reader") == "parks_sa":
            import parks_sa
            checked = parks_sa.checked_copy(info, NOW)
        else:
            import tas_alerts
            checked = tas_alerts.checked_copy(info, NOW)
    stale_msg = (f"{label} may be out of date: the newest {agency} alert update is more than "
                 f"{ALERTS_STALE_DAYS} days old. Check the {agency} alerts page before you travel.")
    if checked:
        line = f'{html.escape(checked["line"])}{link}'
        # Age the warning from the newest alert, not from the check time.
        stamp_iso = checked["newest_iso"]
        data_checked = f' data-checked="{html.escape(checked["checked_iso"])}"' if checked["checked_iso"] else ""
        stale = checked["stale"]
        stale_msg = checked["warning"]
    elif not when:
        return (f'<p class="muted alerts-updated">{label} could not be fetched in this update.{link}</p>'
                f'<div class="warn alerts-stale">{label} were unavailable when this page was built. Check the {agency} alerts page before you travel.</div>')
    else:
        stamp = dt.datetime.fromisoformat(when).astimezone(TZ)
        shown = stamp.strftime("%-d %B %Y, %-I:%M %p %Z")
        line = f'{label} updated {html.escape(shown)}.{link}'
        stamp_iso = stamp.isoformat()
        data_checked = ""
        stale = (NOW - stamp) > dt.timedelta(days=ALERTS_STALE_DAYS)
    if info.get("stale") is True:
        stale = True
        if info.get("stale_message"):
            stale_msg = str(info["stale_message"])
    hidden = "" if stale else " hidden"
    return (f'<p class="muted alerts-updated" data-updated="{html.escape(stamp_iso)}"{data_checked}>{line}</p>'
            f'<div class="warn alerts-stale"{hidden}>{html.escape(stale_msg)}</div>'
            '<script>(function(){var s=document.currentScript,w=s.previousElementSibling,p=w.previousElementSibling;'
            'var t=Date.parse(p.getAttribute("data-updated"));'
            f'if(t&&Date.now()-t>{ALERTS_STALE_DAYS}*864e5)w.hidden=false;}})();</script>')

def bind(state):
    """Point the page templates at one state's config."""
    global STATE, CREDIT, PV_LABEL, SAFETY, SLUG, LABELS, LINKS, COPY, REGIONS, WFS, MS
    STATE = state
    CREDIT = state.get("credit") or ""
    LABELS = facts.state_labels(state["slug"])
    LINKS = state.get("links") or {}
    COPY = state.get("copy") or {}
    SLUG = state["slug"]
    PV_LABEL = LABELS.get("paid_book") or ""
    SAFETY = alerts_line(state["slug"]) + (state.get("safety_html") or "")
    REGIONS = {key: (name, blurb) for key, name, blurb in statecfg.regions(state)}
    rec = (state.get("sources") or {}).get("recreation_sites") or {}
    clo = (state.get("sources") or {}).get("closures") or {}
    WFS = rec.get("url") or ""
    MS = clo.get("url_template") or ""
    if SLUG == "wa":
        # "{built}" in the WA copy is the build time, for Lex's "as at" wording.
        COPY = {key: (text.replace("{built}", STAMP) if isinstance(text, str) else text) for key, text in COPY.items()}
        SAFETY = SAFETY.replace("{built}", STAMP)

bind(statecfg.enabled()[0])
OSM_CATEGORIES = ["Free", "Camping area", "Donation", "Showground", "Council park", "Council park (leased)", "Rest area", "Pub stay", PV_LABEL]
CAT_LABEL = {"free": "Free", "donation": "Donation", "showground": "Showground", "council_park": "Council park", "council_park_leased": "Council park (leased)", "rest_area": "Rest area", "pub_stay": "Pub stay", "park_campground": PV_LABEL, "osm_camp": "Camp", "camping_area": "Camping area"}

def _read_response(url, headers=None, timeout=90):
    base = {"User-Agent": "CampConditions.au/0.1 (+https://campconditions.au)", "Accept-Encoding": "gzip"}
    if headers:
        base.update(headers)
    req = urllib.request.Request(url, headers=base)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read()
        if r.headers.get("Content-Encoding") == "gzip" or b[:2] == b"\x1f\x8b":
            b = gzip.decompress(b)
    return b

# Boundary polygons change rarely. When one of these feeds times out, the last
# good copy (kept between builds by the Actions cache) is used with a warning,
# so a slow boundary server cannot fail the build. Fire danger feeds stay off
# this list and are always read live. Parks Victoria MapShare layer 4
# (Seasonal Road Closure - Current) is included because that layer
# intermittently returns HTTP 500; without a last good copy those seasonal
# road closures drop off camp pages until the next successful fetch.
LAST_GOOD_SOURCES = {"cfa_tfb_districts", "npws_reserves", "npws_visitor_areas", "parksvic_mapshare_layer_4", "rfs_fire_areas"}
LAST_GOOD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", ".last-good")
LAST_GOOD_MAX_AGE = dt.timedelta(days=30)

def _last_good_path(url):
    return os.path.join(LAST_GOOD_DIR, hashlib.sha256(url.encode("utf-8")).hexdigest() + ".json")

def _last_good_save(url, doc):
    try:
        os.makedirs(LAST_GOOD_DIR, exist_ok=True)
        tmp = _last_good_path(url) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump({"url": url, "fetched": NOW.isoformat(), "doc": doc}, handle)
        os.replace(tmp, _last_good_path(url))
    except OSError as e:
        print("WARN last good copy not saved", e, file=sys.stderr)

# A copy committed to the repo, used only when the Actions cache has no usable copy
# (a fresh cache, an evicted one, or a layer that never succeeded since the cache began).
# Same file format and name as the cached copy; see data/last-good-seed/README.md.
SEED_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "last-good-seed")

def _seed_load(url):
    try:
        with open(os.path.join(SEED_DIR, hashlib.sha256(url.encode("utf-8")).hexdigest() + ".json"), encoding="utf-8") as handle:
            row = json.load(handle)
        fetched = str(row["fetched"])
        dt.datetime.fromisoformat(fetched)
    except (OSError, ValueError, KeyError, TypeError):
        return None, ""
    if row.get("url") != url or not isinstance(row.get("doc"), dict):
        return None, ""
    return row["doc"], fetched + " (committed seed copy, no cached copy was available)"

def _last_good_load(url):
    try:
        with open(_last_good_path(url), encoding="utf-8") as handle:
            row = json.load(handle)
        fetched = dt.datetime.fromisoformat(row["fetched"])
    except (OSError, ValueError, KeyError, TypeError):
        return _seed_load(url)
    if NOW - fetched > LAST_GOOD_MAX_AGE:
        return _seed_load(url)
    return row.get("doc"), row["fetched"]

# Sources that get a few retries on a transient failure (5xx, timeout, dropped
# connection) before they count as failed: {source name: total attempts}. The NPWS
# visitor areas layer is also in LAST_GOOD_SOURCES, so a layer that stays down falls
# back to the copy the Actions cache kept from an earlier build. The NPWS alerts feeds
# are retried but never use an old copy: closures are always read live.
RETRY_ATTEMPTS = {"npws_visitor_areas": 3, "npws_alerts_api": 3, "npws_alerts_rss": 3}

def _has_features(url, doc):
    """A layer query that returns no features at all is a failure, not an empty state.

    Only the first page is checked: a later page can be legitimately short.
    """
    if "resultOffset=0" not in url:
        return True
    return isinstance(doc, dict) and bool(doc.get("features"))

# Sources whose HTTP 200 answer must pass a check before it counts as a success.
RESPONSE_CHECKS = {"npws_visitor_areas": _has_features}

def fetch(name, url, timeout=90):
    # npws_reserves last-good is the complete layer, applied by nsw_conditions
    # after a time budget or a 503/timeout, not a per-page retry.
    return source_fetch.fetch_json(
        name, url, timeout, read=lambda u, t: _read_response(u, timeout=t), src=SRC, stamp=NOW.isoformat(),
        last_good=name in LAST_GOOD_SOURCES, use_copy=name in LAST_GOOD_SOURCES and name != "npws_reserves",
        save=_last_good_save, load=_last_good_load, attempts=RETRY_ATTEMPTS.get(name, 1),
        valid=RESPONSE_CHECKS.get(name))

def fetch_text(name, url, headers=None):
    """Bytes of a non-JSON feed. A failure is recorded and returns nothing."""
    try:
        body, retries = source_fetch.call_with_retry(lambda: _read_response(url, headers), RETRY_ATTEMPTS.get(name, 1), label=name)
        SRC[name] = {"ok": True, "url": url, "fetched": NOW.isoformat()}
        if retries: SRC[name]["retries"] = retries
        return body
    except Exception as e:
        SRC[name] = {"ok": False, "url": url, "error": str(e)[:200]}; print("WARN", name, e, file=sys.stderr); return None

def coords(g):
    if not g: return
    if g["type"] == "GeometryCollection":
        for x in g["geometries"]: yield from coords(x)
        return
    def walk(c):
        if isinstance(c[0], (int, float)): yield c
        else:
            for x in c: yield from walk(x)
    yield from walk(g["coordinates"])

def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[1], a[0], b[1], b[0]))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 6371*2*math.asin(math.sqrt(h))

def near(pt, g, r):
    return any(km(pt, c) <= r for i, c in enumerate(coords(g)) if i % 3 == 0)

def region(lon, lat):
    return statecfg.region_id(STATE, lon, lat)

def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
# A leading "12." or "12)" is a list index, not part of the name.
# A leading number followed by a word (1 Wild Cherry Camp, 6 Mile Flat,
# 150 Meridian Rest Area) is the recorded source name and is kept.
_INDEX_PREFIX = re.compile(r"^(?:#\s*\d+[.)]?\s+|\d+[.)]\s+)")
def strip_index_name(name):
    """Keep recorded leading numbers; drop only punctuation list indexes.

    '1 Wild Cherry Camp' and '7 Oaks' stay as recorded. '12. Camp' or
    '3) Camp' (a list index added by a source) has the prefix dropped.
    Collapse internal whitespace so the H1 and <title> use the same exact
    string.
    """
    name = re.sub(r"\s+", " ", name or "").strip()
    match = _INDEX_PREFIX.match(name)
    if match:
        return name[match.end():].lstrip()
    return name
e = lambda s: html.escape(str(s or ""), quote=True)
def weekday_note_for(quote, camp=None, record=None, agency=None):
    """Short note after an official quote. Empty on a match, no weekday, or a parse error."""
    try:
        return weekday_note.mismatch_note(
            quote,
            agency or weekday_note.agency_for_camp(camp),
            record if record is not None else ((camp or {}).get("closure") or (camp or {}).get("upcoming_closure")),
        )
    except Exception:
        return ""
def quoted_html(quote, camp=None, record=None, agency=None):
    """Escaped official quote, then the weekday note. The quote itself is unchanged."""
    text = str(quote or "")
    out = e(text)
    note = weekday_note_for(text, camp, record, agency)
    if note:
        out += " " + e(note)
    return out
def quoted_text(quote, camp=None, record=None, agency=None):
    text = str(quote or "")
    note = weekday_note_for(text, camp, record, agency)
    return (text + " " + note).strip() if note else text
def agency_for_sa(camp):
    try:
        return weekday_note.agency_for_camp(camp)
    except Exception:
        return "Parks SA"
def feed_date(value):
    """Day month year in Australia/Melbourne. Empty when the feed has no date."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    when = None
    try:
        from email.utils import parsedate_to_datetime
        when = parsedate_to_datetime(raw)
    except (TypeError, ValueError, IndexError, OverflowError):
        when = None
    if when is not None:
        if when.tzinfo is None:
            when = when.replace(tzinfo=dt.timezone.utc)
        day = when.astimezone(facts.MELBOURNE).date()
    else:
        day = facts.melbourne_date(raw)
    if not day:
        return ""
    return f"{day.day} {day.strftime('%B %Y')}"
def long_date(value):
    """Day month year, the same shape as other spoken dates. Keeps raw text that is not a date."""
    shown = feed_date(value)
    if shown:
        return shown
    return str(value or "").strip()[:10]
def feed_iso(value):
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        from email.utils import parsedate_to_datetime
        return parsedate_to_datetime(raw).isoformat()
    except (TypeError, ValueError, IndexError, OverflowError):
        return ""
def clean(s): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s or "")).strip()

def msdate(v):
    day = facts.melbourne_date(v)
    try: return day.strftime("%-d %b %Y") if day else ""
    except Exception: return ""
def closure_record(q):
    """Parks Victoria closure. A start after today is upcoming, not closed yet.

    Start and reopen are Australia/Melbourne calendar days. A missing start
    is treated as already in effect.
    """
    start = facts.melbourne_iso(q.get("clos_start"))
    reopen = facts.melbourne_iso(q.get("clos_open"))
    today = NOW.date().isoformat()
    upcoming = bool(start) and start > today
    # A reopen day on or before today has finished. Those records, including
    # ones previously flagged outdated, are not shown as closed.
    finished = bool(reopen) and reopen <= today and not upcoming
    desc = clean(q.get("clos_desc"))
    if re.search(r"\bre-?opened\b", desc, re.I) and not re.search(r"\b(?:remains?|is|are|will be)\s+closed\b", desc, re.I):
        return None, False
    if finished:
        return None, False
    return {
        "status": q.get("clos_stat"),
        "desc": desc,
        "reason": clean(q.get("clos_reas")),
        "start": start or None,
        "reopen": reopen or None,
        "outdated": False,
    }, upcoming
def closure_info(lab, p):
    name = (p.get("cross_name") or p.get("ezi_road_name_label") or p.get("name") or "").strip()
    if name.lower() == "unnamed": name = "Unnamed track"
    reason = clean(" ".join(str(x) for x in (p.get("status"), p.get("comments")) if x))
    reopen = msdate(p.get("seasonal_open_date") or p.get("reopen_date"))
    return {"type": lab, "name": name, "reason": reason, "reopens": reopen}
# Last full camping='Y' response. On 27 Oct 2026 the column was still in the
# schema and null on every feature, so the filter returned nothing. A live
# response of at least this many sites replaces the file. A smaller non-zero
# response is left for the tests to reject, and does not overwrite the file.
RECREATION_CACHE = os.path.join(ROOT, "data", "recweb-camping-cache.json.gz")
RECREATION_CACHE_MIN = 342

def _recreation_cache_bytes(doc):
    payload = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as handle:
        handle.write(payload)
    return buf.getvalue()

def _load_recreation_cache():
    if not os.path.isfile(RECREATION_CACHE):
        return None
    try:
        with gzip.open(RECREATION_CACHE, "rt", encoding="utf-8") as handle:
            doc = json.load(handle)
    except Exception as exc:
        print("WARN recreation cache", exc, file=sys.stderr)
        return None
    if not (doc or {}).get("features"):
        return None
    return doc

def _save_recreation_cache(doc):
    try:
        body = _recreation_cache_bytes(doc)
        current = b""
        if os.path.isfile(RECREATION_CACHE):
            with open(RECREATION_CACHE, "rb") as handle:
                current = handle.read()
        if current == body:
            return
        os.makedirs(os.path.dirname(RECREATION_CACHE), exist_ok=True)
        tmp = RECREATION_CACHE + ".tmp"
        with open(tmp, "wb") as handle:
            handle.write(body)
        os.replace(tmp, RECREATION_CACHE)
    except Exception as exc:
        print("WARN recreation cache write", exc, file=sys.stderr)

def _recreation_sites_or_cache(name, doc):
    """Use the live camping feed, or the last full response when that feed is empty."""
    features = (doc or {}).get("features") or []
    if len(features) >= RECREATION_CACHE_MIN:
        _save_recreation_cache(doc)
        return doc
    if features:
        return doc
    cached = _load_recreation_cache()
    cached_n = len((cached or {}).get("features") or [])
    if not cached_n:
        return doc
    print(f"WARN {name}: camping filter returned no features; using cached recreation sites ({cached_n})", file=sys.stderr)
    info = dict(SRC.get(name) or {"ok": True, "url": ""})
    info["ok"] = True
    info["fallback"] = "cached recreation sites; live camping filter returned no features"
    info["fallback_features"] = cached_n
    SRC[name] = info
    return cached

def load_official(seen):
    """Campgrounds from the active state's official feed. Empty when that state has no feed yet."""
    rec_src = (STATE.get("sources") or {}).get("recreation_sites") or {}
    clo = (STATE.get("sources") or {}).get("closures") or {}
    found, state_closures = [], []
    if not rec_src.get("url"):
        return found, state_closures
    rec = _recreation_sites_or_cache(rec_src["key"], fetch(rec_src["key"], rec_src["url"]))
    for layer in clo.get("layers") or []:
        d = fetch(layer["key"], clo["url_template"].format(layer["id"]))
        for feature in (d or {}).get("features", []):
            state_closures.append((layer["label"], feature))
    source_id = rec_src.get("source_id") or SLUG
    category = LABELS.get("park_category") or ""
    for f in (rec or {}).get("features", []):
        q = f["properties"]; g = f.get("geometry")
        if q.get("published") != "Y" or not g: continue
        lon, lat = g["coordinates"][:2]
        s = slug(q["name"]); 
        if s in seen: s = f"{s}-{q['serial_no']}"
        seen.add(s)
        closed = (q.get("clos_stat") or "").upper()
        nearby_c = [closure_info(lab, c["properties"]) for lab, c in state_closures if c.get("geometry") and near((lon, lat), c["geometry"], 5)]
        record, upcoming = closure_record(q) if "CLOSURE" in closed else (None, False)
        status = "closed" if record and not upcoming else ("check" if nearby_c else "open")
        found.append({"slug": s, "id": q["serial_no"], "name": q["name"].strip(), "lat": round(lat, 6), "lon": round(lon, 6), "region": region(lon, lat),
            "status": status, "closure": None if upcoming else record, "upcoming_closure": record if upcoming else None,
            "access": clean(q.get("access_dsc")), "about": clean(q.get("comments")), "camping": clean(q.get("camping_c")), "caravans": clean(q.get("campervan_c")),
            "site_class": q.get("site_class"), "dis_access": q.get("dis_access"), "managed_by": q.get("maintained_by"), "data_date": facts.melbourne_iso(q.get("vers_date")) or str(q.get("vers_date") or "")[:10],
            "nearby_closures": nearby_c[:10], "source": source_id, "category": category, "state_slug": SLUG,
            "needs_review": False})
    return found, state_closures

def _coded_label(table, code):
    """Domain label for a coded value. Unknown and missing codes stay blank."""
    if not isinstance(table, dict) or code in (None, ""):
        return ""
    label = str(table.get(str(code)) or "").strip()
    if not label or label.lower() == "unknown":
        return ""
    return label

def load_npws(seen):
    """Camping areas from the NPWS Visitor Area layer. No fees or facilities are filled in.

    The layer URL and the camping subtype come from the state config. Day use
    areas and cemeteries are a different subtype and are not requested.
    """
    src = (STATE.get("sources") or {}).get("npws_visitor_areas") or {}
    base = str(src.get("url") or "").strip()
    subtype = src.get("camping_subtype")
    if not base or subtype in (None, ""):
        return []
    import urllib.parse
    import build_osm
    found = []
    offset = 0
    key = src.get("key") or "npws_visitor_areas"
    source_id = src.get("source_id") or "npws"
    category_fallback = LABELS.get("park_category") or ""
    while True:
        doc = fetch(key, source_fetch.npws_visitor_areas_url(base, subtype, offset))
        features = (doc or {}).get("features") or []
        for feature in features:
            attrs = feature.get("attributes") or {}
            geom = feature.get("geometry") or {}
            name = str(attrs.get("AssetName") or "").strip()
            # Misspelt layer names, spelt as on the camp's own NPWS page, so NPWS
            # alerts that name the camp match it (Sunburnt Beach, Algeboia).
            name = (src.get("name_fixes") or {}).get(name, name)
            if not name or "x" not in geom or "y" not in geom:
                continue
            lon, lat = float(geom["x"]), float(geom["y"])
            if build_osm.in_state(lat, lon):
                print(f"NPWS point inside Victoria, skipped: {name}")
                continue
            style = _coded_label(src.get("asset_style"), attrs.get("AssetStyle"))
            kind = _coded_label(src.get("asset_type"), attrs.get("AssetType"))
            flid = str(attrs.get("SAPFLID") or "").strip()
            oid = attrs.get("OBJECTID")
            s = slug(name)
            if s in seen:
                tail = slug(flid) or (str(oid) if oid is not None else "npws")
                s = f"{s}-{tail}"[:90].strip("-")
            n = 2
            base_slug = s
            while s in seen:
                s = f"{base_slug}-{n}"
                n += 1
            seen.add(s)
            camp = {"slug": s, "id": oid if oid is not None else (flid or s), "name": name,
                "lat": round(lat, 6), "lon": round(lon, 6), "region": region(lon, lat),
                "status": "check", "closure": None, "access": "", "about": "", "camping": "", "caravans": "",
                "site_class": style, "dis_access": None, "managed_by": "", "data_date": "",
                "nearby_closures": [], "source": source_id, "category": style or category_fallback, "state_slug": SLUG,
                "needs_review": False}
            if style:
                camp["asset_style"] = style
            if kind:
                camp["asset_type"] = kind
            if flid:
                camp["source_ref"] = flid
            found.append(camp)
        if not features or not (doc or {}).get("exceededTransferLimit"):
            break
        offset += len(features)
        if offset > 20000:
            break
    print(f"NPWS camping areas: {len(found)}")
    return found

_FACT_PROTECTED = ("status", "closure", "nearby_closures", "id", "slug", "lat", "lon", "source", "region", "name")
def _http(value):
    text = str(value or "").strip()
    if text and not text.startswith(("http://", "https://")): text = "https://" + text
    return text
def apply_row_facts(camp, row):
    """Copy display facts onto a camp. Status, closures and identity stay as they were."""
    protected = {key: camp.get(key) for key in _FACT_PROTECTED}
    if str(row.get("suits") or "").strip():
        camp["fac_tents"], camp["fac_caravans"], camp["fac_motorhomes"] = facts.suit_flags(row.get("suits"))
    if row.get("dogs") not in (None, ""):
        dogs_text, dogs_flag = facts.dogs_fields(row.get("dogs"))
        camp["dogs_text"] = dogs_text
        camp["fac_dogs"] = dogs_flag if dogs_flag is not None else facts.yn_flag(row.get("dogs"))
    for src, dest in (("dump_point", "fac_dump"), ("dump", "fac_dump"), ("showers", "fac_showers"), ("self_contained_only", "fac_self"), ("self_contained", "fac_self")):
        if row.get(src) not in (None, ""): camp[dest] = facts.yn_flag(row.get(src))
    toilets = facts.toilet_label(row.get("toilets"))
    if toilets:
        camp["toilets_text"] = toilets
        camp["fac_toilets"] = facts.yn_flag(row.get("toilets"))
    drink_raw = row.get("drinking_water")
    if drink_raw in (None, ""): drink_raw = row.get("potable_water")
    drink = facts.drinking_label(drink_raw)
    if drink: camp["drinking_water"] = drink
    water_source = facts.scrub_money(row.get("water_source"))
    if water_source: camp["water_source"] = water_source
    water_tap = facts.yes_no_label(row.get("water_tap"))
    if water_tap: camp["water_tap"] = water_tap
    booking_raw = row.get("booking_required")
    if booking_raw in (None, ""): booking_raw = row.get("booking")
    booking = facts.booking_label(booking_raw)
    if booking: camp["booking_label"] = booking
    fee_raw = str(row.get("fee_type") or "").strip().lower()
    if fee_raw in ("free", "donation", "paid"): camp["fee_type"] = fee_raw
    fee = facts.fee_label(row.get("fee_type"), row.get("fee_note"))
    if fee: camp["fee_label"] = fee
    if row.get("max_nights") not in (None, ""):
        nights = facts.nights_from(row.get("max_nights"))
        label = facts.stay_label(row.get("max_nights"), nights)
        if label:
            camp["max_nights"] = nights
            camp["max_stay"] = label
    access_raw = row.get("access_notes")
    if access_raw in (None, ""): access_raw = row.get("access")
    access = facts.scrub_money(access_raw)
    if access and access.lower() not in ("unknown", "yes", "no"): camp["access_notes"] = access
    rubbish = facts.scrub_money(row.get("rubbish"))
    if rubbish: camp["rubbish"] = rubbish
    for src, dest in (("vehicle_notes", "vehicle_notes"), ("accessibility", "accessibility"), ("self_sufficient_note", "self_sufficient_note"), ("area", "area"), ("source_scope", "source_scope"), ("source_note", "source_note"), ("condition_note", "condition_note")):
        text = facts.scrub_money(row.get(src))
        if text and text.lower() != "unknown":
            if text[0].islower(): text = text[0].upper() + text[1:]
            camp[dest] = text
    description = facts.scrub_money(row.get("description"))
    if description: camp["description"] = description
    for key in ("phone", "email"):
        val = str(row.get(key) or "").strip()
        if val: camp[key] = val
    if row.get("approximate_location") is True:
        camp["approximate_location"] = True
    operator = str(row.get("operator") or "").strip()
    if operator:
        camp["managed_by"] = operator
        camp["overlay_operator"] = operator
    website = _http(row.get("website"))
    if website: camp["website"] = website
    source_url = _http(row.get("source_url"))
    if source_url: camp["source_url"] = source_url
    extra_url = _http(row.get("also_source_url") or row.get("source_url2"))
    if extra_url and extra_url != camp.get("source_url"): camp["source_url2"] = extra_url
    checked = facts.checked_phrase(row.get("checked_date"))
    if checked: camp["checked_line"] = checked
    for key, value in protected.items(): camp[key] = value
    return camp
def load_datavic_enrichment():
    path = statecfg.path(STATE, "enrichment")
    if not os.path.isfile(path): return {}
    with open(path, encoding="utf-8") as handle: doc = json.load(handle)
    camps = doc.get("camps") if isinstance(doc, dict) else None
    return camps if isinstance(camps, dict) else {}
def apply_datavic_enrichment(camps):
    """Fill display facts on DataVic camps. Never changes status or closure.

    A site that leaves the Recreation Sites feed is omitted with the rest of
    the build. Its overlay row is left in place and reported, not written back.
    """
    overlay = load_datavic_enrichment()
    applied = mismatches = 0
    present = set()
    for camp in camps:
        source_id = ((STATE.get("sources") or {}).get("recreation_sites") or {}).get("source_id")
        if camp.get("source") != source_id: continue
        camp_id = str(camp.get("id"))
        present.add(camp_id)
        extra = overlay.get(camp_id)
        if not isinstance(extra, dict): continue
        want = str(extra.get("slug") or "").strip()
        if want and want != camp.get("slug"):
            mismatches += 1
            print(f"WARN datavic enrichment slug {camp.get('id')}: built {camp.get('slug')} overlay {want}", file=sys.stderr)
        apply_row_facts(camp, extra)
        camp["enriched"] = True
        applied += 1
    gone = []
    for key, extra in overlay.items():
        if key in present or not isinstance(extra, dict): continue
        name = str(extra.get("name") or extra.get("slug") or key).strip()
        slug_name = str(extra.get("slug") or "").strip()
        label = f"{name} ({key})" if not slug_name or slug_name == name else f"{name} / {slug_name} ({key})"
        gone.append(label)
    if gone:
        print(f"WARN datavic enrichment: {len(gone)} overlay site(s) no longer in the feed, so no page was built: {', '.join(gone)}", file=sys.stderr)
    print(f"DataVic enrichment applied to {applied} camps, {mismatches} slug mismatches")
    return applied
def apply_closed_override(camp, row):
    """Mark one OSM camp closed from a manual Parks Victoria page note.

    Runs after apply_row_facts, which puts status and closure back. DataVic
    camps never come through here.
    """
    override = row.get("closed_override")
    if not isinstance(override, dict):
        return False
    source_url = str(override.get("source_url") or "").strip()
    wording = str(override.get("wording") or "").strip()
    if not source_url or not wording:
        return False
    until = str(override.get("until") or "").strip()
    import check_parksvic
    # "reopen" is the first open day when Parks Victoria's "until X" means closed through X.
    end = str(override.get("reopen") or "").strip() or check_parksvic.closure_end(wording) or until
    today = NOW.date().isoformat()
    if (end and end <= today) or facts.override_expired(until, today):
        print(f"Closure override expired: {camp.get('name')} until {end or until}")
        return False
    if not check_parksvic.wording_closes_camp(wording, camp.get("name") or ""):
        print(f"Closure override is not this campground: {camp.get('name')}")
        return False
    checked = override.get("checked_date")
    if "parks.vic.gov.au" in source_url.lower():
        # Parks Victoria took the notice down: clear the closure only when the
        # page was read successfully and shows no camp-specific closure.
        # Generic template labels such as "This area is closed" do not count.
        review = check_parksvic.review_manual_closure(
            check_parksvic.override_page(source_url, NOW),
            camp.get("name") or "",
            wording,
            checked,
            today,
        )
        if review.get("read_ok") and review.get("checked"):
            checked = review["checked"]
        if review.get("gone"):
            print(f"Closure override cleared, notice gone from Parks Victoria: {camp.get('name')} ({source_url})")
            camp["status"] = "check"
            camp["closure"] = None
            camp["condition_note"] = review.get("note") or check_parksvic.MAYBE_ENDED_NOTE
            CLOSURE_NOTICE_WARNINGS.append({
                "kind": "parksvic_notice_gone",
                "state": camp.get("state_slug") or SLUG or "vic",
                "name": camp.get("name") or "",
                "slug": camp.get("slug") or "",
                "checked": checked,
                "source_url": source_url,
                "reason": review.get("reason") or "notice not on the page",
            })
            return False
        print(f"Closure override kept: {camp.get('name')} ({review.get('reason')})")
        if review.get("stale"):
            CLOSURE_NOTICE_WARNINGS.append({
                "kind": "parksvic_check_stale",
                "state": camp.get("state_slug") or SLUG or "vic",
                "name": camp.get("name") or "",
                "slug": camp.get("slug") or "",
                "checked": override.get("checked_date"),
                "source_url": source_url,
                "reason": review.get("reason") or "page not read",
            })
    camp["status"] = "closed"
    camp["closure"] = {
        "status": LABELS.get("closure_status") or "",
        "desc": wording,
        "reason": "",
        "start": None,
        "reopen": end or None,
        "outdated": False,
        "source_url": source_url,
        "checked": checked,
    }
    return True
def load_osm(seen):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import build_osm
    path = statecfg.path(STATE, "osm_camps")
    if not path or not os.path.isfile(path):
        print("Closure overrides applied: 0")
        return []
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    if isinstance(doc, dict): rows = doc.get("sites") or doc.get("camps") or []
    else: rows = doc
    corr_path = statecfg.path(STATE, "corrections")
    if corr_path:
        rows = build_osm.apply_corrections(rows, build_osm.load_corrections(corr_path))
    extra = []
    overrides = 0
    allowed = set(CAT_LABEL) | set(CAT_LABEL.values())
    for row in rows:
        name = (row.get("name") or "").strip()
        # OSM names sometimes arrive wrapped in quote marks ('"Hotel Hilton"').
        quoted = re.fullmatch(r'["\u201c\u2018\'](.+?)["\u201d\u2019\']', name)
        if quoted:
            name = quoted.group(1).strip()
        raw_cat = (row.get("category") or "").strip()
        if not name or not re.search(r"[A-Za-z0-9]", name): continue
        logged = None
        if raw_cat not in allowed:
            # Never guess a category. Keep the last one this camp had in git history,
            # or leave the camp off the site when it never had one. Either way it is logged.
            import quarantine
            rels = [os.path.relpath(p, ROOT) for p in (path, corr_path) if p]
            kept, logged = quarantine.resolve_field(ROOT, rels, SLUG, row, "category",
                                                    lambda v: v in allowed, NOW.date().isoformat())
            QUARANTINE.append(logged)
            print(f"QUARANTINE {SLUG} {row.get('osm_id')} {name}: {logged['reason']}", file=sys.stderr)
            if kept is None: continue
            raw_cat = kept
        s = slug(name)
        if s in seen:
            tail = slug(str(row.get("osm_id") or "osm")) or "osm"
            s = f"{s}-{tail}"[:90].strip("-")
        n = 2
        base = s
        while s in seen:
            s = f"{base}-{n}"; n += 1
        seen.add(s)
        cat = CAT_LABEL.get(raw_cat, raw_cat)
        camp = {"slug": s, "id": row.get("osm_id") or s, "osm_id": row.get("osm_id") or "", "name": name,
            "lat": row["lat"], "lon": row["lon"], "region": region(row["lon"], row["lat"]),
            "status": "check", "closure": None, "access": "", "about": "", "camping": "", "caravans": "",
            "site_class": cat, "dis_access": None, "managed_by": "", "data_date": "",
            "nearby_closures": [], "source": "osm", "category": cat, "state_slug": SLUG,
            "needs_review": bool(row.get("needs_review"))}
        apply_row_facts(camp, row)
        if apply_closed_override(camp, row):
            overrides += 1
        if cat == "Free" and str(row.get("fee_type") or "").strip().lower() == "paid":
            camp["category"] = "Camping area"
            camp["site_class"] = "Camping area"
        if cat == PV_LABEL and not camp.get("phone"): camp["phone"] = LABELS.get("phone") or ""
        shown = strip_index_name(camp["name"])
        if shown != camp["name"]:
            # Slug stays on the original name so the old URL keeps working.
            camp["former_name"] = camp["name"]
            camp["name"] = shown
        # OSM has "Goveners Waterhole". QPWS spells it Governors Waterhole.
        # Keep the published slug so /qld/camp/goveners-waterhole/ stays the page URL.
        if SLUG == "qld" and (camp.get("osm_id") or "") == "n9465649215" and camp["name"] != "Governors Waterhole":
            camp.setdefault("former_name", camp["name"])
            camp["name"] = "Governors Waterhole"
        if SLUG == "qld":
            camp["_osm_row"] = row
        extra.append(camp)
        if logged:
            logged["slug"] = s
    print(f"Closure overrides applied: {overrides}")
    return extra
camps, seen, closures = [], set(), []
loaded = []
_page_states = statecfg.page_states()
for state in _page_states:
    if not statecfg.public_build_allowed(state):
        preview = {item.get("slug") for item in _page_states} - {item.get("slug") for item in statecfg.enabled()}
        if state.get("slug") not in preview:
            raise SystemExit("Refusing public build for %s: activation gates are not met" % (state.get("slug") or ""))
    bind(state)
    if state.get("slug") == "sa" and (state.get("files") or {}).get("official_inventory"):
        import sa_inventory
        import parks_sa
        # One GET of the closures index. A failure keeps the last good copy
        # and must not fail the build. fetched stays at that earlier read.
        live = parks_sa.load_for_build(LAST_GOOD_DIR, now=NOW)
        if live.get("use_snapshot"):
            official = sa_inventory.load_camps(seen, moment=NOW)
        else:
            official = sa_inventory.load_camps(seen, moment=NOW, live_notices=live.get("notices") or [])
        SRC["parks_sa"] = parks_sa.source_status(live)
        if not live.get("ok"):
            print("FALLBACK: parks_sa %s" % (live.get("reason") or "last good copy"), file=sys.stderr)
        ALERTS_UPDATED["sa"] = parks_sa.stamp(live)
        loaded.append((state, official, [], []))
        continue
    if state.get("slug") == "tas" and (state.get("files") or {}).get("inventory"):
        import tas_inventory
        official = tas_inventory.load_camps(seen)
        loaded.append((state, official, [], []))
        continue
    if state.get("slug") == "nt" and (state.get("files") or {}).get("booking"):
        import nt_inventory
        official = nt_inventory.load_camps(seen)
        loaded.append((state, official, [], []))
        continue
    if state.get("slug") == "wa" and (state.get("files") or {}).get("inventory"):
        # Council-checked OpenStreetMap camps first, then Main Roads 24-hour
        # rest areas as their own region.
        import wa_inventory
        official = wa_inventory.load_camps(seen) + wa_inventory.load_rest_areas(seen)
        loaded.append((state, official, [], []))
        continue
    CAT_LABEL["park_campground"] = PV_LABEL
    visitor = (STATE.get("sources") or {}).get("npws_visitor_areas") or {}
    if visitor.get("url") and visitor.get("camping_subtype") not in (None, ""):
        official, state_closures = load_npws(seen), []
    elif ((STATE.get("sources") or {}).get("qpws_camps") or {}).get("url"):
        import qld_conditions
        official = qld_conditions.load_camps(STATE, fetch, region, slug, seen, LABELS.get("park_category") or "")
        state_closures = []
    else:
        official, state_closures = load_official(seen)
    loaded.append((state, official, load_osm(seen), state_closures))
def assign_filters(camp):
    """Cost is the known fee. Type is the place filter, separate from the page label."""
    if camp.get("source") in ("npws", "qpws"):
        camp["cost"] = ""
        camp["type_filter"] = LABELS.get("type_filter") or ""
        return camp
    fee = str(camp.get("fee_type") or "").strip().lower()
    cat = camp.get("category") or ""
    # "Camping area" is a place label, not a fee. Only fee_type paid (or a Parks Victoria paid camp) is known paid.
    if fee == "paid" or cat == PV_LABEL:
        camp["cost"] = "paid"
    elif fee in ("free", "donation") or cat == "Donation":
        camp["cost"] = "free"
    else:
        camp["cost"] = ""
    if cat == "Showground": camp["type_filter"] = "Showground"
    elif cat in ("Council park", "Council park (leased)"): camp["type_filter"] = "Council"
    elif cat == "Rest area": camp["type_filter"] = "Rest area"
    elif cat in (LABELS.get("park_category") or "", PV_LABEL): camp["type_filter"] = LABELS.get("type_filter") or ""
    else: camp["type_filter"] = ""
    return camp
def nearest_places(camp, towns, limit=8):
    scored = []
    for town in towns:
        scored.append((km((camp["lon"], camp["lat"]), (town["lon"], town["lat"])), town["name"]))
    scored.sort()
    names, seen = [], set()
    for dist, place_name in scored:
        key = place_name.casefold()
        if key in seen: continue
        seen.add(key)
        names.append((dist, place_name))
        if len(names) >= limit: break
    return names
def assign_near_places(camps):
    """NSW camp pages name the nearest city or town, not a closer locality.

    The place file is official PlacePoint rows. Victoria has no file, so its
    pages are unchanged. A locality is used only when no city or town is
    within 40 km.
    """
    places_path = statecfg.path(STATE, "places")
    if not places_path or not os.path.isfile(places_path):
        return
    import towns as town_mod
    places = json.load(open(places_path, encoding="utf-8"))
    for camp in camps:
        name, dist = town_mod.nearest_label(camp["lat"], camp["lon"], places)
        if not name or name.casefold() == camp["name"].casefold():
            continue
        camp["near_place"] = name
        camp["near_km"] = round(dist, 1)

def assign_title_towns(camps):
    """City or town within 40 km, for titles only.

    Does not set near_place, so camp pages keep their existing Near line and
    layout. Uses the official places file when the state has one, otherwise
    the towns file.
    """
    places_path = statecfg.path(STATE, "places")
    towns_path = statecfg.path(STATE, "towns")
    path = places_path if places_path and os.path.isfile(places_path) else towns_path
    if not path or not os.path.isfile(path):
        return
    import towns as town_mod
    places = json.load(open(path, encoding="utf-8"))
    for camp in camps:
        name, dist = town_mod.nearest_title_town(camp["lat"], camp["lon"], places)
        if not name or name.casefold() == (camp.get("name") or "").casefold():
            continue
        camp["title_town"] = name

RECORD_CORRECTION_FILES = {
    "nsw": "manual-corrections-nsw.json",
    "qld": "manual-corrections-qld.json",
    "tas": "manual-corrections-tas.json",
}

def apply_record_corrections(state, camps):
    """George's dated corrections for agency camps, stored in the manual corrections files.

    Keys "closure:<slug>" replace the stored closure wording (and optionally the
    reopen date) of a camp that is already closed; the status is never changed.
    Keys "page_name:<slug>" set the page name used for the H1 and title.
    """
    name = RECORD_CORRECTION_FILES.get(state["slug"])
    if not name:
        return
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", name)
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return
    if not isinstance(data, dict):
        return
    by_slug = {c.get("slug"): c for c in camps}
    for key, row in data.items():
        if not isinstance(row, dict):
            continue
        if key.startswith("closure:"):
            camp = by_slug.get(key.split(":", 1)[1])
            closure = (camp or {}).get("closure")
            if not camp or camp.get("status") != "closed" or not isinstance(closure, dict):
                continue
            desc = str(row.get("closure_desc") or "").strip()
            if desc:
                closure["desc"] = desc
            if "closure_reopen" in row:
                closure["reopen"] = str(row.get("closure_reopen") or "")
        elif key.startswith("page_name:"):
            camp = by_slug.get(key.split(":", 1)[1])
            page_name = str(row.get("page_name") or "").strip()
            if camp and page_name:
                camp["page_name"] = page_name

def assign_page_names(camps):

    """Duplicate names get a nearest-place subtitle so the title and h1 differ."""
    import towns as town_mod
    towns = town_mod.load(STATE["slug"])
    groups = {}
    for camp in camps:
        groups.setdefault(camp["name"].casefold(), []).append(camp)
    for group in groups.values():
        if len(group) < 2: continue
        choices = {id(camp): nearest_places(camp, towns) for camp in group}
        used = set()
        for camp in sorted(group, key=lambda camp: choices[id(camp)][0][0]):
            if camp.get("near_place"):
                place = camp["near_place"]
            else:
                place = next((name for dist, name in choices[id(camp)] if name.casefold() not in used), choices[id(camp)][0][1])
            used.add(place.casefold())
            camp["page_name"] = f"{camp['name']}, near {place}"
        labels = {}
        for camp in group:
            labels.setdefault(camp["page_name"].casefold(), []).append(camp)
        for dupes in labels.values():
            if len(dupes) < 2: continue
            for camp in dupes:
                camp["page_name"] = f"{camp['page_name']}, {REGIONS[camp['region']][0]}"
        labels = {}
        for camp in group:
            labels.setdefault(camp["page_name"].casefold(), []).append(camp)
        for dupes in labels.values():
            if len(dupes) < 2: continue
            ordered = sorted(dupes, key=lambda camp: (camp["lat"], camp["lon"]))
            if len(ordered) == 2:
                ordered[0]["page_name"] += " (south)"
                ordered[1]["page_name"] += " (north)"
            else:
                for index, camp in enumerate(ordered, 1):
                    camp["page_name"] += f" ({index})"
def disambiguate_names(group):
    """Duplicate names with no towns file keep the source id, which is a real field."""
    groups = {}
    for camp in group:
        groups.setdefault(camp["name"].casefold(), []).append(camp)
    for rows in groups.values():
        if len(rows) < 2:
            continue
        for camp in rows:
            ref = str(camp.get("source_ref") or camp.get("id") or "").strip()
            if ref:
                camp["page_name"] = f"{camp['name']} ({ref})"
by_state = {}
TAS_ALERT_RESULT = None
WA_ROADS = None
for state, official, osm_rows, state_closures in loaded:
    bind(state)
    visitor = (state.get("sources") or {}).get("npws_visitor_areas") or {}
    qpws = (state.get("sources") or {}).get("qpws_camps") or {}
    if official and (visitor.get("url") or qpws.get("url")):
        import build_osm
        before = len(osm_rows)
        osm_rows = build_osm.dedupe_datavic(osm_rows, official)
        print(f"OSM camps near an {'NPWS' if visitor.get('url') else 'QPWS'} point left out: {before - len(osm_rows)}")
    state_camps = official + osm_rows
    if state.get("permit_only_areas"):
        import qld_conditions
        state_camps, dropped = qld_conditions.exclude_permit_only(state_camps, state)
        no_lga = sum(1 for camp in state_camps if not camp.get("lga"))
        print(f"Permit-only council areas: {len(dropped)} camps left out "
              f"({sum(1 for camp in dropped if camp.get('source') != 'osm')} QPWS, {sum(1 for camp in dropped if camp.get('source') == 'osm')} OpenStreetMap); "
              f"{no_lga} kept camps are outside every council polygon")
    if statecfg.path(state, "enrichment"):
        apply_datavic_enrichment(state_camps)
    sources = state.get("sources") or {}
    if sources.get("npws_alerts_api") or sources.get("npws_alerts_rss") or sources.get("rfs_fdr"):
        import nsw_conditions
        nsw_conditions.apply(state_camps, sources, fetch, fetch_text)
        if sources.get("npws_alerts_api") or sources.get("npws_alerts_rss"):
            stamped = next((c for c in state_camps if c.get("alerts_feed")), {})
            ALERTS_UPDATED[state["slug"]] = {
                "label": f"{state.get('abbrev') or state['slug'].upper()} alerts",
                "updated": stamped.get("alerts_updated") or "",
                "feed": stamped.get("alerts_feed") or (sources.get("npws_alerts_api") or {}).get("page") or "",
            }
            bind(state)
    if sources.get("qpws_alerts_rss") or sources.get("bom_fdr_qld") or sources.get("qldtraffic"):
        import qld_conditions
        stamp = qld_conditions.apply(state_camps, state, fetch, fetch_text, SRC)
        if sources.get("qpws_alerts_rss"):
            ALERTS_UPDATED[state["slug"]] = {
                "label": f"{state.get('abbrev') or state['slug'].upper()} alerts",
                "agency": LABELS.get("alerts_agency") or "QPWS",
                "updated": stamp.get("updated") or "",
                "feed": stamp.get("feed") or (sources.get("qpws_alerts_rss") or {}).get("page") or "",
            }
            bind(state)
    if sources.get("cfa_fdr") and sources.get("cfa_tfb_districts"):
        import cfa_conditions
        cfa_conditions.apply(state_camps, sources, fetch, fetch_text, SRC)
    if state.get("slug") == "sa" and (sources.get("cfs_fdr") or sources.get("cfs_districts")):
        import sa_fire
        sa_fire.apply(state_camps, state, fetch_text, SRC, now=NOW)
    if state.get("slug") == "tas" and (sources.get("pws_alerts") or {}).get("url"):
        import tas_alerts
        fetched = tas_alerts.fetch_alerts(fetch_text, LAST_GOOD_DIR, now=NOW)
        TAS_ALERT_RESULT = fetched
        tas_alerts.apply_alerts(state_camps, fetched["alerts"])
        ALERTS_UPDATED[state["slug"]] = tas_alerts.stamp(fetched)
        counted = tas_alerts.counts(state_camps)
        print(
            "TAS alerts: %s amber, %s closed, %s campfire note%s"
            % (counted["amber"], counted["closed"], counted["campfire"], " (last good)" if fetched.get("stale") else "")
        )
    if state.get("slug") == "wa":
        import wa_inventory
        WA_ROADS = wa_inventory.load_road_events(fetch)
        near = wa_inventory.apply_road_events(state_camps, WA_ROADS["events"], (state.get("roads") or {}).get("radius_km") or wa_inventory.ROAD_RADIUS_KM)
        fire = state.get("fire") or {}
        for camp in state_camps:
            camp["fire_link"] = {"label": fire.get("unmapped_label") or "", "url": fire.get("url") or "", "button": "EmergencyWA"}
        print("WA: %s camps, %s rest areas, %s road closures, %s incidents with a closure, %s places near one%s" % (
            sum(c.get("wa_kind") == "camp" for c in state_camps), sum(c.get("wa_kind") == "rest_area" for c in state_camps),
            WA_ROADS["closures"], WA_ROADS["incidents"], near, " (preview fixture)" if WA_ROADS.get("fixture") else ""))
    for camp in state_camps:
        shown = re.sub(r"\s+", " ", camp.get("name") or "").strip()
        if shown and shown != camp.get("name"):
            camp.setdefault("former_name", camp["name"])
            camp["name"] = shown
        assign_filters(camp)
    town_path = statecfg.path(state, "towns")
    if town_path and os.path.isfile(town_path):
        assign_near_places(state_camps)
        assign_page_names(state_camps)
    else:
        disambiguate_names(state_camps)
    apply_record_corrections(state, state_camps)
    assign_title_towns(state_camps)
    camps.extend(state_camps)
    closures.extend(state_closures)
    by_state[state["slug"]] = state_camps
def _place_key(name):
    """Camp name without the campground or campsite words, for duplicate places."""
    text = re.sub(r"\b(campgrounds?|camping areas?|camping sites?|campsites?|camps?|sites?)\b", " ", name or "", flags=re.I)
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()
def dedupe_places(rows):
    """Drop an OSM camp that repeats an official one.

    Same slug, or the same name within 200 m. Paradise Beach Campsite on the
    Victorian side of the river is the same place as the NPWS campground.
    """
    import build_osm
    official = [camp for camp in rows if camp.get("source") != "osm"]
    drop = set()
    for camp in rows:
        if camp.get("source") != "osm":
            continue
        key = _place_key(camp.get("name") or "")
        for other in official:
            same_slug = camp.get("slug") and camp.get("slug") == other.get("slug")
            same_place = bool(key) and key == _place_key(other.get("name") or "") and build_osm.metres(camp["lat"], camp["lon"], other["lat"], other["lon"]) <= 200
            if same_slug or same_place:
                drop.add(id(camp))
                break
    if drop:
        print(f"Duplicate camps removed: {len(drop)}")
    return [camp for camp in rows if id(camp) not in drop]
camps = dedupe_places(camps)
kept_ids = {id(camp) for camp in camps}
for key, rows in list(by_state.items()):
    by_state[key] = [camp for camp in rows if id(camp) in kept_ids]
camps.sort(key=lambda c: c["name"].lower())
for rows in by_state.values():
    rows.sort(key=lambda c: c["name"].lower())
contacts.apply_state_contacts(by_state)
_park_links = {}
for _slug in contacts.PARK_LINK_HOSTS:
    _rel = ((statecfg.by_slug(_slug) or {}).get("files") or {}).get("park_links") or ""
    if _rel:
        _park_links[_slug] = contacts.load_park_links(_slug, _rel if os.path.isabs(_rel) else os.path.join(ROOT, _rel))
for _slug, _n in contacts.apply_park_websites(by_state, _park_links).items():
    if _slug in _park_links:
        print(f"Official park website {_slug}: {_n} of {len(_park_links[_slug])} mapped camps")
for slug, rows in by_state.items():
    with_button = sum(1 for camp in rows if contacts.page_has_contact_button(camp))
    info = sum(1 for camp in rows if (camp.get("info_line") or {}).get("phone") == contacts.NPWS_PHONE)
    pws = sum(1 for camp in rows if (camp.get("info_line") or {}).get("phone") == contacts.PWS_PHONE)
    qgov = sum(1 for camp in rows if (camp.get("info_line") or {}).get("phone") == contacts.QGOV_PHONE)
    road = sum(1 for camp in rows if camp.get("road_line"))
    print(f"Contacts {slug}: {with_button} pages with a button, {info} NPWS line, {pws} PWS line, {road} road line, {qgov} 13 QGOV")

def _camp_state(camp):
    slug = camp.get("state_slug") or ""
    if slug:
        return slug
    return ""

def _normal_status(camp):
    """Status to restore when a future closure is not in force yet."""
    if camp.get("source") == "datavic" and not camp.get("nearby_closures"):
        return "open"
    if camp.get("status") == "open":
        return "open"
    return "check"

def _future_closure_start(record, now):
    """A clear future start date, or '' when the start is missing or already begun.

    Prefer the structured start on the record. Otherwise read 'closed from' /
    'will be closed from' wording. If the date is unclear, return ''.
    """
    record = record or {}
    today = now.date().isoformat()
    start = str(record.get("start") or "")[:10]
    if start and start > today:
        return start
    desc = str(record.get("desc") or record.get("reason") or "")
    if not desc:
        return ""
    if not re.search(r"\b(?:will be closed from|closed from|will be closed|closes from)\b", desc, re.I):
        # A structured start that is today or earlier stays current. Do not
        # invent a future start from unrelated wording.
        if start:
            return ""
    try:
        import nsw_conditions
        timing = nsw_conditions.closure_timing(desc, now)
    except Exception:
        return ""
    parsed = str(timing.get("start") or "")[:10]
    if timing.get("kind") == "upcoming" and parsed and parsed > today:
        return parsed
    return ""

def reclassify_future_closures(rows, now=None):
    """A closure whose start is still in the future is upcoming, not closed."""
    now = now or NOW
    moved = []
    for camp in rows:
        if camp.get("status") != "closed":
            continue
        record = camp.get("closure") or {}
        start = _future_closure_start(record, now)
        if not start:
            continue
        upcoming = dict(record)
        upcoming["start"] = start
        upcoming["upcoming"] = True
        camp["upcoming_closure"] = upcoming
        camp["closure"] = None
        camp["status"] = _normal_status(camp)
        camp.pop("notice_status", None)
        moved.append(camp)
    if moved:
        print("Future-dated closures treated as upcoming: %s" % len(moved))
        for camp in moved:
            start = (camp.get("upcoming_closure") or {}).get("start") or ""
            print("  upcoming %s %s %s starts %s" % (
                camp.get("state_slug") or "", camp.get("name") or "", camp.get("slug") or "", start))
    return moved

def _expected_finish_date(text, today):
    """Date from 'expected to be finished/complete by <month or date>', or None."""
    match = re.search(
        r"expected to be (?:finished|complete|completed)\s+by\s+([^.;]+)",
        text or "",
        re.I,
    )
    if not match:
        return None
    phrase = match.group(1).strip()
    try:
        import digest_kit
        parsed = digest_kit.parse_until(phrase, today.year)
    except Exception:
        parsed = None
    if parsed is None:
        return None
    # "mid-December" in late December is this year; in January it is last year.
    if parsed > today + dt.timedelta(days=180):
        try:
            parsed = parsed.replace(year=parsed.year - 1)
        except ValueError:
            return parsed
    return parsed

def closure_guard(rows, now=None):
    """Non-fatal warnings for future starts still counted closed, and stale expected-finish dates."""
    now = now or NOW
    today = now.date()
    warnings = []
    for camp in rows:
        state = camp.get("state_slug") or ""
        name = camp.get("name") or ""
        slug = camp.get("slug") or ""
        closure = camp.get("closure") or {}
        upcoming = camp.get("upcoming_closure") or {}
        if camp.get("status") == "closed":
            start = _future_closure_start(closure, now)
            if start:
                warnings.append({
                    "kind": "future_start_still_closed",
                    "state": state,
                    "name": name,
                    "slug": slug,
                    "start": start,
                })
        for record in (closure, upcoming):
            text = " ".join(str(record.get(key) or "") for key in ("desc", "reason", "wording"))
            finish = _expected_finish_date(text, today)
            if finish and finish < today:
                warnings.append({
                    "kind": "expected_finish_passed",
                    "state": state,
                    "name": name,
                    "slug": slug,
                    "expected_finish": finish.isoformat(),
                    "text": text[:180],
                })
                break
    for extra in CLOSURE_NOTICE_WARNINGS:
        warnings.append(extra)
    for row in warnings:
        print("WARN closure guard: %s %s %s %s %s" % (
            row.get("kind"), row.get("state"), row.get("name"), row.get("slug"),
            row.get("start") or row.get("expected_finish") or row.get("checked") or ""))
    if not warnings:
        print("Closure guard: no warnings")
    else:
        print("Closure guard: %s warning%s" % (len(warnings), "" if len(warnings) == 1 else "s"))
    return warnings

reclassify_future_closures(camps)
for rows in by_state.values():
    reclassify_future_closures(rows)

# ---------- rendering ----------
CSS = """:root{--g:#2f5d3a;--o:#c2571a;--bg:#fbfaf6}*{box-sizing:border-box}body{margin:0;font:16px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#222;background:var(--bg)}
header{background:var(--g);color:#fff}.banner{max-width:1120px;margin:0 auto;padding:.45rem 1rem .35rem;display:flex;flex-wrap:wrap;align-items:center;justify-content:flex-start;gap:.15rem 0}
.banner-row{display:flex;align-items:center;justify-content:flex-start;width:100%;min-width:0;flex:1 0 100%;flex-wrap:nowrap;gap:.25rem .5rem}
.brand{order:0;flex:0 0 auto;min-width:0;max-width:100%;color:#fff;text-decoration:none;font-weight:700;font-size:2.4rem;line-height:1.05;display:inline-flex;align-items:center;gap:.45rem;white-space:nowrap}
.logo{width:4.8rem;height:4.8rem;flex:0 0 auto;display:block;object-fit:contain}
nav{flex:1 1 auto;min-width:0;display:flex;flex-wrap:nowrap;justify-content:flex-start;align-items:center;gap:.3rem .85rem}
nav a{color:#e8f0e9;text-decoration:none;font-weight:400;font-size:.95rem;white-space:nowrap}
.digest-cta{order:2;margin-left:auto;flex:0 0 auto;display:inline-flex;align-items:center;gap:.32rem;background:#f6c445;color:#1a1208;text-decoration:none;font-weight:700;font-size:.76rem;line-height:1.1;padding:.32rem .6rem;border-radius:6px;white-space:nowrap;min-height:32px}
.digest-cta:hover{background:#ffd36a;color:#1a1208}
.digest-cta:focus-visible{outline:3px solid #fff;outline-offset:3px}
.banner-row.brand-row{position:relative}
.chip-strip{order:1;margin:0 auto;flex:0 1 auto;min-width:0;display:inline-flex;align-items:center;color:#fff;text-decoration:none;font-size:.9rem;line-height:1.2;white-space:nowrap;padding:.38rem .85rem;border-radius:999px;background:rgba(255,255,255,.1);border:1px solid rgba(246,196,69,.75)}
.chip-strip strong{color:#f6c445;text-decoration:underline;text-underline-offset:2px}.chip-strip:hover{background:rgba(255,255,255,.18)}.chip-strip:focus-visible{outline:3px solid #fff;outline-offset:2px}.chip-strip .cs-short{display:none}
@media (max-width:1099px){.chip-strip{position:absolute;margin:0;left:auto;right:0;bottom:.05rem;padding:.1rem 0;border:0;border-radius:0;background:none;font-size:.78rem;line-height:1.15;color:#e8f0e9}.chip-strip .cs-long{display:none}.chip-strip .cs-short{display:inline}}
@media (max-width:799px){.chip-strip{font-size:.68rem}}
@media (max-width:720px){.chip-strip{right:0;left:calc(clamp(2.9rem,15.9vw,4.8rem) + .3rem);bottom:0;font-size:.74rem}}
@media (max-width:370px){.chip-strip{font-size:.68rem}}
.small-print{font-size:.85rem;color:#555}.pays-for{max-width:40rem;margin:1.2em 0}.pays-for h2{font-size:1.15rem;margin:0 0 .4rem;color:var(--g)}.pays-for ul{margin:.2rem 0 0 1.15rem;padding:0}.pays-for li{margin:.25rem 0}.optional-line{max-width:40rem;margin:.9em 0 .4em}
.tip-list{list-style:none;margin:1.5em 0;padding:0;display:flex;flex-direction:column;gap:1em;max-width:20em}.tip-btn{display:block;text-align:center;padding:.9em 1em;background:var(--g);color:#fff;border-radius:8px;font-weight:600;font-size:1.1em;text-decoration:none}.tip-btn:hover{background:#244a2e}.tip-btn:focus-visible{outline:3px solid var(--o);outline-offset:3px}
.digest-icon{display:block;flex:0 0 auto;width:14px;height:14px}
.digest-cta-short,.digest-cta-narrow{display:none}.digest-cta-mini{display:none}
.soon{margin:0;padding:6px 1rem;text-align:center;font-size:16px;font-weight:700;line-height:1.25;color:#fff;background:var(--o)}
.soon-sep{font-weight:700}
@media (max-width:720px){.soon{font-size:15px;padding:6px .5rem;white-space:nowrap}}
@media (max-width:360px){.soon{white-space:normal}}
@media (max-width:860px){.logo{width:clamp(2.9rem,15.9vw,4.8rem);height:clamp(2.9rem,15.9vw,4.8rem)}nav{gap:.2rem .55rem}nav a{font-size:clamp(.78rem,2.4vw,.95rem)}}
@media (max-width:720px){.banner{padding-left:.55rem;padding-right:.55rem}.brand{font-size:clamp(1.2rem,4.7vw,2.4rem);gap:.3rem}}
@media (max-width:640px){.digest-cta-long{display:none}.digest-cta-short{display:inline}}
@media (max-width:420px){.brand{font-size:clamp(1.12rem,5vw,1.35rem)}.digest-cta{padding:.2rem .4rem;gap:.2rem;min-height:0}.digest-cta-short{display:none}.digest-cta-narrow{display:inline}nav{gap:.12rem .2rem}nav a{font-size:.68rem}}
@media (max-width:370px){nav{gap:.08rem .2rem}nav a{font-size:.64rem}}
@media (max-width:430px){.nav-x{display:none}}
@media (max-width:359px){.digest-cta{padding:.1rem .28rem;gap:.12rem;font-size:.68rem}.digest-icon{width:12px;height:12px}.digest-cta-narrow{display:none}.digest-cta-mini{display:inline}}
main{max-width:980px;margin:0 auto;padding:1rem}h1{font-size:1.7rem;margin:.6rem 0}.muted{color:#666;font-size:.9rem}.hub-links{white-space:nowrap;max-width:100%;overflow-x:auto}@media (max-width:429px){.hub-links{font-size:clamp(.66rem,3.2vw,.9rem)}}
.page-head{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.35rem .75rem;margin:.1rem 0 .15rem}
.page-head h1{margin:0;flex:1 1 auto}.head-counts{margin:0;display:flex;flex-wrap:wrap;gap:.35rem;align-items:center}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)}
.inline-signup-box{background:#f3f7f1;border:1px solid #cfdcc9;border-left:4px solid #2f5d3a;border-radius:8px;padding:.7rem .9rem;margin:.8rem 0}.inline-signup-box.closed{background:#fbf1f0;border-color:#e5c6c3;border-left-color:#b71c1c}.inline-signup-box p{margin:0 0 .45rem}.inline-signup-box .inline-signup-small{margin:.35rem 0 0;font-size:.82rem}.inline-signup-box .signup-row button{min-height:44px}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
.badge{display:inline-block;padding:.1rem .55rem;border-radius:1rem;font-size:.8rem;font-weight:700;color:#fff}.open{background:#2e7d32}.closed{background:#b71c1c}.check{background:#e08a00}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:.8rem}.card{background:#fff;border:1px solid #e3e0d6;border-radius:10px;padding:.8rem}
.card a{color:var(--g);font-weight:600}.table-wrap{overflow-x:auto;max-width:100%;-webkit-overflow-scrolling:touch}.near-table{min-width:34rem}.town-links{margin:.2rem 0 1rem;padding-left:1.2rem}.town-links li{margin:.25rem 0}.static-camps{margin:1rem 0 .4rem}.static-camps h2{font-size:1.25rem;margin:.2rem 0 .35rem}.static-camp-links{list-style:none;margin:.2rem 0 .5rem;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:.15rem .9rem}.static-camp-links li{margin:0;line-height:1.35}.static-camp-links a{color:var(--g);font-weight:600}.static-camp-links .badge{margin-left:.35rem}.static-camp-more{margin:.15rem 0 .4rem}.browse-by-state{margin:1rem 0 .4rem}.browse-by-state h2{font-size:1.25rem;margin:.2rem 0 .35rem}.browse-by-state-links{list-style:none;margin:.2rem 0 .5rem;padding:0}.browse-by-state-links li{margin:0;line-height:1.5}.browse-by-state-links a{color:var(--g);font-weight:600;display:inline-flex;align-items:center;min-height:44px;padding:.15rem 0}.browse-by-state-more{list-style:none;margin:0 0 .35rem;padding:0 0 0 1rem;display:flex;flex-wrap:wrap;gap:0 .9rem}.browse-by-state-more li{margin:0}.browse-by-state-more a{font-weight:400;min-height:36px}.near-camps{list-style:none;margin:.4rem 0 1rem;padding:0}.near-camps li{background:#fff;border:1px solid #e3e0d6;border-radius:8px;padding:.55rem .7rem;margin:0 0 .45rem}.near-camps .badge{margin:0 .35rem}.near-note{display:block;color:#444;font-size:.88rem;margin-top:.25rem}.closure-list li{margin:.45rem 0}table{border-collapse:collapse;width:100%;background:#fff}td,th{border:1px solid #e3e0d6;padding:.35rem .5rem;text-align:left;font-size:.9rem}
.box{background:#fff;border:2px dashed var(--o);border-radius:10px;padding:1rem;margin:1rem 0}input,textarea,select,button{font:inherit;padding:.45rem;border:1px solid #bbb;border-radius:6px}button{background:var(--o);color:#fff;border:0;cursor:pointer}
.visitor-report{display:flex;flex-direction:column;align-items:stretch;gap:.7rem;max-width:32rem;margin:.35rem 0 0}
.vr-field{display:flex;flex-direction:column;gap:.15rem}
.visitor-report label{font-weight:700}
.visitor-report input,.visitor-report textarea{width:100%;max-width:100%}
.visitor-report textarea{min-height:5.5rem;resize:vertical}
.visitor-report button{align-self:flex-start;font-weight:700;min-height:44px;padding:.55rem 1rem}
.visitor-report input:focus,.visitor-report textarea:focus,.visitor-report button:focus-visible{outline:3px solid var(--g);outline-offset:2px}
#report-camp{white-space:pre-line}
a{color:var(--g)}
.signup label{display:block;font-weight:700;margin:0 0 .35rem}
.signup-row{display:flex;flex-wrap:wrap;gap:.6rem;align-items:center}
.signup-row input[type=email]{flex:1 1 auto;min-width:0;font-size:1.05rem;padding:.85rem .9rem;min-height:48px}
.signup-row input[type=email]:focus{outline:3px solid var(--g);outline-offset:2px}
.signup-row button{font-size:1.05rem;font-weight:700;padding:.85rem 1.25rem;min-height:48px}
@media (max-width:640px){.signup-row{flex-direction:column;align-items:stretch}.signup-row input[type=email],.signup-row button{width:100%;flex:0 0 auto}}
.notice{margin:1rem 0;padding:1.15rem 1.2rem;border-radius:10px;font-size:1.35rem;font-weight:700;line-height:1.35}
.notice.ok{background:#e7f2e4;color:#1e4620;border:3px solid var(--g)}
.notice.err{background:#fde8e4;color:#7f1d1d;border:3px solid #9a3412}
.warn{background:#fff4e5;border-left:4px solid var(--o);padding:.6rem .8rem;margin:1rem 0}
.map{height:440px;margin:1rem 0;border:1px solid #e3e0d6;border-radius:10px;background:#e7e4da}
.map-sm{height:240px}.legend{margin:-.2rem 0 1rem;font-size:.9rem}.legend .badge{margin-right:.35rem}
.finder{position:relative;z-index:500;display:flex;flex-wrap:wrap;align-items:center;gap:.4rem .5rem;margin:.35rem 0 .4rem;padding:8px 0}
.town-search{position:relative;flex:1 1 14rem;min-width:9rem;margin:0}
.town-row{display:flex;flex-wrap:nowrap;gap:.4rem;align-items:center}#town-search{flex:1 1 auto;min-width:0;width:100%;font-size:1rem;padding:.4rem .7rem;min-height:44px}
#town-clear{background:#555;min-height:44px;padding:.35rem .6rem}#town-suggest{position:absolute;z-index:20;left:0;right:0;top:calc(100% + 4px);list-style:none;margin:0;padding:0;background:#fff;border:1px solid #d9d4c8;border-radius:8px;max-height:22rem;overflow:auto}
#town-suggest button,#town-suggest a{display:block;width:100%;text-align:left;background:#fff;color:#222;border:0;border-bottom:1px solid #eee;border-radius:0;padding:.65rem .8rem;font-weight:500;min-height:44px;text-decoration:none}
#town-suggest button:hover,#town-suggest button:focus,#town-suggest button[aria-selected="true"],#town-suggest a:hover,#town-suggest a:focus,#town-suggest a[aria-selected="true"]{background:#f3f1ea}
.hit-tag{display:inline-block;font-size:.72rem;font-weight:700;letter-spacing:.03em;text-transform:uppercase;border-radius:4px;padding:.05rem .4rem;margin-right:.45rem;vertical-align:middle}
.hit-tag.town{background:#f4efe4;color:#6b3e12;border:1px solid #c2571a}
.hit-tag.camp{background:#e7f2e4;color:#1e4620;border:1px solid #2f5d3a}
.hit-meta{display:block;font-weight:400;color:#555;font-size:.85rem;margin-top:.1rem}
.near-list{padding-left:1.2rem}
.filters{display:flex;flex-wrap:wrap;align-items:center;gap:.35rem .45rem;margin:0}
.filters-all{display:none}
.filter-pop{position:relative}
.filter-btn{background:#fff;color:#222;border:1px solid #c9c3b6;border-radius:6px;min-height:44px;padding:.3rem .65rem;font-weight:600;white-space:nowrap;box-shadow:none}
.filter-btn[aria-expanded="true"]{border-color:var(--g);box-shadow:0 0 0 2px rgba(47,93,58,.2)}
.filter-caret{color:#555}
.filter-panel{position:absolute;z-index:5;top:calc(100% + 4px);left:0;min-width:15.5rem;background:#fff;border:1px solid #d9d4c8;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.12);padding:.45rem .75rem .55rem}
.filter-panel-title{display:none;margin:.35rem 0 .1rem;font-weight:700}
.filter-count{margin:0;font-weight:700;font-size:.95rem;white-space:nowrap}
.filter-status{display:inline-flex;align-items:center;gap:.7rem;margin-left:.35rem}
.filter-status-rule{width:1px;height:1.35rem;background:#d4cfc3;flex:0 0 auto}
.filter-empty{background:#fff;border:1px solid #e3e0d6;border-radius:8px;padding:.75rem .9rem;margin:0 0 .8rem}
.filter-note{margin:0 0 .35rem;font-size:.85rem;color:#555}
.hide-closed{display:inline-flex;align-items:center;gap:.35rem;margin:0;min-height:44px;white-space:nowrap;font-weight:600}
.filter-panel .filter-row{display:flex;flex-direction:column}
.filter-panel .filter-row label{display:flex;align-items:center;gap:.4rem;margin:0;min-height:2.25rem;font-weight:500}
.filter-sheet-body{display:contents}
.filter-sheet-top,.filter-sheet-bottom{display:none}
.filter-backdrop{display:none;position:fixed;inset:0;z-index:640;width:100%;height:100%;margin:0;padding:0;border:0;background:rgba(17,24,16,.45);cursor:pointer;touch-action:manipulation}
.filter-backdrop[hidden]{display:none !important}
html.filters-locked,html.filters-locked body{overflow:hidden}
@media (max-width:640px){
  .filters-all{display:inline-flex;flex:0 0 auto}
  .finder{flex-wrap:nowrap}
  .filters{display:none}
  .filter-backdrop:not([hidden]){display:block}
  .finder.filters-open{z-index:650}
  .finder.filters-open .filters{display:flex;position:fixed;z-index:660;left:0;right:0;bottom:0;top:auto;max-height:80vh;overflow:hidden;flex-direction:column;align-items:stretch;gap:0;margin:0;padding:0;background:#fff;border:0;border-radius:14px 14px 0 0;box-shadow:0 -8px 28px rgba(0,0,0,.22);pointer-events:auto;touch-action:manipulation}
  .filter-pop .filter-btn{display:none}
  .filter-panel{position:static;box-shadow:none;border:0;padding:0 0 .35rem;min-width:0}
  .filter-panel-title{display:block}
  .filter-count{white-space:normal}
  .filter-status{display:flex;flex-direction:column;align-items:stretch;gap:.35rem;margin:.2rem 0 0;width:100%}
  .filter-status-rule{width:100%;height:1px}
  .filter-sheet-body{display:block;overflow:auto;-webkit-overflow-scrolling:touch;flex:1 1 auto;min-height:0;padding:.35rem .9rem .7rem}
  .filter-sheet-top,.filter-sheet-bottom{display:flex;flex:0 0 auto;align-items:center;background:#fff;z-index:2}
  .filter-sheet-top{position:sticky;top:0;justify-content:space-between;padding:.25rem .35rem .25rem .9rem;border-bottom:1px solid #e3e0d6}
  .filter-sheet-title{margin:0;font-weight:700;font-size:1.05rem}
  .filter-sheet-close{background:transparent;color:#222;border:0;box-shadow:none;width:44px;height:44px;padding:0;font-size:1.8rem;line-height:1;touch-action:manipulation}
  .filter-sheet-bottom{position:sticky;bottom:0;padding:.65rem .9rem calc(.65rem + env(safe-area-inset-bottom));border-top:1px solid #e3e0d6}
  .filter-done{width:100%;min-height:48px;background:var(--g);color:#fff;border:0;border-radius:8px;font-weight:700;font-size:1.05rem;touch-action:manipulation}
}
.pin{background:transparent;border:none}.pin span{display:block;width:16px;height:16px;border-radius:50%;border:2px solid #fff;box-shadow:0 0 0 1px rgba(0,0,0,.35)}
a.btn,a.btn-alert{display:inline-block;background:var(--o);color:#fff;text-decoration:none;font-weight:600;padding:.45rem .8rem;border-radius:6px}
a.btn-alert{background:#9a3412;font-weight:700;padding:.7rem 1rem;font-size:1.05rem}
.leaflet-popup-content a{color:var(--g);font-weight:600}
a.back-map{display:inline-flex;align-items:center;min-height:44px;margin:0 0 .35rem;padding:.35rem .8rem;background:#fff;color:var(--g);border:1px solid var(--g);border-radius:6px;font-weight:700;text-decoration:none}
a.back-map:focus-visible{outline:3px solid var(--g);outline-offset:2px}
.a2hs{position:fixed;z-index:30;left:50%;bottom:12px;transform:translateX(-50%);width:min(28rem,calc(100% - 1.5rem));display:flex;align-items:flex-start;gap:.35rem;background:#fff;color:#222;border:1px solid #d9d4c8;border-radius:10px;box-shadow:0 6px 20px rgba(0,0,0,.16);padding:.45rem .35rem .45rem .75rem;font-size:.85rem;line-height:1.35}
.a2hs[hidden]{display:none !important}
.a2hs p{margin:.35rem 0}
.a2hs button{flex:0 0 auto;background:transparent;color:#222;border:0;box-shadow:none;width:44px;height:44px;padding:0;font-size:1.5rem;line-height:1}
.share-btn{margin-left:auto;flex:0 0 auto;display:inline-flex;align-items:center;justify-content:center;gap:.2rem;background:transparent;color:#fff;border:1px solid rgba(255,255,255,.75);border-radius:5px;font-weight:700;font-size:.72rem;line-height:1.1;padding:.12rem .4rem;min-height:0;box-shadow:none;cursor:pointer}
.share-btn svg{display:block;flex:0 0 auto;width:11px;height:11px}
.share-btn:focus-visible{outline:3px solid #fff;outline-offset:2px}
.freshness{display:flex;flex-wrap:nowrap;align-items:center;justify-content:space-between;gap:.5rem;margin:0;padding:.15rem .75rem;background:#fff;border-bottom:1px solid #e3e0d6;font-size:.8rem;line-height:1.2;color:#222}
#updated-line{font-weight:700;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.refresh-btn{flex:0 0 auto;background:#fff;color:var(--g);border:1px solid var(--g);border-radius:5px;font-weight:700;font-size:.72rem;line-height:1.1;padding:.12rem .4rem;min-height:0;box-shadow:none;cursor:pointer}
.refresh-btn:focus-visible{outline:3px solid var(--g);outline-offset:2px}
.fresh-actions{flex:0 0 auto;display:inline-flex;align-items:center;gap:.5rem}
.share-btn.share-btn-m{display:none}
@media (max-width:600px){.banner .share-btn{display:none}.share-btn.share-btn-m{display:inline-flex;margin-left:0;color:var(--g);border-color:var(--g);background:#fff}.share-btn-m:focus-visible{outline-color:var(--g)}.freshness{padding:.1rem .5rem;gap:.3rem}.fresh-actions{gap:.3rem}#updated-line{white-space:normal;overflow:visible;line-height:1.25}.fresh-actions .refresh-btn,.fresh-actions .share-btn{min-height:40px;min-width:44px;padding:.12rem .4rem}}
html.standalone .freshness{position:sticky;top:0;z-index:45}
html.standalone .refresh-btn{background:var(--g);color:#fff}
footer{max-width:980px;margin:2rem auto;padding:1rem;font-size:.8rem;color:#555;border-top:1px solid #ddd}"""
def _share_click_source():
    """The delegated .share-btn handler. Same export the confirm success page inlines."""
    path = os.path.join(ROOT, "functions", "_lib", "share-click.js")
    text = open(path, encoding="utf-8").read()
    marker = "export const SHARE_CLICK_SOURCE = `"
    start = text.index(marker) + len(marker)
    end = text.index("`;", start)
    source = text[start:end]
    if "navigator.share(payload)" not in source or 'closest(".share-btn")' not in source:
        raise SystemExit("share click handler missing from functions/_lib/share-click.js")
    return source
SHARE_JS = "<script>\n" + _share_click_source() + "\n</script>"
# The menu hangs over the freshness bar. On a home-screen shortcut that bar is
# position:sticky at z-index 45 (see html.standalone .freshness). At 40 the bar
# paints over the first state, so Victoria is missing and the menu looks clipped.
# 50 keeps every state above the bar. Safari leaves the bar in normal flow, so
# the menu already covered it there and this does not change that layout.
STATE_PICK_CSS = """<style>
.state-pick{position:relative;flex:0 0 auto;margin:0;line-height:1}
.state-pick summary{list-style:none;cursor:pointer;color:#fff;font-weight:700;font-size:.95rem;white-space:nowrap;display:inline-flex;align-items:center;justify-content:center;gap:.28rem;min-height:44px;padding:0 .45rem;border:1px solid rgba(255,255,255,.85);border-radius:6px;background:rgba(255,255,255,.14)}
.state-pick summary::-webkit-details-marker{display:none}
.state-pick summary::marker{content:""}
.state-pick summary:focus-visible{outline:3px solid #fff;outline-offset:2px}
.state-caret{display:block;width:16px;height:16px;flex:0 0 auto;transition:transform .15s ease}
.state-pick[open] .state-caret{transform:rotate(180deg)}
.state-menu{position:absolute;z-index:50;left:0;top:calc(100% + .3rem);min-width:11.5rem;margin:0;padding:.2rem 0;background:#244a2e;border-radius:8px;box-shadow:0 6px 18px rgba(0,0,0,.28)}
.state-menu a{display:block;padding:.45rem .75rem;color:#fff;font-size:.95rem;white-space:nowrap}
.state-menu a[aria-current="page"]{font-weight:700}
@media (max-width:860px){.state-pick summary{font-size:clamp(.78rem,2.4vw,.95rem)}}
@media (max-width:420px){.state-pick summary{font-size:.74rem;padding:0 .32rem;gap:.16rem}.state-menu a{font-size:.9rem}}
@media (max-width:370px){.state-pick summary{font-size:.72rem;padding:0 .26rem}nav{gap:.08rem .16rem}}
@media (max-width:480px){.soon{white-space:normal}}
</style>"""
# Leaflet panes use z-index 1000, above the sheet's 660, so zoom and clusters paint
# through the open Filters panel. Injected only while more than one state is built,
# so the Victoria-only pages stay unchanged.
FILTER_COVER_CSS = """<style>
html.filters-locked .leaflet-control-container{display:none!important}
html.filters-locked .share-btn{visibility:hidden}
.finder.filters-open{z-index:2000}
.finder.filters-open .town-search,.finder.filters-open > .filters-all{visibility:hidden}
@media (max-width:640px){
.filter-backdrop:not([hidden]){z-index:1900}
.finder.filters-open .filters{z-index:2001;left:0;right:0;width:auto;max-width:none;margin:0;border-radius:0;box-sizing:border-box}
}
</style>"""
def state_nav(national=False):
    """One state keeps the plain link. Several states share a compact menu."""
    states = statecfg.page_states()
    if len(states) < 2:
        return "".join(f'<a href="/{state["slug"]}/">{state["name"]}</a>' for state in states)
    caret = ('<svg class="state-caret" viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">'
             '<path d="M3.2 6.2 8 11l4.8-4.8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')
    if national:
        options = "".join(f'<a href="/{state["slug"]}/">{e(state.get("name") or "")}</a>' for state in states)
        return (f'<details class="state-pick"><summary aria-label="All states">All '
                f'{caret}</summary><div class="state-menu">{options}</div></details>')
    current = next((state for state in states if state.get("slug") == SLUG), states[0])
    abbrev = current.get("abbrev") or current.get("name") or ""
    options = []
    for state in states:
        current_attr = ' aria-current="page"' if state.get("slug") == current.get("slug") else ""
        options.append(f'<a href="/{state["slug"]}/"{current_attr}>{e(state.get("name") or "")}</a>')
    label = e(current.get("name") or abbrev)
    return (f'<details class="state-pick"><summary aria-label="State: {label}">{e(abbrev)} '
            f'{caret}</summary>'
            f'<div class="state-menu">{"".join(options)}</div></details>')
# Chip-in strip in the header's top row (Nev, 27 Nov 2026). Gift wording from Lex's review, section 11.3.
# It sits in space the logo already reserves, so the header does not grow.
CHIP_STRIP = ('<a class="chip-strip" href="/support/" aria-label="Free for everyone. Chip in and get a thank-you gift">'
              '<span class="cs-long">Free for everyone. <strong>Chip in</strong> and get a thank-you gift ›</span>'
              '<span class="cs-short">Free for everyone · <strong>Chip in</strong>, get a thank-you gift ›</span></a>')
# Business identity (Nev approved showing the ABN, 27 Nov 2026). Small print is Lex's section 11.3 text,
# limited to the sentences that do not mention the thank-you gift.
ABN = "35 589 319 392"
ABN_LINE = f"Camp Conditions · ABN {ABN}"
BUSINESS_SMALL_PRINT = ("Camp Conditions is a small Australian business, not a charity. Tips are voluntary and are not tax-deductible. "
                        "The site and the digest stay free whether or not you chip in.")
SMALL_PRINT_HTML = f'<p class="small-print">{BUSINESS_SMALL_PRINT}<br>{ABN_LINE}</p>'
# /support/ version B (gift). Lex's full small print, including the Supporter
# Pack sentences and "with the download" in the refund line.
SUPPORT_SMALL_PRINT = (
    "Camp Conditions is a small Australian business, not a charity. "
    "Tips are voluntary and are not tax-deductible. "
    "The site and the digest stay free whether or not you chip in. "
    "The Supporter Pack is a thank-you: a planning checklist of official links and a blank logbook. "
    "It is not live conditions and not official advice. "
    "Always check the official source before you go. "
    "If something is wrong with the download, email us and we'll help or refund you."
)
SUPPORT_SMALL_PRINT_HTML = f'<p class="small-print">{SUPPORT_SMALL_PRINT}<br>{ABN_LINE}</p>'
def banner(on_home=False, national=False, own_form=False):
    # own_form: the page carries its own #newsletter form (Queensland pages), so both digest links stay on the page with QLD ticked.
    href = "#newsletter" if (on_home or own_form) else "/#newsletter"
    nav_href = "#newsletter" if own_form else "/#newsletter"
    states = statecfg.enabled()
    multi = len(states) > 1
    nav_links = state_nav(national)
    picker_css = (STATE_PICK_CSS + FILTER_COVER_CSS) if multi else ""
    cover = (STATE.get("banner") or {}).get("covering") or ""
    coming = (STATE.get("banner") or {}).get("coming") or ""
    soon = "" if multi else f"""<p class="soon"><span>{cover}</span><span class="soon-sep"> · </span><span>{coming}</span></p>"""
    return picker_css + f"""<header><div class="banner"><div class="banner-row brand-row"><a class="brand" href="/"><img class="logo" src="/assets/brand/logo-160.png" width="160" height="160" alt="CampConditions.au logo">CampConditions.au</a>{CHIP_STRIP}<a class="digest-cta" href="{href}" aria-label="Free weekly newsletter"><svg class="digest-icon" viewBox="0 0 24 24" width="14" height="14" aria-hidden="true" focusable="false"><path fill="currentColor" d="M20 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2zm0 4-8 5L4 8V6l8 5 8-5z"/></svg><span class="digest-cta-long">Free weekly newsletter</span><span class="digest-cta-short">Free newsletter</span><span class="digest-cta-narrow">Newsletter</span><span class="digest-cta-mini">News</span></a></div><div class="banner-row"><nav>{nav_links}<a href="{nav_href}">Free digest</a><a href="/report/">Report<span class="nav-x"> conditions</span></a><a href="/closures-this-weekend/">Weekend<span class="nav-x"> closures</span></a><a href="/faq/">FAQ</a><a href="/about/">About</a><a href="/support/">Chip in</a></nav><button type="button" class="share-btn" id="share-page" aria-label="Share this page"><svg viewBox="0 0 24 24" width="11" height="11" aria-hidden="true" focusable="false"><path fill="currentColor" d="M18 16.08c-.76 0-1.44.3-1.96.77L8.91 12.7c.05-.23.09-.46.09-.7s-.04-.47-.09-.7l7.05-4.11c.54.5 1.25.81 2.04.81 1.66 0 3-1.34 3-3s-1.34-3-3-3-3 1.34-3 3c0 .24.04.47.09.7L8.04 9.81C7.5 9.31 6.79 9 6 9c-1.66 0-3 1.34-3 3s1.34 3 3 3c.79 0 1.5-.31 2.04-.81l7.12 4.16c-.05.21-.08.43-.08.65 0 1.61 1.31 2.92 2.92 2.92s2.92-1.31 2.92-2.92-1.31-2.92-2.92-2.92z"/></svg><span class="share-label">Share</span></button></div></div></header>""" + soon + SHARE_JS
ICONS = """<link rel="icon" href="/assets/brand/favicon.ico" sizes="any"><link rel="icon" type="image/png" sizes="32x32" href="/assets/brand/favicon-32.png"><link rel="apple-touch-icon" href="/assets/brand/apple-touch-icon.png"><link rel="manifest" href="/site.webmanifest">
<meta name="theme-color" content="#113521">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="CampConditions.au">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<meta property="og:image" content="https://campconditions.au/assets/brand/og-image-vic-nsw-nt-qld-sa-tas-wa.png?v=20270102"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="CampConditions.au: 5,300+ campgrounds across VIC, NSW, NT, QLD, SA, TAS and WA">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="https://campconditions.au/assets/brand/og-image-vic-nsw-nt-qld-sa-tas-wa.png?v=20270102"><meta name="twitter:image:alt" content="CampConditions.au: 5,300+ campgrounds across VIC, NSW, NT, QLD, SA, TAS and WA">"""

def ld(obj): return f'<script type="application/ld+json">{json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c")}</script>'
A2HS = """<div id="a2hs" class="a2hs" hidden><p id="a2hs-text"></p><button type="button" id="a2hs-dismiss" aria-label="Dismiss add to home screen tip">×</button></div>
<script>
(function () {
  var tip = document.getElementById("a2hs");
  if (!tip) return;
  var key = "campconditions-a2hs";
  try { if (localStorage.getItem(key) === "dismissed") return; } catch (err) { return; }
  if (window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true) return;
  var ua = navigator.userAgent || "";
  var iOS = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  var android = /Android/i.test(ua);
  var text = "";
  if (iOS) text = "On iPhone or iPad: in Safari, tap Share, then Add to Home Screen.";
  else if (android) text = "On Android: in Chrome, tap the menu \\u22ee, then Add to Home screen or Install app.";
  else return;
  document.getElementById("a2hs-text").textContent = text;
  tip.hidden = false;
  document.getElementById("a2hs-dismiss").addEventListener("click", function () {
    tip.hidden = true;
    try { localStorage.setItem(key, "dismissed"); } catch (err) {}
  });
})();
</script>"""
STANDALONE_BOOT = """<script>try{if(window.matchMedia("(display-mode: standalone)").matches||window.navigator.standalone===true)document.documentElement.classList.add("standalone")}catch(e){}</script>"""
FRESH_BAR = f'<p class="freshness" id="freshness" role="status"><span id="updated-line">Updated {STAMP_SHORT}</span><span class="fresh-actions"><button type="button" class="refresh-btn" id="refresh-data" aria-label="Refresh camp data">Refresh</button><button type="button" class="share-btn share-btn-m" id="share-page-m" aria-label="Share this page"><svg viewBox="0 0 24 24" width="11" height="11" aria-hidden="true" focusable="false"><path fill="currentColor" d="M18 16.08c-.76 0-1.44.3-1.96.77L8.91 12.7c.05-.23.09-.46.09-.7s-.04-.47-.09-.7l7.05-4.11c.54.5 1.25.81 2.04.81 1.66 0 3-1.34 3-3s-1.34-3-3-3-3 1.34-3 3c0 .24.04.47.09.7L8.04 9.81C7.5 9.31 6.79 9 6 9c-1.66 0-3 1.34-3 3s1.34 3 3 3c.79 0 1.5-.31 2.04-.81l7.12 4.16c-.05.21-.08.43-.08.65 0 1.61 1.31 2.92 2.92 2.92s2.92-1.31 2.92-2.92-1.31-2.92-2.92-2.92z"/></svg><span class="share-label">Share</span></button></span></p>'
FRESH_JS = r"""<script>
(function () {
  var meta = document.querySelector('meta[name="campconditions-built"]');
  var embedded = meta ? meta.getAttribute("content") || "" : "";
  var line = document.getElementById("updated-line");
  var button = document.getElementById("refresh-data");
  var PV = "__PV_LABEL__";
  var appliedAt = 0;
  var lastStarted = 0;
  var inflight = null;
  function timeOf(value) {
    var t = Date.parse(value || "");
    return isNaN(t) ? 0 : t;
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (ch) {
      return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[ch];
    });
  }
  function melbourneStamp(iso, short) {
    var d = new Date(iso);
    if (isNaN(d.getTime())) return "";
    try {
      var date = new Intl.DateTimeFormat("en-AU", { timeZone: "Australia/Melbourne", day: "numeric", month: "long", year: "numeric" }).format(d);
      if (short) {
        var dp = {};
        new Intl.DateTimeFormat("en-AU", { timeZone: "Australia/Melbourne", day: "numeric", month: "numeric", year: "numeric" }).formatToParts(d).forEach(function (part) { dp[part.type] = part.value; });
        date = (+dp.day) + " " + ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][+dp.month - 1] + " " + dp.year;
      }
      var time = new Intl.DateTimeFormat("en-AU", { timeZone: "Australia/Melbourne", hour: "numeric", minute: "2-digit", hour12: true }).format(d);
      time = time.replace(/\s*([ap])\.?m\.?$/i, function (_, ap) { return " " + ap.toUpperCase() + "M"; });
      var tz = "AEDT";
      new Intl.DateTimeFormat("en-AU", { timeZone: "Australia/Melbourne", timeZoneName: "short" }).formatToParts(d).forEach(function (part) {
        if (part.type === "timeZoneName" && part.value) tz = part.value;
      });
      return date + ", " + time + " " + tz;
    } catch (err) {
      return "";
    }
  }
  function badgeText(c) {
    if (c.status_label) return c.status_label;
    if (c.status === "closed") return "Closed";
    if (c.source === "osm" && c.category === "Showground") return "Call first";
    if (c.source === "osm" && c.category === PV) return "Book ahead";
    if (c.source === "osm") return "Check with operator";
    if (c.status === "check") return "Check conditions";
    return "No known issues";
  }
  function setBadge(el, c) {
    if (!el || !c || !c.status) return;
    el.className = "badge " + c.status;
    el.textContent = badgeText(c);
  }
  function pageStateSlug() {
    var match = String(location.pathname || "").match(/^\/([a-z]+)\//);
    return match ? match[1] : "";
  }
  function agencyFor(c) {
    try {
      var rec = (c && (c.closure || c.upcoming)) || {};
      var url = String(rec.source_url || "");
      if ((c && c.source === "qpws") || url.indexOf("parks.qld.gov.au") !== -1) return "QPWS";
      if ((c && c.source === "npws") || url.indexOf("nationalparks.nsw.gov.au") !== -1) return "NPWS";
      var slug = pageStateSlug();
      if (slug === "qld") return "QPWS";
      if (slug === "nsw") return "NPWS";
      if (slug === "vic") return "Parks Victoria";
      if (slug === "sa") return "Parks SA";
      if (slug === "tas") return "Parks and Wildlife Service";
      if (slug === "wa") return "Main Roads WA";
      if (slug === "nt") return "NT Parks";
      return "the agency";
    } catch (err) {
      return "the agency";
    }
  }
  function weekdayNote(quote, record, agency) {
    try {
      var text = String(quote || "");
      if (!text) return "";
      var wdName = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
      var months = {january:1,february:2,march:3,april:4,may:5,june:6,july:7,august:8,september:9,october:10,november:11,december:12,jan:1,feb:2,mar:3,apr:4,jun:6,jul:7,aug:8,sep:9,sept:9,oct:10,nov:11,dec:12};
      var monthName = ["", "January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
      var re = /\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|tues|thurs|thur|mon|tue|wed|thu|fri|sat|sun)\b\.?,?\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\s+(january|february|march|april|may|june|july|august|september|october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b(?:\s+(20\d{2}))?/gi;
      var notes = [], seen = {}, match;
      var parsed = [];
      record = record || {};
      ["start", "reopen", "end", "estimated_end"].forEach(function (key) {
        var raw = String(record[key] || "").slice(0, 10);
        var bits = /^(\d{4})-(\d{2})-(\d{2})$/.exec(raw);
        if (bits) parsed.push({ y: +bits[1], m: +bits[2], d: +bits[3] });
      });
      var yearHint = 0;
      var yearMatch = /\b(20\d{2})\b/.exec(text);
      if (yearMatch) yearHint = +yearMatch[1];
      while ((match = re.exec(text))) {
        var wdRaw = String(match[1] || "").toLowerCase();
        var quotedIndex = wdRaw.indexOf("sun") === 0 ? 0 : wdRaw.indexOf("mon") === 0 ? 1 : wdRaw.indexOf("tue") === 0 ? 2 : wdRaw.indexOf("wed") === 0 ? 3 : wdRaw.indexOf("thu") === 0 ? 4 : wdRaw.indexOf("fri") === 0 ? 5 : wdRaw.indexOf("sat") === 0 ? 6 : -1;
        var day = +match[2];
        var month = months[String(match[3] || "").toLowerCase()];
        var year = match[4] ? +match[4] : 0;
        if (quotedIndex < 0 || !month || !day) continue;
        var resolved = null;
        for (var i = 0; i < parsed.length; i++) {
          if (parsed[i].d === day && parsed[i].m === month) { resolved = parsed[i]; break; }
        }
        if (!resolved && year) resolved = { y: year, m: month, d: day };
        if (!resolved && yearHint) resolved = { y: yearHint, m: month, d: day };
        if (!resolved) continue;
        var actual = new Date(Date.UTC(resolved.y, resolved.m - 1, resolved.d)).getUTCDay();
        if (actual === quotedIndex) continue;
        var key = quotedIndex + "|" + resolved.y + "-" + resolved.m + "-" + resolved.d;
        if (seen[key]) continue;
        seen[key] = true;
        notes.push("(" + (agency || "the agency") + " says " + wdName[quotedIndex] + ", but " + resolved.d + " " + monthName[resolved.m] + " " + resolved.y + " is a " + wdName[actual] + ".)");
      }
      return notes.join(" ");
    } catch (err) {
      return "";
    }
  }
  function withWeekdayNote(quote, c, record) {
    var text = String(quote || "");
    var note = weekdayNote(text, record || (c && (c.closure || c.upcoming)) || {}, agencyFor(c));
    return note ? text + " " + note : text;
  }
  function listNote(c) {
    if (c.source === "osm") {
      if (c.status === "closed" && c.closure && c.closure.desc) return withWeekdayNote(c.closure.desc, c, c.closure);
      if (c.category === "Showground") return "Call first";
      if (c.category === PV) return "__BOOK_NOTE__";
      if (c.category === "Pub stay") return "Pub stay — check with the pub";
      return "Conditions: check with operator";
    }
    var desc = c.closure && c.closure.desc ? c.closure.desc : "";
    if (desc) return withWeekdayNote(desc, c, c.closure);
    if (c.upcoming && (c.upcoming.desc || c.upcoming.start)) return "Upcoming closure";
    if (c.nearby && c.nearby.length) return c.nearby.length + " road closures nearby";
    return "";
  }
  function melbourneDay(value) {
    var raw = String(value || "");
    if (!raw) return "";
    if (raw.indexOf("T") === -1) return raw.slice(0, 10);
    var d = new Date(raw);
    if (isNaN(d.getTime())) return raw.slice(0, 10);
    try {
      var y = "", m = "", day = "";
      new Intl.DateTimeFormat("en-CA", { timeZone: "Australia/Melbourne", year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(d).forEach(function (part) {
        if (part.type === "year") y = part.value;
        if (part.type === "month") m = part.value;
        if (part.type === "day") day = part.value;
      });
      if (y && m && day) return y + "-" + m + "-" + day;
    } catch (err) {}
    return raw.slice(0, 10);
  }
  function spokenDay(value, clock) {
    var day = melbourneDay(value);
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(day);
    if (!m) return day;
    var names = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
    var months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
    var out = names[new Date(Date.UTC(+m[1], +m[2] - 1, +m[3])).getUTCDay()] + " " + (+m[3]) + " " + months[+m[2] - 1] + " " + m[1];
    var t = /^(\d{2}):(\d{2})$/.exec(String(clock || ""));
    if (t) {
      var h = +t[1], mi = +t[2];
      out = ((h % 12) || 12) + (mi ? ":" + t[2] : "") + (h < 12 ? "am" : "pm") + " " + out;
    }
    return out;
  }
  function npwsUntil(r) {
    var days = r.closed_days || [];
    if (days.length) {
      var names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
      var span = function (list) {
        if (list.length > 2) {
          for (var s = 0; s < 7; s++) {
            var run = [], ok = true;
            for (var i = 0; i < list.length; i++) { var d = (list[0] + s + i) % 7; run.push(d); }
            var sorted = run.slice().sort(function (a, b) { return a - b; });
            for (var j = 0; j < list.length; j++) if (sorted[j] !== list[j]) ok = false;
            if (ok) return names[run[0]] + " to " + names[run[run.length - 1]];
          }
        }
        return list.map(function (d) { return names[d]; }).join(" and ");
      };
      var openDays = [0, 1, 2, 3, 4, 5, 6].filter(function (d) { return days.indexOf(d) === -1; });
      var out = " · Closed " + span(days.slice().sort(function (a, b) { return a - b; })) + " each week";
      if (openDays.length) out += ", open " + span(openDays);
      if (r.reopen) out += ", until " + spokenDay(r.reopen, r.reopen_time);
      return esc(out);
    }
    if (r.reopen) return " · " + (r.reopen_expected ? "Expected to reopen " : "Reopens ") + esc(spokenDay(r.reopen, r.reopen_time));
    if (r.estimated_end) return " · NPWS estimated end date " + esc(spokenDay(r.estimated_end));
    return "";
  }
  function closureHtml(c) {
    if (!c) return null;
    if (c.source === "osm") {
      var ov = c.closure || null;
      var upOsm = !ov && c.upcoming;
      if (upOsm && upOsm.desc && upOsm.source_url && String(upOsm.source_url).indexOf("nationalparks.nsw.gov.au") !== -1) {
        var upWhen = "";
        if (upOsm.start) upWhen += (upOsm.weekly ? " · Next closed " : " · Starts ") + esc(spokenDay(upOsm.start, upOsm.start_time));
        upWhen += npwsUntil(upOsm);
        return '<div class="warn"><strong>Upcoming closure:</strong> ' + esc(withWeekdayNote(upOsm.desc, c, upOsm)) + upWhen + ' <span class="muted">Official NPWS wording.</span> <a href="' + esc(upOsm.source_url) + '">NPWS alert</a></div>';
      }
      if (!ov || !ov.desc || !ov.source_url) return null;
      return '<div class="warn"><strong>Closed:</strong> ' + esc(withWeekdayNote(ov.desc, c, ov)) + ' <a href="' + esc(ov.source_url) + '">' + esc(ov.source_url) + "</a></div>";
    }
    if (c.source === "npws") {
      var npwsUp = !c.closure && c.upcoming;
      var npwsBlock = c.closure || c.upcoming || null;
      if (!npwsBlock || !npwsBlock.desc) return null;
      var npwsWhen = "";
      if (npwsUp && npwsBlock.start) npwsWhen += (npwsBlock.weekly ? " · Next closed " : " · Starts ") + esc(spokenDay(npwsBlock.start, npwsBlock.start_time));
      npwsWhen += npwsUntil(npwsBlock);
      var npwsLink = npwsBlock.source_url ? ' <a href="' + esc(npwsBlock.source_url) + '">NPWS alert</a>' : "";
      return '<div class="warn"><strong>' + (npwsUp ? "Upcoming closure:" : "Closed:") + "</strong> " + esc(withWeekdayNote(npwsBlock.desc, c, npwsBlock)) + npwsWhen + ' <span class="muted">Official NPWS wording.</span>' + npwsLink + "</div>";
    }
    var parts = [];
    var cl = c.closure || null;
    var up = c.upcoming || null;
    if (cl && cl.manual) {
      var src = cl.source_url ? '<a href="' + esc(cl.source_url) + '" target="_blank" rel="noopener noreferrer">' + esc(cl.source_name || cl.source_url) + "</a>" : esc(cl.source_name || "");
      parts.push('<div class="warn"><strong>Closed until ' + esc(cl.until_label) + "</strong> (source: " + src + ", checked " + esc(cl.checked) + ")</div>");
    } else if (cl) {
      var label = cl.desc || cl.reason || "Full closure";
      var reopen = cl.reopen ? " · " + (cl.reopen_expected ? "Expected to reopen " : "Reopens ") + esc(spokenDay(cl.reopen, cl.reopen_time)) : " ";
      parts.push('<div class="warn"><strong>Closed:</strong> ' + esc(withWeekdayNote(label, c, cl)) + reopen + "</div>");
      if (cl.outdated) parts.push('<div class="warn"><strong>This closure record may be outdated.</strong> The listed reopening date (' + esc(spokenDay(cl.reopen || "", cl.reopen_time)) + ') has passed. Check <a href="__COC__">__CONDITIONS_NAME__</a> or call __PHONE__ before you go.</div>');
    } else if (up) {
      var upLabel = up.desc || up.reason || "Closure";
      var when = "";
      if (up.start) when += " · Starts " + esc(spokenDay(up.start, up.start_time));
      if (up.reopen) when += " · " + (up.reopen_expected ? "Expected to reopen " : "Reopens ") + esc(spokenDay(up.reopen, up.reopen_time));
      parts.push('<div class="warn"><strong>Upcoming closure:</strong> ' + esc(withWeekdayNote(upLabel, c, up)) + when + "</div>");
    }
    var nearby = c.nearby || [];
    if (nearby.length) {
      var items = nearby.map(function (x) {
        var bit = esc(x.type || "");
        if (x.name) bit += ": " + esc(x.name);
        if (x.reason) bit += " — " + esc(x.reason);
        if (x.reopens) bit += " · reopens " + esc(x.reopens);
        return "<li>" + bit + "</li>";
      }).join("");
      parts.push("<h2>Road and track closures within 5 km</h2><ul>" + items + "</ul>");
    }
    return parts.join("") || "<p>No closure is recorded for this campground, and no " + "road or track closures were found within 5 km.</p>";
  }
  function indexFeed(feed) {
    var map = {};
    (feed.camps || []).forEach(function (c) {
      if (!c || !c.slug) return;
      map[c.slug] = {
        status: c.status,
        note: c.closure && c.closure.outdated ? "Closure record may be outdated" : "",
        source: c.source,
        category: c.category,
        closure: c.closure || null,
        upcoming: c.upcoming_closure || null,
        nearby: c.nearby_closures || [],
        region: c.region
      };
    });
    return map;
  }
  function slugFromUrl(url) {
    var match = String(url || "").match(/\/__SLUG__\/camp\/([^/]+)/);
    return match ? decodeURIComponent(match[1]) : "";
  }
  function readPoints() {
    var raw = document.getElementById("camp-map-data");
    if (!raw) return [];
    try { return JSON.parse(raw.textContent); } catch (err) { return []; }
  }
  function statusesDiffer(bySlug) {
    var points = readPoints();
    for (var i = 0; i < points.length; i++) {
      var fresh = bySlug[points[i].slug || slugFromUrl(points[i].url)];
      if (!fresh || !fresh.status) continue;
      if (fresh.status !== points[i].status) return true;
      if ((fresh.note || "") !== (points[i].note || "")) return true;
    }
    var camp = document.querySelector("[data-camp]");
    if (camp) {
      var live = bySlug[camp.getAttribute("data-camp")];
      var badge = camp.querySelector(".badge");
      if (live && badge && live.status && !badge.classList.contains(live.status)) return true;
    }
    return false;
  }
  function writePoints(bySlug) {
    var raw = document.getElementById("camp-map-data");
    if (!raw) return;
    var points = readPoints();
    points.forEach(function (p) {
      var fresh = bySlug[p.slug || slugFromUrl(p.url)];
      if (!fresh || !fresh.status) return;
      p.status = fresh.status;
      if (fresh.note) p.note = fresh.note;
      else delete p.note;
    });
    raw.textContent = JSON.stringify(points).replace(/</g, "\\u003c");
  }
  function patch(feed, bySlug) {
    var stamp = melbourneStamp(feed.generated) || feed.generated;
    if (line) line.textContent = "Updated " + (melbourneStamp(feed.generated, true) || stamp);
    var shell = document.getElementById("shell-built");
    if (shell) shell.textContent = stamp;
    var checked = document.getElementById("checked-line");
    if (checked) checked.textContent = "Checked " + stamp;
    document.querySelectorAll("[data-camp]").forEach(function (el) {
      setBadge(el.querySelector(".badge"), bySlug[el.getAttribute("data-camp")]);
    });
    document.querySelectorAll("tr[data-slug]").forEach(function (row) {
      var c = bySlug[row.getAttribute("data-slug")];
      if (!c) return;
      row.setAttribute("data-status", c.status || "");
      setBadge(row.querySelector(".camp-badge .badge"), c);
      var note = row.querySelector(".camp-note");
      if (note) note.textContent = listNote(c);
    });
    var closure = document.getElementById("camp-closure");
    var campEl = document.querySelector("[data-camp]");
    if (closure && campEl) {
      var html = closureHtml(bySlug[campEl.getAttribute("data-camp")]);
      if (html != null) closure.innerHTML = html;
    }
    var closedN = 0;
    var checkN = 0;
    var tally = {};
    (feed.camps || []).forEach(function (c) {
      if (c.status === "closed") closedN += 1;
      else if (c.status === "check") checkN += 1;
      var row = tally[c.region] || (tally[c.region] = { n: 0, closed: 0, check: 0 });
      row.n += 1;
      if (c.status === "closed") row.closed += 1;
      else if (c.status === "check") row.check += 1;
    });
    var closedEl = document.getElementById("count-closed");
    var checkEl = document.getElementById("count-check");
    if (closedEl) closedEl.textContent = closedN + " closed";
    if (checkEl) checkEl.textContent = checkN + " to check";
    document.querySelectorAll("[data-region]").forEach(function (card) {
      var row = tally[card.getAttribute("data-region")];
      var el = card.querySelector(".region-counts");
      if (!row || !el) return;
      el.textContent = row.n + " campgrounds · " + row.closed + " closed · " + row.check + " to check";
    });
    writePoints(bySlug);
    window.__campStatusPending = bySlug;
    if (window.campApplyStatus) window.campApplyStatus(bySlug);
    if (window.campApplyNoticePhase) window.campApplyNoticePhase();
    if (meta && feed.generated) meta.setAttribute("content", feed.generated);
    embedded = feed.generated || embedded;
  }
  function applyFeed(feed) {
    window.__campPatched = false;
    if (!feed || !feed.generated) return false;
    var next = timeOf(feed.generated);
    if (next && appliedAt && next < appliedAt) return false;
    var bySlug = indexFeed(feed);
    var embeddedTime = timeOf(embedded);
    var newer = !!(next && (!embeddedTime || next > embeddedTime + 999));
    var older = !!(next && embeddedTime && next + 999 < embeddedTime);
    if (older) return false;
    if (!(newer || statusesDiffer(bySlug))) return false;
    if (next) appliedAt = next;
    patch(feed, bySlug);
    window.__campPatched = true;
    return true;
  }
  function loadStatus(force) {
    var now = Date.now();
    if (!force && inflight) return inflight;
    if (!force && now - lastStarted < 2000) return inflight || Promise.resolve(window.__campFeed || null);
    lastStarted = now;
    var run = fetch("/status.json?v=" + now, {
      cache: "no-store",
      headers: { accept: "application/json", "cache-control": "no-cache", pragma: "no-cache" }
    }).then(function (res) {
      if (!res.ok) throw new Error("status");
      return res.json();
    }).then(function (feed) {
      window.__campFeed = feed;
      applyFeed(feed);
      return feed;
    }).catch(function () {
      return null;
    }).finally(function () {
      if (inflight === run) inflight = null;
    });
    inflight = run;
    return run;
  }
  loadStatus(false);
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") loadStatus(false);
  });
  window.addEventListener("pageshow", function () {
    if (document.visibilityState !== "hidden") loadStatus(false);
  });
  if (button) {
    button.addEventListener("click", function () {
      button.disabled = true;
      button.textContent = "Refreshing";
      loadStatus(true).then(function (feed) {
        button.textContent = !feed ? "Retry" : (window.__campPatched ? "Refreshed" : "Up to date");
      }).then(function () {
        setTimeout(function () {
          button.disabled = false;
          button.textContent = "Refresh";
        }, 1400);
      });
    });
  }
})();
</script>""".replace("__PV_LABEL__", PV_LABEL).replace("__BOOK_NOTE__", LABELS.get("book_ahead_note") or "").replace("__COC__", LINKS.get("conditions") or "").replace("__CONDITIONS_NAME__", LINKS.get("conditions_name") or "").replace("__PHONE__", LABELS.get("phone") or "").replace("__SLUG__", SLUG)
def link_footer_state(line, state):
    """Link the state name already in the credit line. No new words.

    Victoria's tests require the literal opening "Victoria: DataVic, Explore
    Outdoors and Parks Victoria", so that occurrence stays text and the later
    "State of Victoria" is the link.
    """
    name = state.get("name") or ""
    slug = state.get("slug") or ""
    if not name or not slug or "<a " in line[:80]:
        return line
    link = f'<a href="/{slug}/">{e(name)}</a>'
    if slug == "vic" and "State of Victoria" in line:
        return line.replace("State of Victoria", "State of " + link, 1)
    if line.startswith(name):
        return link + line[len(name):]
    if name in line:
        return line.replace(name, link, 1)
    return line
def footer_credits(shared=False):
    """One short credit line per state. The full wording stays on About."""
    if shared:
        rows = list(statecfg.enabled())
    elif STATE:
        rows = [STATE]
    else:
        rows = []
    blocks = []
    for state in rows:
        line = (state.get("copy") or {}).get("footer_short") or ""
        if line:
            blocks.append(f"<p>{link_footer_state(line, state)}</p>")
    return "\n".join(blocks)
def footer(shared=False, credits=True):
    # credits=False on pages that publish no camp data. /support/ is one of those.
    block = footer_credits(shared) if credits else ""
    return f"""<footer>{block}
<p>Site built <span id="shell-built">{STAMP}</span>. Conditions change quickly; information is provided as is without warranty. © 2026 Camp Conditions · ABN {ABN} · CampConditions.au · <a href="/about/">About</a> · <a href="/support/">Chip in</a> · <a href="/faq/">FAQ</a> · <a href="/about-the-data/">About the data</a> · <a href="/closures-this-weekend/">Closures this weekend</a> · <a href="/privacy/">Privacy</a> · <a href="/terms/">Terms</a> · <a href="/status.json">JSON feed</a> · <a href="/llms.txt">llms.txt</a></p></footer>
{A2HS}
""" + notice_phase.NOTICE_JS + f"""
{_qpws_js(FRESH_JS) if _qld_enabled() else FRESH_JS}"""
def vicemergency_url(lat, lon, name="", slug=""):
    # Verified against the respond app: ?bbox= is Leaflet toBBoxString order (west,south,east,north) and fitBounds centres the map on that box.
    base = LINKS.get("emergency") or ""
    if LINKS.get("emergency_fdr"):
        # The RFS fire danger map reads fullAddress, lat, lng and placeId together, then centres at zoom 8. Fires Near Me ignores location parameters.
        query = urllib.parse.urlencode({
            "fullAddress": name or "Camp",
            "lat": lat,
            "lng": lon,
            "placeId": slug or "camp",
        })
        return "https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans?" + query
    if LINKS.get("emergency_bbox") is False:
        return base
    pad = 0.2
    west, south, east, north = lon - pad, lat - pad, lon + pad, lat + pad
    return f"{base}?bbox={west:.5f},{south:.5f},{east:.5f},{north:.5f}"
def vicemergency_button(c):
    label = LINKS.get("emergency_button") or ""
    if not label:
        return ""
    return f'<p><a class="btn-alert" href="{e(vicemergency_url(c["lat"], c["lon"], c.get("page_name") or c.get("name") or "", c.get("slug") or ""))}">{e(label)}</a></p>'
def cdn(kind, href, integrity):
    if kind == "css":
        return f'<link rel="stylesheet" href="{href}" integrity="{integrity}" crossorigin="anonymous">'
    return f'<script src="{href}" defer integrity="{integrity}" crossorigin="anonymous"></script>'
_ASSET_HASH = {}
def asset_version(url_path):
    """Eight hex characters of the file's SHA-256. Empty when that file is not written yet."""
    rel = url_path.split("?", 1)[0].split("#", 1)[0]
    if rel in _ASSET_HASH:
        return _ASSET_HASH[rel]
    full = os.path.join(OUT, rel.lstrip("/"))
    if not rel.startswith("/") or rel.startswith("//") or not rel.lower().endswith((".js", ".css")) or not os.path.isfile(full):
        return ""
    digest = hashlib.sha256()
    with open(full, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    _ASSET_HASH[rel] = digest.hexdigest()[:8]
    return _ASSET_HASH[rel]
def versioned_url(url):
    """Append ?v=<content hash> to a site-local .js or .css URL. CDN links stay as they are."""
    base = url.split("?", 1)[0].split("#", 1)[0]
    version = asset_version(base)
    if not version:
        return url
    return f"{base}?v={version}"
_LOCAL_ASSET_ATTR = re.compile(
    r'''(<(?:script|link)\b[^>]*?\b(?:src|href)\s*=\s*)(["'])(/(?!/)[^"'?#\s]+\.(?:js|css))(?:\?[^"']*)?\2''',
    re.IGNORECASE,
)
def stamp_local_assets(html):
    """Cache-bust every site-local script and stylesheet reference in one page."""
    def repl(match):
        prefix, quote, path = match.group(1), match.group(2), match.group(3)
        return f"{prefix}{quote}{versioned_url(path)}{quote}"
    return _LOCAL_ASSET_ATTR.sub(repl, html)
LEAFLET_CSS = cdn("css", "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css", "sha384-c6Rcwz4e4CITMbu/NBmnNS8yN2sC3cUElMEMfP3vqqKFp7GOYaaBBCqmaWBjmkjb")
LEAFLET_JS = cdn("js", "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js", "sha384-NElt3Op+9NBMCYaef5HxeJmU4Xeard/Lku8ek6hoPTvYkQPh3zLIrJP7KiRocsxO")
CLUSTER_CSS = (
    cdn("css", "https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.5.3/MarkerCluster.min.css", "sha384-uIZNAcoEHVWMk8LrCSX95DJk6FQzH6zG00LQC9BykRY1UKKpkDzDhbDLYQ1Ho3mI")
    + cdn("css", "https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.5.3/MarkerCluster.Default.min.css", "sha384-NyCa0nBOjmCqS9HwLKpE7yqy2HVG6PN/cDyAAIdPijDlUH6jCfqX6ydzXFTA/L/l")
)
CLUSTER_JS = cdn("js", "https://cdnjs.cloudflare.com/ajax/libs/leaflet.markercluster/1.5.3/leaflet.markercluster.min.js", "sha384-SIh+qcEBNMda8tT+rx66aCBuWtVYMVzRABqhK4eeQh4pjDHoRdVx8nYU4LQ5eGzI")
def leaflet_head(cluster=False):
    return LEAFLET_CSS + (CLUSTER_CSS if cluster else "")
def map_script_src():
    """Victoria keeps /map.js. Each other built state has its own town search."""
    slug = STATE.get("slug") or ""
    if slug and slug != primary["slug"]:
        return versioned_url(f"/map-{slug}.js")
    return versioned_url("/map.js")
def leaflet_foot(cluster=False):
    return LEAFLET_JS + (CLUSTER_JS if cluster else "") + f'<script src="{map_script_src()}" defer></script>'
BACK_SCRIPT = '<script src="/back.js" defer></script>'
CAMP_BACK_CSS = '<style>p.camp-back[hidden]{display:none !important}p.camp-back a.back-map{display:inline-block;max-width:100%;height:auto;white-space:normal;line-height:1.3;touch-action:manipulation}</style>'
def camp_back_html():
    """Hidden until back.js sees a same-site referrer. No script: the page is unchanged."""
    return '<p class="camp-back" id="camp-back" hidden><a class="back-map" href=""></a></p>'
def camp_url(c):
    return f"/{c.get('state_slug') or SLUG}/camp/{c['slug']}/"
CAMPER_REPORTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "camper-reports.json")
def camper_reports(c):
    """Dated, unverified visitor reports for one camp, newest visit first."""
    try:
        rows = (json.load(open(CAMPER_REPORTS_FILE)).get(SLUG) or {}).get(c["slug"]) or []
    except (OSError, ValueError):
        return ""
    if not rows:
        return ""
    items = "".join(f'<li><strong>Visited {e(spoken_day(r["visited"]))}</strong> — {e(r["text"])} <span class="muted">({e(r.get("by") or "a camper")})</span></li>' for r in sorted(rows, key=lambda r: r["visited"], reverse=True))
    return f'<div class="box"><h2>Camper reports</h2><p class="muted">Sent in by visitors and not checked by the land manager. Conditions change, so check the official source before you go.</p><ul>{items}</ul></div>'

def report_href(c):
    return "/report/?" + urllib.parse.urlencode({"camp": c["slug"], "name": c.get("name") or ""})
# Same mailto body as /report/. A camp-page form only opens the email; it stores nothing.
# Checked reports are added by hand to data/camper-reports.json and then shown above the form.
VISITOR_REPORT_JS = r"""<script>
(function () {
  var form = document.querySelector("form.visitor-report");
  if (!form) return;
  function one(value, max) {
    return String(value || "").replace(/\s+/g, " ").trim().slice(0, max);
  }
  function line(label, value, max) {
    var text = one(value, max);
    return text ? label + ": " + text : label + ":";
  }
  form.addEventListener("submit", function (ev) {
    var params;
    try { params = new URLSearchParams(new FormData(form)); }
    catch (err) { return; }
    ev.preventDefault();
    var reportUrl = "/report/?" + params.toString();
    var fallback = document.getElementById("visitor-report-fallback");
    var note = document.getElementById("visitor-report-sent");
    if (fallback) fallback.href = reportUrl;
    if (note) note.hidden = false;
    var name = one(params.get("name"), 120);
    var visited = one(params.get("visited"), 40);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(visited)) visited = "";
    var state = one(params.get("state"), 12);
    var campPage = one(params.get("page"), 160);
    var who = one(params.get("by"), 40);
    var subject = name ? "Camp conditions report: " + name : "Camp conditions report";
    var lines = [
      "Camp: " + name,
      line("Date visited", visited, 40),
      line("How full", params.get("full"), 80),
      line("Road access", params.get("access"), 80),
      line("Notes", params.get("notes"), 500)
    ];
    if (who) lines.push("Name: " + who);
    if (state === "vic" || state === "nsw" || state === "qld") lines.push("State: " + state);
    if (/^\/(vic|nsw|qld)\/camp\/[a-z0-9-]+\/$/.test(campPage)) lines.push("Page: " + campPage);
    window.location.href = "mailto:campconditions@outlook.com?subject=" + encodeURIComponent(subject) + "&body=" + encodeURIComponent(lines.join("\n") + "\n");
  });
})();
</script>"""
def visitor_report_box(c):
    """Short conditions form on the camp page. Submitting opens the existing report email."""
    slug = c.get("slug") or ""
    name = c.get("name") or ""
    state = c.get("state_slug") or SLUG
    path = camp_url(c)
    return f"""<div class="box" id="visitor-report"><h2 id="visitor-report-title">Been here recently?</h2>
<p>Leave a short report for the next camper: how full, the road in, water and phone coverage. This prepares an email to <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>. You send that email yourself. After we check it, the report is shown on this page. Official sources still decide whether the camp is open or closed.</p>
<form class="visitor-report" method="get" action="/report/" aria-labelledby="visitor-report-title">
<input type="hidden" name="camp" value="{e(slug)}">
<input type="hidden" name="name" value="{e(name)}">
<input type="hidden" name="state" value="{e(state)}">
<input type="hidden" name="page" value="{e(path)}">
<div class="vr-field"><label for="vr-visited">Date visited</label><input id="vr-visited" name="visited" type="date" maxlength="10" autocomplete="off"></div>
<div class="vr-field"><label for="vr-full">How full</label><input id="vr-full" name="full" type="text" maxlength="80" autocomplete="off" placeholder="For example, 3 of 12 sites taken"></div>
<div class="vr-field"><label for="vr-access">Road access</label><input id="vr-access" name="access" type="text" maxlength="80" autocomplete="off" placeholder="For example, sealed and open"></div>
<div class="vr-field"><label for="vr-notes">Notes</label><textarea id="vr-notes" name="notes" maxlength="500" rows="3" placeholder="Water, phone coverage, fees, anything that would help"></textarea></div>
<div class="vr-field"><label for="vr-by">Your name <span class="muted">(optional, first name and initial)</span></label><input id="vr-by" name="by" type="text" maxlength="40" autocomplete="name" placeholder="Alex S."></div>
<button type="submit">Email this report</button>
</form>
<p class="muted">Or <a href="{report_href(c)}">use the report page</a>.</p>
<p class="muted" id="visitor-report-sent" hidden>If your email app did not open, <a id="visitor-report-fallback" href="{report_href(c)}">open the report page</a> with this report filled in. Send the email yourself. It is not shown here until we have checked it.</p>
{VISITOR_REPORT_JS}</div>"""
_visitor_report_box = visitor_report_box
def visitor_report_box(c):
    """WA rest areas get Lex's wording (29 Nov 2026). Every other page is unchanged."""
    html_out = _visitor_report_box(c)
    if c.get("wa_kind") != "rest_area":
        return html_out
    for old, new in (
        (">Been here recently?</h2>", ">Been to this rest area recently?</h2>"),
        ("Leave a short report for the next camper: how full, the road in, water and phone coverage.",
         "Leave a short report for the next visitor: how busy it was, the road in, water and phone coverage."),
        ("Official sources still decide whether the camp is open or closed.",
         "Official signs and sources still decide how the rest area may be used."),
        ('placeholder="For example, 3 of 12 sites taken"', 'placeholder="For example, busy, or plenty of space"'),
        ('<label for="vr-full">How full</label>', '<label for="vr-full">How busy</label>'),
    ):
        assert old in html_out, old
        html_out = html_out.replace(old, new)
    return html_out
def region_label(c):
    slug = c.get("state_slug") or SLUG
    names = region_label.cache.get(slug)
    if names is None:
        names = {key: name for key, name, _blurb in statecfg.regions(statecfg.by_slug(slug))}
        region_label.cache[slug] = names
    return names.get(c.get("region") or "", "")
region_label.cache = {}
_STATUS_CODE = {"open": "o", "check": "k", "closed": "x"}
_STATE_CODE = {"vic": "v", "nsw": "n", "qld": "q", "sa": "s", "tas": "t", "nt": "u", "wa": "w"}
def _flag_cell(c, field):
    value = c.get(field)
    if value is True: return 1
    if value is False: return 0
    return None
def map_row(c):
    """Compact map point. The page script expands it back to the fields the map uses.

    [name, lat, lon, status, slug, state, cat, type, cost, dogs, caravans, motorhomes, reg, note]
    status is o/k/x and state is v/n. Coordinates are 4 decimal places. Trailing empties are dropped.
    """
    row = [
        c["name"],
        round(float(c["lat"]), 4),
        round(float(c["lon"]), 4),
        _STATUS_CODE.get(c["status"], c["status"]),
        c["slug"],
        _STATE_CODE.get(c.get("state_slug") or SLUG, ""),
        c.get("category") or "",
        c.get("type_filter") or "",
        c.get("cost") or "",
        _flag_cell(c, "fac_dogs"),
        _flag_cell(c, "fac_caravans"),
        _flag_cell(c, "fac_motorhomes"),
    ]
    reg = ""
    if (c.get("state_slug") or SLUG) in ("nsw", "qld"):
        reg = region_label(c) or ""
    note = "Closure record may be outdated" if (c.get("closure") or {}).get("outdated") else ""
    if reg or note:
        row.append(reg)
        if note:
            row.append(note)
    else:
        while row and row[-1] is None:
            row.pop()
    # Index 14. Absent when the camp has no parks, so other states stay as they were.
    park_key = ""
    if c.get("parks"):
        import qld_conditions
        park_key = qld_conditions.park_search_key(c.get("parks"))
    if park_key:
        while len(row) < 14:
            row.append(None if len(row) < 12 else "")
        row.append(park_key)
    return row
def map_points_object(c):
    """Full-precision point for a one-camp map. Aggregate maps use map_row instead."""
    cl = c.get("closure") or {}
    pt = {"name": c["name"], "lat": c["lat"], "lon": c["lon"], "status": c["status"], "url": camp_url(c), "slug": c["slug"], "cat": c.get("category") or "", "type": c.get("type_filter") or "", "cost": c.get("cost") or ""}
    if cl.get("outdated"): pt["note"] = "Closure record may be outdated"
    if len(statecfg.enabled()) > 1:
        slug = c.get("state_slug") or SLUG
        pt["stateName"] = {"vic": "Victoria", "nsw": "New South Wales", "qld": "Queensland", "sa": "South Australia", "tas": "Tasmania", "nt": "Northern Territory", "wa": "Western Australia"}.get(slug, slug)
    if (c.get("state_slug") or SLUG) in ("nsw", "qld"):
        label = region_label(c)
        if label:
            pt["reg"] = label
    for key, field in (("dogs", "fac_dogs"), ("caravans", "fac_caravans"), ("motorhomes", "fac_motorhomes")):
        value = c.get(field)
        if value is True: pt[key] = 1
        elif value is False: pt[key] = 0
    return pt
def map_points(items, compact=False):
    if compact:
        payload = [map_row(c) for c in items]
    else:
        payload = [map_points_object(c) for c in items]
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
LEGEND = '<p class="legend"><span class="badge open">No known issues</span> <span class="badge check">Check conditions</span> <span class="badge closed">Closed</span> <span class="muted">A red pin stays red when the closure record may be outdated; the note is on the marker. Amber pins include sites where you need to check with the operator.</span></p>'
def flag_attr(c, field):
    value = c.get(field)
    if value is True: return "1"
    if value is False: return "0"
    return ""
def filters_html(items, types=None):
    costs = (("free", "Known to be free"), ("paid", "Known to be paid"))
    if types is None:
        types = ("Showground", "Council", "Rest area", LABELS.get("type_filter") or "")
    toggles = (("dogs", "Dogs OK"), ("caravans", "Known to suit caravans"), ("motorhomes", "Known to suit motorhomes"))
    cost_html = "".join(f'<label><input type="checkbox" name="cost" value="{key}"> {label}</label>' for key, label in costs)
    type_html = "".join(f'<label><input type="checkbox" name="type" value="{e(cat)}"> {e(cat)}</label>' for cat in types)
    flags = "".join(f'<label><input type="checkbox" data-flag="{key}"> {label}</label>' for key, label in toggles)
    total = f"{len(items):,}"
    def pop(key, title, body):
        return (f'<div class="filter-pop"><button type="button" class="filter-btn" id="filter-btn-{key}" aria-expanded="false" aria-haspopup="true" aria-controls="filter-panel-{key}">'
                f'<span class="filter-btn-label">{title}</span><span class="filter-caret" aria-hidden="true"> ▾</span></button>'
                f'<div id="filter-panel-{key}" class="filter-panel" role="group" aria-labelledby="filter-btn-{key}" hidden>'
                f'<p class="filter-panel-title">{title}</p>{body}</div></div>')
    cost_panel = f'<div class="filter-row">{cost_html}</div>'
    type_panel = f'<div class="filter-row">{type_html}</div>'
    fac_panel = f'<p class="filter-note">These filters only show sites where the detail is confirmed.</p><div class="filter-row">{flags}</div>'
    return f'''<button type="button" id="filter-backdrop" class="filter-backdrop" hidden aria-label="Close filters"></button><div class="finder"><div class="town-search"><label class="sr" for="town-search">Search by town or camp name</label><div class="town-row"><input id="town-search" type="search" role="combobox" placeholder="Search by town or camp name" autocomplete="off" enterkeyhint="search" aria-autocomplete="list" aria-haspopup="listbox" aria-controls="town-suggest" aria-expanded="false"><button type="button" id="town-clear" hidden>Clear</button></div><ul id="town-suggest" role="listbox" aria-label="Towns and camps" hidden></ul></div>
<button type="button" class="filter-btn filters-all" id="filters-all" aria-expanded="false" aria-controls="camp-filters"><span class="filter-btn-label">Filters</span></button>
<div class="filters" id="camp-filters"><div class="filter-sheet-top"><p class="filter-sheet-title" id="filter-sheet-title">Filters</p><button type="button" class="filter-sheet-close" id="filter-sheet-close" aria-label="Close filters">×</button></div><div class="filter-sheet-body">{pop("cost", "Cost", cost_panel)}{pop("type", "Type", type_panel)}{pop("facilities", "Facilities", fac_panel)}<div class="filter-status"><label class="hide-closed"><input type="checkbox" data-flag="hide-closed"> Hide closed</label><span class="filter-status-rule" aria-hidden="true"></span><p id="filter-count" class="filter-count" aria-live="polite">Showing {total} of {total} camps</p></div></div><div class="filter-sheet-bottom"><button type="button" class="filter-done" id="filter-done">Show {total} camps</button></div></div></div>
<div id="town-results" aria-live="polite"></div>'''
def map_points_href(key, items):
    """Write map points beside the HTML so the page itself stays small."""
    rel = f"map-points/{key}.json"
    dest = os.path.join(OUT, "map-points", f"{key}.json")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, "w", encoding="utf-8").write(map_points(items, compact=True))
    return f"/{rel}?v={MAP_V}"
def map_block(items, label, small=False, types=None, external=None):
    cls = "map map-sm" if small else "map"
    legend = "" if small else LEGEND
    tools = "" if small else filters_html(items, types)
    empty = "" if small else '<p id="filter-empty" class="filter-empty" hidden>No camps match these filters. <a href="#camp-filters" id="filter-clear">Clear filters</a></p>'
    if external and not small:
        href = e(map_points_href(external, items))
        data = f'<script type="application/json" id="camp-map-data" data-url="{href}"></script>'
    else:
        data = f'<script type="application/json" id="camp-map-data">{map_points(items)}</script>'
    return f'{tools}{empty}<div id="camp-map" class="{cls}" role="region" aria-label="{e(label)}"></div>{legend}{data}'
def directions(c):
    url = f"https://www.google.com/maps/dir/?api=1&destination={c['lat']},{c['lon']}"
    # toiletmap.gov.au centres a map only for a facility id (/123) or a saved custom map.
    # lat/lng query strings are ignored, so this opens the Toilet Map home page.
    toilets = "https://toiletmap.gov.au/"
    # traffic.vicroads.vic.gov.au does not resolve. The live VicTraffic map is
    # traffic.transport.vic.gov.au. Its app reads a disruption id query only,
    # not lat/lng or zoom, so this opens the main map.
    roads = LINKS.get("roads") or ""
    road_label = "Check Live Traffic NSW" if (LINKS.get("roads_name") or "") == "Live Traffic NSW" else ("Check QLDTraffic" if (LINKS.get("roads_name") or "") == "QLDTraffic" else "Check road closures")
    road_link = ""
    if str(roads).startswith("https://"):
        road_link = f' <a class="btn" href="{roads}" target="_blank" rel="noopener noreferrer">{road_label}</a>'
    approx = bool(c.get("approximate_location"))
    notice = '<p class="warn approximate-location">Approximate location — check with the council for the exact spot</p>' if approx else ""
    direction_label = "Directions in Google Maps (approximate location)" if approx else "Directions in Google Maps"
    return (notice + f'<p><a class="btn" href="{e(url)}">{direction_label}</a> '
            f'<a class="btn" href="{toilets}" target="_blank" rel="noopener noreferrer">Find nearby toilets</a>'
            f'{road_link}</p>'
            f'<p class="muted">{COPY.get("directions_note") or ""}</p>')
MAP_JS = r"""(function () {
  var el = document.getElementById("camp-map");
  var raw = document.getElementById("camp-map-data");
  if (!el || !raw || typeof L === "undefined") return;
  function boot(data) {
  if (!data || !data.map) return;
  function expandPoint(p) {
    if (!p || p.name) return p;
    var status = {o: "open", k: "check", x: "closed"};
    var stateSlug = {v: "vic", n: "nsw", s: "sa"};
    var stateName = {v: "Victoria", n: "New South Wales", s: "South Australia"};
    var st = p[5] || "";
    var slug = p[4] || "";
    var out = {
      name: p[0], lat: p[1], lon: p[2],
      status: status[p[3]] || p[3],
      slug: slug,
      url: st && slug ? "/" + stateSlug[st] + "/camp/" + slug + "/" : "",
      cat: p[6] || "", type: p[7] || "", cost: p[8] || ""
    };
    if (stateName[st]) out.stateName = stateName[st];
    if (p.length > 9 && (p[9] === 0 || p[9] === 1)) out.dogs = p[9];
    if (p.length > 10 && (p[10] === 0 || p[10] === 1)) out.caravans = p[10];
    if (p.length > 11 && (p[11] === 0 || p[11] === 1)) out.motorhomes = p[11];
    if (p[12]) out.reg = p[12];
    if (p[13]) out.note = p[13];
    if (p[14]) out.park = p[14];
    return out;
  }
  if (data.length && Array.isArray(data[0])) data = data.map(expandPoint);
  var labels = {open: "No known issues", check: "Check conditions", closed: "Closed"};
  var colours = {open: "#2e7d32", check: "#e08a00", closed: "#b71c1c"};
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (ch) {
      return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[ch];
    });
  }
  function icon(status) {
    return L.divIcon({
      className: "pin",
      html: '<span style="background:' + (colours[status] || "#666") + '"></span>',
      iconSize: [16, 16],
      iconAnchor: [8, 8],
      popupAnchor: [0, -8]
    });
  }
  function popup(p) {
    var html = "<strong>" + esc(p.name) + "</strong><br>" + esc(labels[p.status] || p.status);
    if (p.cat) html += "<br>" + esc(p.cat);
    if (p.note) html += '<br><span class="muted">' + esc(p.note) + "</span>";
    html += '<br><a href="' + esc(p.url) + '">Campground page</a>';
    return html;
  }
  var small = el.classList.contains("map-sm");
  var map = L.map(el, {scrollWheelZoom: false});
  el._campMap = map;
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors'
  }).addTo(map);
  var markers = data.map(function (p) {
    var title = p.name + (p.note ? " — " + p.note : "");
    return L.marker([p.lat, p.lon], {icon: icon(p.status), title: title}).bindPopup(popup(p));
  });
  function slugOf(p) {
    if (p.slug) return p.slug;
    var m = String(p.url || "").match(/\/vic\/camp\/([^/]+)/);
    return m ? m[1] : "";
  }
  function applyLiveStatus(bySlug) {
    if (!bySlug) return;
    data.forEach(function (p, i) {
      var fresh = bySlug[slugOf(p)];
      if (!fresh || !fresh.status) return;
      var note = fresh.note || "";
      if (p.status === fresh.status && (p.note || "") === note) return;
      p.status = fresh.status;
      if (note) p.note = note;
      else delete p.note;
      var marker = markers[i];
      if (!marker) return;
      marker.setIcon(icon(p.status));
      marker.setPopupContent(popup(p));
      var title = p.name + (p.note ? " — " + p.note : "");
      marker.options.title = title;
      var node = marker.getElement && marker.getElement();
      if (node) node.setAttribute("title", title);
    });
    document.querySelectorAll("#camp-list tbody tr[data-slug]").forEach(function (row) {
      var fresh = bySlug[row.getAttribute("data-slug")];
      if (fresh && fresh.status) row.setAttribute("data-status", fresh.status);
    });
    if (group) redraw(false);
  }
  window.campApplyStatus = applyLiveStatus;
  if (window.__campStatusPending) applyLiveStatus(window.__campStatusPending);
  if (small || typeof L.markerClusterGroup !== "function") {
    markers.forEach(function (m) { m.addTo(map); });
    if (markers.length === 1) map.setView([data[0].lat, data[0].lon], 13);
    else if (markers.length) map.fitBounds(L.featureGroup(markers).getBounds().pad(0.08));
    else map.setView([__MAP_LAT__, __MAP_LON__], __MAP_ZOOM__);
    return;
  }
  var group = L.markerClusterGroup(__CLUSTER__);
  map.addLayer(group);
  var picked = null;
  var towns = null;
  var townsPromise = null;
  function flag(obj, key) {
    var v = obj[key];
    if (v === undefined || v === null || v === "") return null;
    if (v === 1 || v === "1" || v === true) return 1;
    if (v === 0 || v === "0" || v === false) return 0;
    return null;
  }
  function selected(name) {
    var out = [];
    document.querySelectorAll('#camp-filters input[name="' + name + '"]:checked').forEach(function (box) { out.push(box.value); });
    return out;
  }
  function matches(obj) {
    var types = selected("type");
    if (types.length && types.indexOf(obj.type || "") === -1) return false;
    var costs = selected("cost");
    if (costs.length && costs.indexOf(obj.cost || "") === -1) return false;
    var hide = document.querySelector('#camp-filters input[data-flag="hide-closed"]');
    if (hide && hide.checked && obj.status === "closed") return false;
    var andFlags = ["dogs", "caravans", "motorhomes"];
    for (var i = 0; i < andFlags.length; i++) {
      var box = document.querySelector('#camp-filters input[data-flag="' + andFlags[i] + '"]');
      if (box && box.checked && flag(obj, andFlags[i]) !== 1) return false;
    }
    return true;
  }
  function kmBetween(lat1, lon1, lat2, lon2) {
    var r = Math.PI / 180;
    var dlat = (lat2 - lat1) * r, dlon = (lon2 - lon1) * r;
    var a = Math.sin(dlat / 2) * Math.sin(dlat / 2) + Math.cos(lat1 * r) * Math.cos(lat2 * r) * Math.sin(dlon / 2) * Math.sin(dlon / 2);
    return 6371 * 2 * Math.asin(Math.min(1, Math.sqrt(a)));
  }
  function fmtKm(d) {
    if (d < 10) return (Math.round(d * 10) / 10).toFixed(1) + " km";
    return Math.round(d) + " km";
  }
  function showNearest() {
    var results = document.getElementById("town-results");
    if (!picked || !results) return;
    var ranked = [];
    data.forEach(function (p) {
      if (!matches(p)) return;
      ranked.push({p: p, d: kmBetween(picked.lat, picked.lon, p.lat, p.lon)});
    });
    ranked.sort(function (a, b) { return a.d - b.d; });
    ranked = ranked.slice(0, 15);
    if (!ranked.length) {
      results.innerHTML = "<p>No camps match these filters near " + esc(picked.name) + ".</p>";
      return;
    }
    var html = "<h2>Nearest camps to " + esc(picked.name) + "</h2><ol class='near-list'>";
    ranked.forEach(function (row) {
      html += "<li><a href=\"" + esc(row.p.url) + "\">" + esc(row.p.name) + "</a> <span class='muted'>" + fmtKm(row.d);
      if (row.p.cat) html += " · " + esc(row.p.cat);
      html += "</span></li>";
    });
    results.innerHTML = html + "</ol>";
  }
  function formatCount(n) {
    return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }
  function setFilterLabel(btn, base, n) {
    var label = btn && btn.querySelector(".filter-btn-label");
    if (label) label.textContent = n ? base + " (" + n + ")" : base;
  }
  function refreshFilterButtons() {
    var fac = document.querySelectorAll("#filter-panel-facilities input:checked").length;
    [["filter-btn-cost", "Cost", selected("cost").length], ["filter-btn-type", "Type", selected("type").length], ["filter-btn-facilities", "Facilities", fac]].forEach(function (row) {
      setFilterLabel(document.getElementById(row[0]), row[1], row[2]);
    });
    setFilterLabel(document.getElementById("filters-all"), "Filters", document.querySelectorAll("#camp-filters input:checked").length);
  }
  function updateFilterStatus(shownCount) {
    var countEl = document.getElementById("filter-count");
    if (countEl) countEl.textContent = "Showing " + formatCount(shownCount) + " of " + formatCount(data.length) + " camps";
    var empty = document.getElementById("filter-empty");
    if (empty) empty.hidden = shownCount !== 0;
    var done = document.getElementById("filter-done");
    if (done) done.textContent = "Show " + formatCount(shownCount) + (shownCount === 1 ? " camp" : " camps");
    refreshFilterButtons();
  }
  function redraw(fit) {
__REDRAW_BODY__
  }
  function loadTowns() {
    if (towns) return Promise.resolve(towns);
    if (!townsPromise) {
      townsPromise = fetch("__TOWNS_URL__").then(function (r) { return r.json(); }).then(function (rows) {
        towns = rows;
        __AFTER_TOWNS__
      });
    }
    return townsPromise;
  }
  function fold(s) {
    return String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").replace(/\s+/g, " ").trim();
  }
__REGION_FN__
  function matchScore(name, query) {
    var n = fold(name), q = fold(query);
    if (q.length < 2 || !n) return -1;
    if (n === q) return 0;
    var qWords = q.split(" "), nWords = n.split(" "), partial = false, i, j, ok;
    for (i = 0; i < qWords.length; i++) {
      ok = false;
      for (j = 0; j < nWords.length; j++) {
        if (nWords[j].indexOf(qWords[i]) === 0) { ok = true; break; }
      }
      if (!ok && n.indexOf(qWords[i]) >= 0) { ok = true; partial = true; }
      if (!ok) return -1;
    }
    if (n.indexOf(q) === 0) return 1;
    return partial ? 3 : 2;
  }
  // Distinctive park phrases only. Whole words, so "girra" does not match
  // Girraween and Girramay stays separate. Generic words alone match nothing.
  // Keep in step with qld_conditions.PARK_GENERIC_WORDS.
  var PARK_GENERIC = {"national": 1, "park": 1, "island": 1, "islands": 1, "range": 1, "creek": 1, "mount": 1, "forest": 1};
  function parkScore(camp, query) {
    if (!camp || !camp.park) return -1;
    var q = fold(query);
    if (q.length < 2) return -1;
    var qWords = q.split(" "), generic = true, i, k, at;
    for (i = 0; i < qWords.length; i++) {
      if (!PARK_GENERIC[qWords[i]]) { generic = false; break; }
    }
    if (generic) return -1;
    var phrases = String(camp.park).split("|"), best = -1;
    for (i = 0; i < phrases.length; i++) {
      var pWords = fold(phrases[i]).split(" ");
      if (!pWords[0] || qWords.length > pWords.length) continue;
      for (at = 0; at <= pWords.length - qWords.length; at++) {
        var ok = true;
        for (k = 0; k < qWords.length; k++) {
          if (pWords[at + k] !== qWords[k]) { ok = false; break; }
        }
        if (!ok) continue;
        var score = qWords.length === pWords.length ? 1 : 2;
        if (best < 0 || score < best) best = score;
        break;
      }
    }
    return best;
  }
__NEAREST_FN__
  function byRank(a, b) {
    if (a.score !== b.score) return a.score - b.score;
    if (a.rank !== b.rank) return a.rank - b.rank;
    return a.name.localeCompare(b.name, "en");
  }
  function suggestions(q) {
    if (fold(q).length < 2) return [];
    var hits = [];
    (towns || []).forEach(function (town) {
      var score = matchScore(town.name, q);
      if (score < 0) return;
      hits.push({kind: "town", score: score, rank: town.rank || 0, name: town.name, town: town});
    });
    data.forEach(function (camp, index) {
      var score = matchScore(camp.name, q);
      var viaPark = false;
      if (score < 0) {
        score = parkScore(camp, q);
        viaPark = score >= 0;
      }
      if (score < 0) return;
      hits.push({kind: "camp", score: score, rank: 2, name: camp.name, camp: camp, index: index, viaPark: viaPark});
    });
    hits.sort(byRank);
    var top = hits.slice(0, 9);
    var only = top.length && top.every(function (hit) { return hit.kind === top[0].kind; });
    if (only && hits.some(function (hit) { return hit.kind !== top[0].kind; })) {
      hits.filter(function (hit) { return hit.kind !== top[0].kind; }).slice(0, 3).forEach(function (hit) { top.push(hit); });
      top.sort(byRank);
    }
    top = top.slice(0, 12);
    // A park name has to list every camp in that park, past the 12-row cap.
    hits.forEach(function (hit) {
      if (hit.viaPark && top.indexOf(hit) < 0) top.push(hit);
    });
    return top;
  }
  var townInput = document.getElementById("town-search");
  var suggest = document.getElementById("town-suggest");
  var clearBtn = document.getElementById("town-clear");
  var lastHits = [];
  var activeIdx = -1;
  function closeSuggest() {
    activeIdx = -1;
    if (suggest) suggest.hidden = true;
    if (townInput) {
      townInput.setAttribute("aria-expanded", "false");
      townInput.removeAttribute("aria-activedescendant");
    }
  }
  function campMeta(camp) {
    var bits = [];
    if (camp.cat) bits.push(camp.cat);
    bits.push(__REGION_BIT__);
    var near = nearestTown(camp.lat, camp.lon);
    if (near && fold(near.name) !== fold(camp.name)) bits.push("near " + near.name);
    return bits.join(" · ");
  }
  function renderSuggest(items) {
    if (!suggest) return;
    lastHits = items;
    activeIdx = -1;
    suggest.innerHTML = "";
    if (townInput) townInput.removeAttribute("aria-activedescendant");
    if (!items.length) { closeSuggest(); return; }
    items.forEach(function (hit, i) {
      var li = document.createElement("li");
      li.setAttribute("role", "presentation");
      var option = hit.kind === "camp" ? document.createElement("a") : document.createElement("button");
      if (hit.kind === "camp") option.href = hit.camp.url;
      else {
        option.type = "button";
        option.addEventListener("click", function () { choose(hit); });
      }
      option.id = "town-suggest-" + i;
      option.setAttribute("role", "option");
      option.setAttribute("aria-selected", "false");
      var tag = document.createElement("span");
      tag.className = "hit-tag " + hit.kind;
      tag.textContent = hit.kind === "camp" ? "Camp" : "Town";
      var name = document.createElement("span");
      name.className = "hit-name";
      name.textContent = hit.name;
      option.appendChild(tag);
      option.appendChild(document.createTextNode(" "));
      option.appendChild(name);
      var meta = document.createElement("span");
      meta.className = "hit-meta";
      meta.textContent = hit.kind === "camp" ? campMeta(hit.camp) : (hit.town.place || "place");
      option.appendChild(meta);
      li.appendChild(option);
      suggest.appendChild(li);
    });
    suggest.hidden = false;
    if (townInput) townInput.setAttribute("aria-expanded", "true");
  }
  function moveActive(delta) {
    var options = suggest ? suggest.querySelectorAll('[role="option"]') : [];
    if (!options.length) return;
    if (activeIdx < 0) activeIdx = delta < 0 ? options.length - 1 : 0;
    else activeIdx = (activeIdx + delta + options.length) % options.length;
    options.forEach(function (option, i) { option.setAttribute("aria-selected", i === activeIdx ? "true" : "false"); });
    if (townInput) townInput.setAttribute("aria-activedescendant", options[activeIdx].id);
    options[activeIdx].scrollIntoView({block: "nearest"});
  }
  function choose(hit) {
    if (hit.kind === "camp" && hit.camp && hit.camp.url) {
      window.location.assign(hit.camp.url);
      return;
    }
    if (townInput) townInput.value = hit.name;
    closeSuggest();
    if (clearBtn) clearBtn.hidden = false;
    picked = hit.town;
    map.stop();
    map.setView([hit.town.lat, hit.town.lon], 10);
    redraw(false);
  }
  if (townInput) {
    townInput.addEventListener("focus", function () { loadTowns(); });
    townInput.addEventListener("input", function () {
      var q = townInput.value;
      if (!q.trim()) {
        picked = null;
        var results = document.getElementById("town-results");
        if (results) results.innerHTML = "";
        closeSuggest();
        if (clearBtn) clearBtn.hidden = true;
        redraw(true);
        return;
      }
      loadTowns().then(function () { renderSuggest(suggestions(q)); });
    });
    townInput.addEventListener("keydown", function (ev) {
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        if (!lastHits.length || (suggest && suggest.hidden)) {
          loadTowns().then(function () {
            renderSuggest(suggestions(townInput.value));
            if (lastHits.length) moveActive(ev.key === "ArrowDown" ? 1 : -1);
          });
          return;
        }
        moveActive(ev.key === "ArrowDown" ? 1 : -1);
      }
      if (ev.key === "Enter") {
        ev.preventDefault();
        if (activeIdx >= 0 && lastHits[activeIdx]) { choose(lastHits[activeIdx]); return; }
        loadTowns().then(function () {
          var items = suggestions(townInput.value);
          if (items.length) choose(items[0]);
        });
      }
      if (ev.key === "Escape") closeSuggest();
    });
  }
  if (clearBtn) {
    clearBtn.addEventListener("click", function () {
      picked = null;
      if (townInput) townInput.value = "";
      if (suggest) suggest.hidden = true;
      var results = document.getElementById("town-results");
      if (results) results.innerHTML = "";
      clearBtn.hidden = true;
      redraw(true);
    });
  }
  document.querySelectorAll("#camp-filters input").forEach(function (box) {
    box.addEventListener("change", function () { redraw(false); });
  });
  var phoneQuery = window.matchMedia("(max-width: 640px)");
  function phoneLayout() { return phoneQuery.matches; }
  function revealMap() {
    var mapEl = document.getElementById("camp-map");
    if (!mapEl) return;
    var rect = mapEl.getBoundingClientRect();
    var visible = Math.min(rect.bottom, window.innerHeight) - Math.max(rect.top, 0);
    if (visible < Math.min(rect.height, window.innerHeight) * 0.45) mapEl.scrollIntoView({ block: "center" });
    var campMap = mapEl._campMap;
    if (campMap && campMap.invalidateSize) {
      campMap.invalidateSize();
      setTimeout(function () { campMap.invalidateSize(); }, 200);
    }
  }
  function closeFilterMenus(restore) {
    var finder = document.querySelector(".finder");
    var wasPhoneSheet = phoneLayout() && finder && finder.classList.contains("filters-open");
    document.querySelectorAll(".filter-pop .filter-btn").forEach(function (btn) {
      btn.setAttribute("aria-expanded", "false");
      var panel = document.getElementById(btn.getAttribute("aria-controls"));
      if (panel && !phoneLayout()) panel.hidden = true;
    });
    var allBtn = document.getElementById("filters-all");
    var backdrop = document.getElementById("filter-backdrop");
    if (finder) finder.classList.remove("filters-open");
    if (allBtn) allBtn.setAttribute("aria-expanded", "false");
    if (backdrop) backdrop.hidden = true;
    document.documentElement.classList.remove("filters-locked");
    if (wasPhoneSheet) revealMap();
    if (restore && restore.focus) restore.focus();
  }
  function openPhoneSheet() {
    var finder = document.querySelector(".finder");
    var backdrop = document.getElementById("filter-backdrop");
    if (finder) finder.classList.add("filters-open");
    if (allFilters) allFilters.setAttribute("aria-expanded", "true");
    if (backdrop) backdrop.hidden = false;
    document.documentElement.classList.add("filters-locked");
    document.querySelectorAll(".filter-panel").forEach(function (panel) { panel.hidden = false; });
  }
  function syncPhonePanels() {
    if (phoneLayout()) document.querySelectorAll(".filter-panel").forEach(function (panel) { panel.hidden = false; });
    else closeFilterMenus();
  }
  document.querySelectorAll(".filter-pop .filter-btn").forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (phoneLayout()) return;
      var willOpen = btn.getAttribute("aria-expanded") !== "true";
      closeFilterMenus();
      if (!willOpen) return;
      btn.setAttribute("aria-expanded", "true");
      var panel = document.getElementById(btn.getAttribute("aria-controls"));
      if (panel) panel.hidden = false;
    });
  });
  var allFilters = document.getElementById("filters-all");
  if (allFilters) {
    allFilters.addEventListener("click", function (ev) {
      ev.stopPropagation();
      var finder = document.querySelector(".finder");
      var willOpen = finder && !finder.classList.contains("filters-open");
      closeFilterMenus();
      if (willOpen) openPhoneSheet();
    });
  }
  function dismissPhoneSheet(ev) {
    if (ev.type === "touchend") ev.preventDefault();
    ev.stopPropagation();
    closeFilterMenus(allFilters);
  }
  ["filter-done", "filter-sheet-close", "filter-backdrop"].forEach(function (id) {
    var el = document.getElementById(id);
    if (!el) return;
    el.addEventListener("touchend", dismissPhoneSheet, { passive: false });
    el.addEventListener("click", dismissPhoneSheet);
  });
  document.addEventListener("click", function (ev) {
    if (phoneLayout()) {
      if (ev.target.closest("#camp-filters") || ev.target.closest("#filters-all") || ev.target.closest("#filter-backdrop")) return;
      closeFilterMenus();
      return;
    }
    if (ev.target.closest(".filter-btn") || ev.target.closest(".filter-panel") || ev.target.closest(".hide-closed")) return;
    closeFilterMenus();
  });
  document.addEventListener("keydown", function (ev) {
    if (ev.key !== "Escape") return;
    var open = document.querySelector(".filter-pop .filter-btn[aria-expanded='true']");
    if (open && !phoneLayout()) { closeFilterMenus(open); return; }
    if (allFilters && allFilters.getAttribute("aria-expanded") === "true") closeFilterMenus(allFilters);
  });
  if (phoneQuery.addEventListener) phoneQuery.addEventListener("change", syncPhonePanels);
  syncPhonePanels();
  var clearFilters = document.getElementById("filter-clear");
  if (clearFilters) {
    clearFilters.addEventListener("click", function (ev) {
      ev.preventDefault();
      document.querySelectorAll("#camp-filters input").forEach(function (box) { box.checked = false; });
      redraw(true);
    });
  }
  redraw(true);
  }
  var pointsUrl = raw.getAttribute("data-url");
  if (pointsUrl) {
    fetch(pointsUrl, { headers: { accept: "application/json" } }).then(function (res) {
      if (!res.ok) throw new Error("map");
      return res.json();
    }).then(boot).catch(function () {});
  } else {
    try { boot(JSON.parse(raw.textContent)); } catch (err) {}
  }
})();
"""
def external_blank(html):
    def repl(m):
        tag = m.group(0)
        if "target=" in tag: return tag
        return tag[:-1] + ' target="_blank" rel="noopener noreferrer">'
    return re.sub(r'<a\b[^>]*\bhref="https?://[^"]*"[^>]*>', repl, html)
NATIONAL_TOTAL = 0
def rounded_count(n):
    """4,806 as '4,800+'. Rounded down to the hundred."""
    return f"{(int(n) // 100) * 100:,}+"
CANONICAL_OVERRIDES = {}


def page(path, title, desc, body, extra_ld=(), head="", foot="", on_home=None):
    canon = SITE + CANONICAL_OVERRIDES.get(path, path)
    built = NOW.isoformat()
    # SEO quick win: titles over 60 characters drop only the brand suffix.
    title = seo.drop_brand_when_long(title)
    if on_home is None:
        on_home = path == "/"
    national = bool(on_home and path == "/" and len(statecfg.enabled()) > 1)
    shared = len(statecfg.enabled()) > 1 and path in {"/", "/about/", "/privacy/", "/report/", "/terms/", "/unsubscribe/", "/faq/", "/about-the-data/", "/closures-this-weekend/", "/fire-season/"}
    # /support/ is not a data page. Leave every other page's state credit line alone.
    # /trip-check/ publishes no camp data, same as /support/.
    show_credits = path not in {"/support/", "/support/thanks/", "/trip-check/"}
    og_title, og_desc = title, desc
    if path == "/":
        # Link-preview copy uses a rounded count (4,800+) so it does not go stale on
        # every build. Rounded down to the hundred, never above the real total.
        codes = _state_codes()
        og_title = f"Camp conditions and closures for {codes} | CampConditions.au"
        og_desc = f"Camp conditions and closures for {codes}."
        if NATIONAL_TOTAL >= 100:
            og_desc = f"Closures, fire danger ratings and camp conditions for {rounded_count(NATIONAL_TOTAL)} campgrounds across {codes}."
        og_title = seo.drop_brand_when_long(og_title)
    h = f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="verification" content="Awin">
<!-- Awin -->
<meta name="msvalidate.01" content="9B5113D2D0D8C52837F0DC893FCA3616" />
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{canon}">
<meta property="og:title" content="{e(og_title)}"><meta property="og:description" content="{e(og_desc)}"><meta property="og:url" content="{canon}"><meta property="og:type" content="website"><meta property="og:locale" content="en_AU">
<meta name="twitter:title" content="{e(og_title)}"><meta name="twitter:description" content="{e(og_desc)}">
{ICONS}
<meta name="campconditions-built" content="{built}">
{STANDALONE_BOOT}
<link rel="alternate" type="application/json" href="/status.json" title="Campground status feed"><style>{CSS}</style>{head}{''.join(ld(x) for x in extra_ld)}</head><body>
{banner(on_home, national, own_form=path.startswith("/qld/") and 'id="newsletter"' in body)}
{FRESH_BAR}
<main>{body}</main>{footer(shared, show_credits)}{foot}{TURNSTILE_JS if any(f in body or f in foot for f in TURNSTILE_FORMS) else ""}</body></html>"""
    h = stamp_local_assets(external_blank(_multi_state(h)))
    fp = os.path.join(OUT, path.lstrip("/"), "index.html") if path.endswith("/") else os.path.join(OUT, path.lstrip("/"))
    os.makedirs(os.path.dirname(fp), exist_ok=True); open(fp, "w", encoding="utf-8").write(h)
_MULTI_STATE = (
    ("Victoria and New South Wales", "Victoria, New South Wales and Queensland"),
    ("Victorian and New South Wales", "Victorian, New South Wales and Queensland"),
)
def _multi_state(text):
    """Site-wide coverage wording. Unchanged unless Queensland is enabled."""
    if not _qld_enabled():
        return text
    for old, new in _MULTI_STATE:
        text = text.replace(old, new)
    return text
def badge(c):
    if isinstance(c, str):
        status, text = c, {"open": "No known issues", "closed": "Closed", "check": "Check conditions"}[c]
    else:
        status = c["status"]
        if c.get("status_label"): text = c["status_label"]
        elif status == "closed": text = "Closed"
        elif c.get("source") == "osm" and c.get("category") == "Showground": text = "Call first"
        elif c.get("source") == "osm" and c.get("category") == PV_LABEL: text = "Book ahead"
        elif c.get("source") == "osm": text = "Check with operator"
        else: text = {"open": "No known issues", "closed": "Closed", "check": "Check conditions"}[status]
    attrs = "" if isinstance(c, str) else notice_phase.notice_attr(c)
    return f'<span class="badge {status}"{attrs}>{text}</span>'
def closure_div(camp, inner, class_name=""):
    """Closure block. The build-time words stay for browsers without JavaScript."""
    cls = f' class="{class_name}"' if class_name else ""
    return f'<div{cls} id="camp-closure"{notice_phase.notice_attr(camp)}>{inner}</div>'
def crumbs(items):
    """BreadcrumbList JSON-LD. Every item has a name and an absolute item URL."""
    return seo.breadcrumb_list(items, SITE)
def crumb_nav(items):
    """Visible trail for the same items. The current page is text, not a link.

    Home stays in the JSON-LD only. Camp pages already start the visible trail
    at the state, and a Home link there is rejected by the back-link checks.
    """
    visible = list(items or [])
    if len(visible) > 1 and visible[0][1] == "/" and str(visible[0][0]).strip() == "Home":
        visible = visible[1:]
    bits = []
    last = len(visible) - 1
    for i, (name, url) in enumerate(visible):
        label = e(name)
        if i == last:
            bits.append(label)
        else:
            bits.append(f'<a href="{e(url)}">{label}</a>')
    return '<p class="muted">' + " › ".join(bits) + "</p>"
def hub_jsonld(path, description, faq_items):
    """WebSite, Organization and FAQPage, matching the Victoria hub."""
    blocks = [
        {"@context": "https://schema.org", "@type": "WebSite", "name": "CampConditions.au", "url": SITE + path, "inLanguage": "en-AU", "description": description},
        {"@context": "https://schema.org", "@type": "Organization", "name": "CampConditions.au", "url": SITE + "/", "sameAs": list(ORG_SAME_AS)},
    ]
    entities = []
    for item in faq_items or []:
        question = str(item.get("q") or "").strip()
        answer = str(item.get("a") or "").strip()
        if question and answer:
            entities.append({"@type": "Question", "name": question, "acceptedAnswer": {"@type": "Answer", "text": answer}})
    if entities:
        blocks.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": entities})
    return blocks
NEWS = """<section class="box" id="newsletter"><h2>__NEWSLETTER_H2__</h2><p>Every Thursday: what's closed, which roads are shut, and what campers are reporting — region by region. We'll email a confirmation link first; you're not on the list until you click it.</p>
<form id="digest-form" class="signup" action="/api/subscribe" method="post" data-js-submit="1" data-bot-check="1"><label for="digest-email">Your email</label><div class="signup-row"><input id="digest-email" type="email" name="email" required placeholder="you@example.com" autocomplete="email"> <button type="submit">Subscribe</button></div></form>
<div id="digest-note" class="notice" role="alert" aria-live="assertive" tabindex="-1" hidden></div>
<p class="muted">We'll only use your email to send the CampConditions digest. We never sell or share it. <a href="/unsubscribe/">Unsubscribe any time</a>.</p>
<p class="muted"><strong>The digests stay free. If they’re useful, you can <a href="/support/">chip in</a>.</strong></p>
<script>
document.getElementById("digest-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const form = ev.target;
  const note = document.getElementById("digest-note");
  const button = form.querySelector("button");
  const show = (kind, message) => {
    note.hidden = false;
    note.className = "notice " + kind;
    note.textContent = message;
    note.focus();
    note.scrollIntoView({ behavior: "smooth", block: "center" });
  };
  const stateBoxes = form.querySelectorAll('input[name="states"]');
  let pickedState = false;
  stateBoxes.forEach((box) => { if (box.checked) pickedState = true; });
  if (stateBoxes.length && !pickedState) {
    show("err", "Choose at least one state so we know which digest to send.");
    return;
  }
  note.hidden = false;
  note.className = "notice";
  note.textContent = "One moment…";
  button.disabled = true;
  try {
    if (window.ccBotCheck) { try { await window.ccBotCheck(form); } catch (err) {} }
    const res = await fetch("/api/subscribe", { method: "POST", body: new FormData(form), headers: { accept: "text/plain" } });
    const text = (await res.text()).replace(/<[^>]+>/g, " ").replace(/\\s+/g, " ").trim();
    if (res.ok) {
      show("ok", "Check your email and click the confirmation link. You won't be added until you do.");
      form.reset();
      Array.from(form.elements).forEach((el) => { el.disabled = true; });
      return;
    }
    button.disabled = false;
    if (window.ccBotReset) window.ccBotReset(form);
    show("err", res.status === 503 ? "Sign-ups open soon." : (text.slice(0, 240) || "Something went wrong. Please try again."));
  } catch (err) {
    button.disabled = false;
    show("err", "Something went wrong. Please try again.");
  }
});
</script>
<script>
(function () {
  const email = document.getElementById("digest-email");
  const box = document.getElementById("newsletter");
  if (!email || !box) return;
  const openDigest = () => {
    box.scrollIntoView({ behavior: "smooth", block: "start" });
    email.focus({ preventScroll: true });
  };
  document.querySelectorAll("a.digest-cta").forEach((link) => {
    if (link.getAttribute("href") !== "#newsletter") return;
    link.addEventListener("click", (ev) => {
      ev.preventDefault();
      if (location.hash !== "#newsletter") history.pushState(null, "", "#newsletter");
      openDigest();
    });
  });
  if (location.hash === "#newsletter") openDigest();
})();
</script>
</section>"""
# Cloudflare Turnstile (free) on the three forms that send email. The site key is public.
# The secret is the TURNSTILE_SECRET_KEY Pages secret and is checked in functions/_lib/turnstile.js.
TURNSTILE_SITEKEY = os.environ.get("TURNSTILE_SITEKEY", "").strip() or "0x4AAAAAAGgnoLUlwWj-iJBg"
TURNSTILE_FORMS = ('action="/api/subscribe"', 'action="/api/unsubscribe-request"', 'action="/api/trip-check-waitlist"')
TURNSTILE_JS = """<script>
(function () {
  var KEY = "__TS_KEY__";
  var SEL = 'form[data-bot-check]';
  var loading = null;
  function load() {
    if (window.turnstile) return Promise.resolve(window.turnstile);
    if (loading) return loading;
    loading = new Promise(function (resolve, reject) {
      window.ccTurnstileLoaded = function () { resolve(window.turnstile); };
      var s = document.createElement("script");
      s.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit&onload=ccTurnstileLoaded";
      s.async = true;
      s.onerror = function () { loading = null; reject(new Error("bot check did not load")); };
      document.head.appendChild(s);
    });
    return loading;
  }
  function state(form) {
    if (form._cc) return form._cc;
    var box = document.createElement("div");
    box.className = "cc-bot-check";
    var button = form.querySelector('button[type="submit"],button:not([type])');
    if (button && button.parentNode) button.parentNode.insertBefore(box, button.nextSibling); else form.appendChild(box);
    form._cc = { box: box, id: null, token: "", waiters: [] };
    return form._cc;
  }
  function render(form) {
    var st = state(form);
    return load().then(function (ts) {
      if (st.id === null) {
        st.id = ts.render(st.box, {
          sitekey: KEY,
          appearance: "interaction-only",
          callback: function (token) { st.token = token; st.waiters.splice(0).forEach(function (fn) { fn(token); }); },
          "expired-callback": function () { st.token = ""; },
          "error-callback": function () { st.token = ""; }
        });
      }
      return ts;
    });
  }
  window.ccBotCheck = function (form) {
    var st = state(form);
    return render(form).then(function () {
      if (st.token) return st.token;
      return new Promise(function (resolve) {
        st.waiters.push(resolve);
        setTimeout(function () { resolve(st.token || ""); }, 30000);
      });
    });
  };
  window.ccBotReset = function (form) {
    var st = form && form._cc;
    if (!st || st.id === null || !window.turnstile) return;
    st.token = "";
    try { window.turnstile.reset(st.id); } catch (err) {}
  };
  document.querySelectorAll(SEL).forEach(function (form) {
    var warm = function () { render(form).catch(function () {}); };
    form.addEventListener("focusin", warm, { once: true });
    form.addEventListener("pointerdown", warm, { once: true });
    if (form.getAttribute("data-js-submit") === "1") return;
    // Plain-post forms: wait for the bot check, then submit.
    form.addEventListener("submit", function (ev) {
      if (form._ccReady) return;
      ev.preventDefault();
      var button = form.querySelector('button[type="submit"],button:not([type])');
      if (button) button.disabled = true;
      window.ccBotCheck(form).then(function () {
        form._ccReady = true;
        if (button) button.disabled = false;
        if (typeof form.requestSubmit === "function") form.requestSubmit(button || undefined); else form.submit();
      }, function () {
        if (button) button.disabled = false;
        form._ccReady = true;
        form.submit();
      });
    });
  });
})();
</script>""".replace("__TS_KEY__", TURNSTILE_SITEKEY)
INLINE_SIGNUP_JS = """<script>
(function () {
  document.querySelectorAll("form.inline-signup").forEach(function (form) {
    var note = form.parentNode.querySelector(".inline-signup-note");
    form.addEventListener("submit", async function (ev) {
      ev.preventDefault();
      var button = form.querySelector("button");
      var show = function (kind, msg) { note.hidden = false; note.className = "notice inline-signup-note " + kind; note.textContent = msg; };
      show("", "One moment\u2026");
      button.disabled = true;
      try {
        if (window.ccBotCheck) { try { await window.ccBotCheck(form); } catch (err) {} }
        var res = await fetch("/api/subscribe", { method: "POST", body: new FormData(form), headers: { accept: "text/plain" } });
        if (res.ok) {
          show("ok", "Check your email and click the confirmation link. You won't be added until you do.");
          Array.from(form.elements).forEach(function (el) { el.disabled = true; });
          return;
        }
        button.disabled = false;
        if (window.ccBotReset) window.ccBotReset(form);
        show("err", res.status === 503 ? "Sign-ups open soon." : (res.status === 403 ? "We couldn't confirm the form was sent by a person. Please try again." : "Please check that address and try again."));
      } catch (err) {
        button.disabled = false;
        show("err", "Something went wrong. Please try again.");
      }
    });
  });
})();
</script>"""

def inline_signup(kind, region_name, camp=None):
    """Growth item 1: short sign-up box under the status line. Uses the existing /api/subscribe double opt-in.
    kind: "camp", "closed" or "region". The hidden reopen_alert/source fields are ignored by the current backend;
    they are there so per-camp reopen alerts can be captured once the backend stores them.
    Foundation states stay off the form until signup is allowed.
    South Australia with no Resend segment shows a line and no form."""
    if SLUG == "sa":
        import sa_signup
        if not sa_signup.forms_allowed():
            return sa_signup.coming_soon_html()
    if SLUG == "tas":
        import tas_signup
        if not tas_signup.forms_allowed():
            return tas_signup.coming_soon_html()
    if SLUG == "nt":
        import nt_signup
        if not nt_signup.forms_allowed():
            return nt_signup.coming_soon_html()
    if SLUG == "wa":
        import wa_signup
        if not wa_signup.forms_allowed():
            return wa_signup.coming_soon_html()
    if not statecfg.signup_allowed(STATE):
        return ""
    state = STATE.get("abbrev") or STATE["name"]
    fid = "inline-signup-email"
    hidden = f'<input type="hidden" name="states" value="{e(SLUG)}"><input type="hidden" name="choose_states" value="1"><input type="hidden" name="source" value="{e(kind)}">'
    if kind == "closed":
        hidden += f'<input type="hidden" name="reopen_alert" value="{e(camp["slug"])}">'
        head = f'<strong>{e(camp["name"])} is closed right now.</strong> Want to know when it reopens?'
        sub = f"Reopenings are listed in the free {e(state)} closures email each Thursday."
        btn = "Tell me"
    elif kind == "camp":
        head = f'<strong>Heading to {e(camp["name"])}?</strong>'
        sub = f"Get the weekend closures for {e(region_name)} free each Thursday."
        btn = "Sign me up"
    elif kind == "town":
        # Same state digest as the region box. The email is not limited to this town.
        head = f'<strong>Camping near {e(region_name)}?</strong>'
        sub = f"Get the weekend closures for {e(STATE['name'])} free each Thursday."
        btn = "Sign me up"
    else:
        head = f'<strong>Camping in {e(region_name)}?</strong>'
        sub = e(statecfg.weekend_closures_line(region_name, STATE.get("name") or ""))
        btn = "Sign me up"
    return (f'<section class="inline-signup-box {e(kind)}" aria-label="Email sign-up"><p>{head} {sub}</p>'
            f'<form class="signup inline-signup" action="/api/subscribe" method="post" data-js-submit="1" data-bot-check="1">{hidden}'
            f'<label for="{fid}" class="sr-only">Your email</label><div class="signup-row"><input id="{fid}" type="email" name="email" required placeholder="you@example.com" autocomplete="email"> <button type="submit">{btn}</button></div></form>'
            '<div class="notice inline-signup-note" role="status" aria-live="polite" hidden></div>'
            '<p class="muted inline-signup-small">Free. We email a confirmation link first. <a href="/unsubscribe/">Unsubscribe any time</a>.</p>'
            f'</section>{INLINE_SIGNUP_JS}')
def news_section(heading=None, preselect=None):
    """Pre-tick the state being browsed. An empty preselect leaves every box clear."""
    title = (COPY.get("newsletter_h2") or "") if heading is None else heading
    html_form = NEWS.replace("__NEWSLETTER_H2__", title)
    if len(statecfg.enabled()) < 2:
        return html_form
    if preselect is None:
        preselect = SLUG
    offered = statecfg.signup_states()
    if preselect and preselect not in {state["slug"] for state in offered}:
        return ""
    field = statecfg.signup_fieldset(offered, preselect or "")
    return html_form.replace('<label for="digest-email">Your email</label>', field + '<label for="digest-email">Your email</label>', 1)

shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
if TAS_ALERT_RESULT is not None:
    import tas_alerts
    _tas_alert_dir = os.path.join(OUT, "digest", "tas")
    os.makedirs(_tas_alert_dir, exist_ok=True)
    with open(os.path.join(_tas_alert_dir, "alerts.json"), "w", encoding="utf-8") as _tas_alert_file:
        json.dump(tas_alerts.digest_document(TAS_ALERT_RESULT), _tas_alert_file, ensure_ascii=False, indent=2)
        _tas_alert_file.write("\n")
primary = next(state for state in statecfg.enabled() if state.get("enabled"))
bind(primary)
VIC_NEAREST_FN = """  function nearestTown(lat, lon) {
    if (!towns || !towns.length) return null;
    var best = null, bestD = Infinity, i, d;
    for (i = 0; i < towns.length; i++) {
      d = kmBetween(lat, lon, towns[i].lat, towns[i].lon);
      if (d < bestD) { bestD = d; best = towns[i]; }
    }
    return best;
  }"""
NSW_NEAREST_FN = """  var places = null;
  function nearestTown(lat, lon) {
    var rows = (places && places.length) ? places : (towns || []);
    if (!rows.length) return null;
    var bestTown = null, bestTownD = Infinity, best = null, bestD = Infinity, i, d, row;
    for (i = 0; i < rows.length; i++) {
      row = rows[i];
      d = kmBetween(lat, lon, row.lat, row.lon);
      if (d < bestD) { bestD = d; best = row; }
      if ((row.place === "city" || row.place === "town") && d < bestTownD) { bestTownD = d; bestTown = row; }
    }
    if (bestTown && bestTownD <= 40) return bestTown;
    return best;
  }"""
NSW_AFTER_TOWNS = """return fetch("__PLACES_URL__").then(function (r) { return r.json(); }).then(function (labelRows) {
          places = labelRows;
          return towns;
        }, function () { return towns; });"""
REDRAW_BODY = """    group.clearLayers();
    var shownCount = 0;
    data.forEach(function (p, i) {
      if (!matches(p)) return;
      group.addLayer(markers[i]);
      shownCount += 1;
    });
    document.querySelectorAll("#camp-list tbody tr[data-url]").forEach(function (row) {
      row.hidden = !matches(row.dataset);
    });
    updateFilterStatus(shownCount);
    if (picked) showNearest();
    else if (fit && shownCount) {
      try { map.fitBounds(group.getBounds().pad(0.08)); } catch (err) {}
    } else if (!shownCount) map.setView([__MAP_LAT__, __MAP_LON__], __MAP_ZOOM__);"""
HOME_REDRAW_BODY = """    group.clearLayers();
    var shown = [];
    var shownCount = 0;
    data.forEach(function (p, i) {
      if (!matches(p)) return;
      shown.push(markers[i]);
      shownCount += 1;
    });
    document.querySelectorAll("#camp-list tbody tr[data-url]").forEach(function (row) {
      row.hidden = !matches(row.dataset);
    });
    updateFilterStatus(shownCount);
    if (picked) showNearest();
    if (!shownCount) {
      map.setView([__MAP_LAT__, __MAP_LON__], __MAP_ZOOM__);
      return;
    }
    if (fit && !picked) {
      try {
        // All view. Snap to quarters of a zoom so Australia fills the frame
        // instead of dropping a whole level and showing Indonesia, PNG and NZ.
        // Use the camp markers when that box zooms in further than the country,
        // and the country box when a far point would zoom the map back out.
        var australia = L.latLngBounds([[-44, 112.5], [-10, 154]]);
        var markerBox = L.latLngBounds(shown.map(function (marker) { return marker.getLatLng(); }));
        var inset = L.point(4, 4);
        var useMarkers = map.getBoundsZoom(markerBox, false, inset) > map.getBoundsZoom(australia, false, inset);
        map.fitBounds(useMarkers ? markerBox : australia, {padding: [2, 2], animate: false});
      } catch (err) {}
    }
    group.addLayers(shown);"""
def render_map_js(cluster="{showCoverageOnHover: false, maxClusterRadius: 42}", region_bit="regionName(camp.lat, camp.lon)", redraw_body=None, after=None, towns_url=None, lat=None, lon=None, zoom=None, nearest=None):
    fallback = STATE.get("map") or {}
    if lat is None: lat = fallback.get("fallback_lat")
    if lon is None: lon = fallback.get("fallback_lon")
    if zoom is None: zoom = fallback.get("fallback_zoom")
    lat = lat if isinstance(lat, (int, float)) else -32.0
    lon = lon if isinstance(lon, (int, float)) else 135.5
    zoom = zoom if isinstance(zoom, (int, float)) else 5
    if towns_url is None: towns_url = statecfg.public_file(STATE, "towns")
    if redraw_body is None: redraw_body = REDRAW_BODY
    if after is None or nearest is None:
        places_url = statecfg.public_file(STATE, "places")
        if places_url:
            nearest, after = NSW_NEAREST_FN, NSW_AFTER_TOWNS.replace("__PLACES_URL__", places_url)
        else:
            nearest, after = VIC_NEAREST_FN, "return rows;"
    js = (MAP_JS
        .replace("__REDRAW_BODY__", redraw_body)
        .replace("__TOWNS_URL__", towns_url)
        .replace("__REGION_FN__", statecfg.js_region_function(STATE))
        .replace("__MAP_LAT__", str(lat))
        .replace("__MAP_LON__", str(lon))
        .replace("__MAP_ZOOM__", str(zoom))
        .replace("__AFTER_TOWNS__", after)
        .replace("__NEAREST_FN__", nearest)
        .replace("__CLUSTER__", cluster)
        .replace("__REGION_BIT__", region_bit))
    js = _qpws_js(js) if _qld_enabled() else js
    if _tas_enabled() or (STATE or {}).get("slug") == "tas":
        js = js.replace(
            'var stateSlug = {v: "vic", n: "nsw", q: "qld", s: "sa"};',
            'var stateSlug = {v: "vic", n: "nsw", q: "qld", s: "sa", t: "tas"};',
        ).replace(
            'var stateSlug = {v: "vic", n: "nsw", s: "sa"};',
            'var stateSlug = {v: "vic", n: "nsw", s: "sa", t: "tas"};',
        ).replace(
            'var stateName = {v: "Victoria", n: "New South Wales", q: "Queensland", s: "South Australia"};',
            'var stateName = {v: "Victoria", n: "New South Wales", q: "Queensland", s: "South Australia", t: "Tasmania"};',
        ).replace(
            'var stateName = {v: "Victoria", n: "New South Wales", s: "South Australia"};',
            'var stateName = {v: "Victoria", n: "New South Wales", s: "South Australia", t: "Tasmania"};',
        )
    # The compact map points carry a one-letter state code (u = NT, w = WA). Every map script that can
    # show those points needs the code, or a pin from that state links to /undefined/ and has no state name.
    live = {state["slug"] for state in statecfg.enabled()} | {(STATE or {}).get("slug")}
    for slug, code, label in (("nt", "u", "Northern Territory"), ("wa", "w", "Western Australia")):
        if slug not in live:
            continue
        js = re.sub(r"var stateSlug = \{([^}]*)\};", lambda m, s=slug, c=code: m.group(0) if f'{c}: "{s}"' in m.group(1) else 'var stateSlug = {%s, %s: "%s"};' % (m.group(1), c, s), js)
        js = re.sub(r"var stateName = \{([^}]*)\};", lambda m, l=label, c=code: m.group(0) if f'{c}: "{l}"' in m.group(1) else 'var stateName = {%s, %s: "%s"};' % (m.group(1), c, l), js)
    return js
def _qld_enabled():
    return any(state["slug"] == "qld" for state in statecfg.enabled())
def _signup_open(slug):
    try:
        return statecfg.signup_allowed(statecfg.by_slug(slug))
    except KeyError:
        return False
def _nt_enabled():
    return any(state["slug"] == "nt" for state in statecfg.enabled())
def _wa_enabled():
    return any(state["slug"] == "wa" for state in statecfg.enabled())
def _sa_enabled():
    return any(state["slug"] == "sa" for state in statecfg.enabled())
def _tas_enabled():
    return any(state["slug"] == "tas" for state in statecfg.enabled()) or (STATE or {}).get("slug") == "tas"
def _state_codes():
    """VIC, NSW, QLD and SA from the states this build actually emits."""
    abbrevs = [state.get("abbrev") or state.get("name") or "" for state in statecfg.enabled()]
    if len(abbrevs) <= 1:
        return "".join(abbrevs)
    if len(abbrevs) == 2:
        return " and ".join(abbrevs)
    return ", ".join(abbrevs[:-1]) + " and " + abbrevs[-1]
def _browse_links():
    links = [f'<a href="/{state["slug"]}/">{e(state["name"])}</a>' for state in statecfg.enabled()]
    if not links:
        return ""
    if len(links) == 1:
        body = links[0]
    elif len(links) == 2:
        body = " or ".join(links)
    else:
        body = ", ".join(links[:-1]) + " or " + links[-1]
    return f"<p>Browse {body}.</p>"
def linked_state_list():
    """The enabled state names, in the same order, each linked to its hub."""
    links = [f'<a href="/{state["slug"]}/">{e(state["name"])}</a>' for state in statecfg.enabled()]
    if len(links) <= 1:
        return "".join(links)
    if len(links) == 2:
        return " and ".join(links)
    return ", ".join(links[:-1]) + " and " + links[-1]
def weekend_line(current_slug=""):
    """Existing one-line link. Other states use the nav abbreviations so the line does not wrap."""
    bits = ['<a href="/closures-this-weekend/">Planning this weekend?</a>']
    for state in statecfg.enabled():
        if state.get("slug") == current_slug:
            continue
        label = state.get("abbrev") or state.get("name") or ""
        bits.append(f'<a href="/{state["slug"]}/" title="{e(state.get("name") or label)}">{e(label)}</a>')
    return '<p class="muted hub-links">' + " · ".join(bits) + "</p>"
def plain_fragment(fragment):
    """Visible text of an HTML fragment, with tags removed."""
    text = re.sub(r"<[^>]+>", "", str(fragment or ""))
    return re.sub(r"\s+", " ", html.unescape(text)).strip()
def about_title(plain):
    """First clause of the About lead, for the document title only.

    Other pages end with " | CampConditions.au". This clause already starts
    with that name, so the suffix is left off.
    """
    text = plain_fragment(plain)
    for marker in (", with the rest of Australia coming soon", ", built for"):
        if marker in text:
            return text.split(marker, 1)[0]
    return text
def link_plain_state_names(fragment):
    """Link state names that are already written. Markup is left as it is."""
    parts = re.split(r"(<[^>]+>)", str(fragment or ""))
    states = sorted(statecfg.enabled(), key=lambda state: len(state.get("name") or ""), reverse=True)
    out = []
    for part in parts:
        if part.startswith("<"):
            out.append(part)
            continue
        for state in states:
            name = state.get("name") or ""
            slug = state.get("slug") or ""
            if name and slug and name in part:
                part = part.replace(name, f'<a href="/{slug}/">{e(name)}</a>', 1)
        out.append(part)
    return "".join(out)
_QPWS_JS = (
    ('if (upOsm && upOsm.desc && upOsm.source_url && String(upOsm.source_url).indexOf("nationalparks.nsw.gov.au") !== -1) {',
     'var osmAg = String((upOsm && upOsm.source_url) || "").indexOf("parks.qld.gov.au") !== -1 ? "QPWS" : "NPWS";\n'
     '      if (upOsm && upOsm.desc && upOsm.source_url && (String(upOsm.source_url).indexOf("nationalparks.nsw.gov.au") !== -1 || osmAg === "QPWS")) {'),
    ("' <span class=\"muted\">Official NPWS wording.</span> <a href=\"' + esc(upOsm.source_url) + '\">NPWS alert</a></div>';",
     "' <span class=\"muted\">Official ' + osmAg + ' wording.</span> <a href=\"' + esc(upOsm.source_url) + '\">' + osmAg + ' alert</a></div>';"),
    ('if (c.source === "npws") {',
     'if (c.source === "npws" || c.source === "qpws") {\n      var ag = c.source === "qpws" ? "QPWS" : "NPWS";'),
    ("'\">NPWS alert</a>' : \"\";", "'\">' + ag + ' alert</a>' : \"\";"),
    ("' <span class=\"muted\">Official NPWS wording.</span>' + npwsLink", "' <span class=\"muted\">Official ' + ag + ' wording.</span>' + npwsLink"),
    ('var stateSlug = {v: "vic", n: "nsw", s: "sa"};', 'var stateSlug = {v: "vic", n: "nsw", q: "qld", s: "sa"};'),
    ('var stateName = {v: "Victoria", n: "New South Wales", s: "South Australia"};', 'var stateName = {v: "Victoria", n: "New South Wales", q: "Queensland", s: "South Australia"};'),
)
def _qpws_js(js):
    """Closure popups name QPWS for Queensland camps. Only used when Queensland is built, so the Victorian and NSW scripts are unchanged."""
    for old, new in _QPWS_JS:
        if old in js:
            js = js.replace(old, new)
    return js
def home_town_after():
    """Victoria's town file is fetched first. Other states are appended and tagged."""
    urls, tags = [], []
    for state in statecfg.enabled():
        if state["slug"] == primary["slug"]:
            continue
        url = statecfg.public_file(state, "towns")
        if not url:
            continue
        urls.append(url)
        tags.append(state.get("abbrev") or state["name"])
    fetches = ", ".join(
        'fetch("%s").then(function (r) { return r.json(); }, function () { return []; })' % url
        for url in urls
    )
    return (
        "var tags = %s;\n"
        "        return Promise.all([%s]).then(function (lists) {\n"
        "          lists.forEach(function (list, i) {\n"
        "            (list || []).forEach(function (town) {\n"
        "              var copy = {}, key;\n"
        "              for (key in town) if (Object.prototype.hasOwnProperty.call(town, key)) copy[key] = town[key];\n"
        "              if (tags[i]) copy.place = copy.place ? (copy.place + \" \\u00b7 \" + tags[i]) : tags[i];\n"
        "              rows.push(copy);\n"
        "            });\n"
        "          });\n"
        "          towns = rows;\n"
        "          return rows;\n"
        "        });" % (json.dumps(tags, ensure_ascii=False), fetches)
    )
def write_map_js(state):
    bind(state)
    name = "map.js" if state["slug"] == primary["slug"] else f"map-{state['slug']}.js"
    bit = "camp.reg || regionName(camp.lat, camp.lon)" if state["slug"] in ("nsw", "qld") else "regionName(camp.lat, camp.lon)"
    open(os.path.join(OUT, name), "w", encoding="utf-8").write(render_map_js(region_bit=bit))
def write_home_map_js():
    """One map script for the national page. /map.js stays the Victorian search."""
    bind(primary)
    script = render_map_js(
        cluster="{showCoverageOnHover: false, maxClusterRadius: 42, chunkedLoading: true, chunkInterval: 40, chunkDelay: 16}",
        region_bit="camp.stateName || regionName(camp.lat, camp.lon)",
        redraw_body=HOME_REDRAW_BODY,
        after=home_town_after(),
        towns_url=statecfg.public_file(primary, "towns"),
        lat=-35.2,
        lon=146.2,
        zoom=5,
        nearest=VIC_NEAREST_FN,
    )
    # State maps keep the default whole-number zoom. The national map uses
    # quarter steps so fitBounds can sit on Australia instead of one level out.
    script = script.replace(
        "var map = L.map(el, {scrollWheelZoom: false});",
        "var map = L.map(el, {scrollWheelZoom: false, zoomSnap: 0.25});",
        1,
    )
    open(os.path.join(OUT, "map-home.js"), "w", encoding="utf-8").write(script)
write_map_js(primary)
for state in statecfg.page_states():
    if state["slug"] != primary["slug"]:
        write_map_js(state)
bind(primary)
shutil.copytree(os.path.join(ROOT, "assets", "brand"), os.path.join(OUT, "assets", "brand"))
shutil.copyfile(os.path.join(ROOT, "assets", "brand", "site.webmanifest"), os.path.join(OUT, "site.webmanifest"))
# The Summer Camp Check Kit PDF is a committed static asset. This build copies
# it; it does not run Chromium.
os.makedirs(os.path.join(OUT, "summer"), exist_ok=True)
_summer_html = open(os.path.join(ROOT, "assets", "summer", "index.html"), encoding="utf-8").read()
if all(_signup_open(slug) for slug in ("sa", "tas", "wa", "nt")):
    _summer_html = _summer_html.replace(
        "(The email covers VIC, NSW and QLD for now.)",
        "(The email covers VIC, NSW, NT, QLD, SA, TAS and WA.)",
    )
elif _signup_open("sa") and _signup_open("tas"):
    _summer_html = _summer_html.replace(
        "(The email covers VIC, NSW and QLD for now.)",
        "(The email covers VIC, NSW, QLD, SA and TAS.)",
    )
open(os.path.join(OUT, "summer", "index.html"), "w", encoding="utf-8").write(_summer_html)
shutil.copyfile(os.path.join(ROOT, "assets", "summer-camp-check-kit.pdf"), os.path.join(OUT, "summer-camp-check-kit.pdf"))
by_reg = {k: [c for c in camps if c["region"] == k] for k in REGIONS}
n_closed = sum(c["status"] == "closed" for c in camps); n_check = sum(c["status"] == "check" for c in camps)

def list_note(c):
    if c.get("source") == "nt":
        return c.get("status_label") or ""
    if c.get("source") == "tas":
        return quoted_text(c.get("tas_list_note") or "", c, c.get("closure") or c.get("upcoming_closure"), "Parks and Wildlife Service")
    if c.get("source") == "wa":
        import wa_inventory
        return wa_inventory.list_note(c)
    if c.get("source") == "osm":
        if c.get("status") == "closed" and (c.get("closure") or {}).get("desc"):
            return quoted_text(c["closure"]["desc"], c, c.get("closure"))
        if c.get("alerts"):
            return quoted_text(c["alerts"][0].get("heading") or "", c, c.get("closure") or c.get("upcoming_closure"))
        if c.get("category") == "Showground": return "Call first"
        if c.get("category") == PV_LABEL: return LABELS.get("book_ahead_note") or ""
        if c.get("category") == "Pub stay": return "Pub stay — check with the pub"
        return "Conditions: check with operator"
    desc = (c.get("closure") or {}).get("desc") or ""
    if desc: return quoted_text(desc, c, c.get("closure"))
    upcoming = c.get("upcoming_closure") or {}
    if upcoming.get("desc") or upcoming.get("start"):
        return "Upcoming closure"
    if c.get("alerts"):
        return quoted_text(c["alerts"][0].get("heading") or "", c, c.get("upcoming_closure"))
    if c["nearby_closures"]: return f"{len(c['nearby_closures'])} road closures nearby"
    return ""
FIRE_HEAD = '<h2 class="fire-head" style="font-size:.95rem;line-height:1.25;margin:.45rem 0 0">Fire Ratings</h2>'
_UNMAPPED_LAYER = {"CFA": "CFA fire district", "NSW RFS": "NSW fire weather area", "QFD": "Queensland fire weather district", "CFS": "CFS fire ban district"}
def unmapped_fire_line(c):
    """Feed and boundaries loaded, but no official district within the fallback distance
    (offshore islands). Says "No fire district mapped", never "No Rating": that is the
    official AFDRS rating name for a low-danger day."""
    info = c.get("fire_unmapped") or {}
    if not info.get("label"):
        return ""
    layer = _UNMAPPED_LAYER.get(info.get("authority") or "", "official fire district")
    sentence = (f"{info['label']}. This camp is outside every official {layer} boundary (often an offshore island), "
                "so no district rating is shown here. Check the official rating before you go.")
    bits = [FIRE_HEAD, f'<p class="muted fire-line fire-unmapped" style="margin:.05rem 0 .55rem">{e(sentence)}</p>']
    page_url, label = str(info.get("page_url") or ""), str(info.get("button") or "")
    if page_url.startswith("https://") and label:
        bits.append(f'<p><a class="btn-alert" href="{e(page_url)}">{e(label)}</a></p>')
    return "".join(bits)
def fire_line(c):
    """One sentence for the camp's fire weather district. Absent unless the feed matched a polygon
    or the nearest-district fallback applied (nsw_conditions.FIRE_FALLBACK_KM).
    A state with no district map keeps the link and does not invent a rating."""
    if (c.get("state_slug") or SLUG) == "tas":
        import tas_fire
        return tas_fire.html_line(c)
    if (c.get("state_slug") or SLUG) == "nt":
        import nt_fire
        return nt_fire.html_line(c)
    if c.get("sa_fire_mode") == "linkout" or (c.get("fire") or {}).get("authority") == "sa_cfs":
        import sa_fire
        return sa_fire.html_line(c)
    if c.get("fire_unmapped") and not c.get("fire"):
        return unmapped_fire_line(c)
    link = c.get("fire_link") or {}
    if link.get("label") and not link.get("rating") and str(link.get("url") or "").startswith("https://"):
        bits = [FIRE_HEAD, f'<p class="muted fire-line fire-unknown" style="margin:.05rem 0 .55rem">{e(link["label"])}</p>']
        bits.append(f'<p><a class="btn-alert" href="{e(link["url"])}">{e(link.get("button") or "Official fire danger")}</a></p>')
        return "".join(bits)
    fire = c.get("fire") or {}
    district, today, ban = fire.get("district") or "", fire.get("today") or "", fire.get("ban_today") or ""
    url = fire.get("source_url") or ""
    note = fire.get("ban_note") or ""
    if note:
        # Queensland: BoM ratings, and no fire ban feed. The afternoon issue starts tomorrow.
        if not district or not (today or fire.get("tomorrow")) or not str(url).startswith("https://"):
            return ""
        days = [f"{today} today"] if today else []
        if fire.get("tomorrow"):
            days.append(f"{fire['tomorrow']} tomorrow")
        sentence = f"{district}: " + ", ".join(days) + f" (Bureau of Meteorology). {note}."
    elif not district or not today or not ban or not str(url).startswith("https://"):
        return ""
    else:
        sentence = f"{district}: {today} today"
        if fire.get("tomorrow"):
            sentence += f", {fire['tomorrow']} tomorrow"
        sentence += f". Total fire ban: {ban}."
    if fire.get("issued"):
        sentence += f" Issued {fire['issued']}."
    if fire.get("fetched"):
        sentence += f" Fetched {fire['fetched']}."
    if "fallback_km" in fire:
        import nsw_conditions
        sentence += " " + nsw_conditions.fallback_note(fire["fallback_km"])
    bits = [FIRE_HEAD, f'<p class="muted fire-line" style="margin:.05rem 0 .55rem">{e(sentence)}</p>']
    page_url = str(fire.get("page_url") or "")
    label = str(fire.get("button") or "")
    if page_url.startswith("https://") and label:
        bits.append(f'<p><a class="btn-alert" href="{e(page_url)}">{e(label)}</a></p>')
    return "".join(bits)
def spoken_day(day, clock=None):
    """'2026-11-07' and '10:00' as '10am Saturday 7 November 2026'. The day alone without a clock."""
    try:
        when = dt.date.fromisoformat(str(day or "")[:10])
    except ValueError:
        return str(day or "")[:10]
    out = f"{when:%A} {when.day} {when:%B %Y}"
    match = re.fullmatch(r"(\d{2}):(\d{2})", str(clock or ""))
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
        out = f"{(hour % 12) or 12}{':%02d' % minute if minute else ''}{'am' if hour < 12 else 'pm'} " + out
    return out
def reopen_label(record):
    """'Reopens Thursday 1 April 2027', or 'Expected to reopen …' when the notice is not firm."""
    record = record or {}
    if not record.get("reopen"):
        return ""
    spoken = spoken_day(record["reopen"], record.get("reopen_time"))
    if record.get("reopen_expected"):
        return "Expected to reopen " + spoken
    return "Reopens " + spoken
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
def weekly_span(days):
    """'Friday to Sunday' for a run of weekdays, else a plain list."""
    days = sorted(days)
    if not days: return ""
    for shift in range(7):
        run = [(days[0] + shift + i) % 7 for i in range(len(days))]
        if sorted(run) == days and len(days) > 2:
            return f"{WEEKDAYS[run[0]]} to {WEEKDAYS[run[-1]]}"
    return " and ".join(WEEKDAYS[d] for d in days)
def weekly_when(record):
    """'Closed Monday to Thursday, open Friday to Sunday, until ...' for a weekly NPWS closure."""
    days = record.get("closed_days") or []
    if not days: return ""
    open_days = [d for d in range(7) if d not in days]
    out = f"Closed {weekly_span(days)} each week"
    if open_days:
        out += f", open {weekly_span(open_days)}"
    if record.get("reopen"):
        out += ", until " + spoken_day(record["reopen"], record.get("reopen_time"))
    return out
def official_npws_closure(desc, url, published, start=None, reopen=None, upcoming=False, start_time=None, reopen_time=None, record=None, agency="NPWS"):
    """Quoted NPWS alert text. A future start is an upcoming notice, not Closed.
    Dates are spoken with the clock NPWS printed, so a 2pm start reads 2pm.
    A weekly closure (Flea Creek) says which days it is closed instead of a reopening,
    and an NPWS estimated end is labelled as an estimate, not a reopening date."""
    record = record or {}
    when = feed_date(published)
    dated = f" Alert dated {e(when)}." if when else ""
    link = f' <a href="{e(url)}">{agency} alert</a>' if str(url).startswith("https://") else ""
    label = "Upcoming closure" if upcoming else "Closed"
    extra = ""
    weekly = weekly_when(record)
    if upcoming and start:
        extra += (" · Next closed " if weekly else " · Starts ") + e(spoken_day(start, start_time))
    if weekly:
        extra += " · " + e(weekly)
    elif reopen:
        extra += " · " + e(reopen_label({
            "reopen": reopen,
            "reopen_time": reopen_time,
            "reopen_expected": record.get("reopen_expected"),
        }))
    elif record.get("estimated_end"):
        extra += " · NPWS estimated end date " + e(spoken_day(record["estimated_end"]))
    if agency == "QPWS":
        dated += " Times are Queensland time (AEST)." if (start_time or reopen_time) else ""
    rec = dict(record)
    if start and not rec.get("start"):
        rec["start"] = start
    if reopen and not rec.get("reopen"):
        rec["reopen"] = reopen
    return f'<div class="warn"><strong>{label}:</strong> {quoted_html(desc, record=rec, agency=agency)}{extra} <span class="muted">Official {agency} wording.{dated}</span>{link}</div>'
def _agency(c):
    """NPWS or QPWS: the parks agency whose alerts this camp's state uses."""
    return "QPWS" if (c.get("state_slug") or SLUG) == "qld" else "NPWS"
def alert_notes_html(c):
    rows, seen = [], set()
    for alert in c.get("alerts") or []:
        heading = str(alert.get("heading") or "").strip()
        if not heading or (c.get("status") == "closed" and heading.lower().startswith("closed parks")):
            continue
        url = str(alert.get("url") or "")
        source = str(((c.get("closure") or c.get("upcoming_closure") or {}).get("source_url")) or "")
        if source and url == source and heading.lower().startswith("closed"):
            continue
        key = heading.casefold()
        if key in seen:
            continue
        seen.add(key)
        when = feed_date(alert.get("published"))
        dated = f" ({e(when)})" if when else ""
        shown = quoted_html(heading, c, c.get("closure") or c.get("upcoming_closure"))
        rows.append((f'<a href="{e(url)}">{shown}</a>' if url.startswith("https://") else shown) + dated)
    if not rows:
        return ""
    agency = _agency(c)
    return f'<p class="muted">Official {agency} wording. {agency} alerts: ' + "; ".join(rows) + ".</p>"
def row_attrs(c):
    return (f'data-slug="{e(c["slug"])}" data-url="{camp_url(c)}" data-type="{e(c.get("type_filter") or "")}" data-cost="{e(c.get("cost") or "")}" data-status="{e(c["status"])}" '
            f'data-dogs="{flag_attr(c,"fac_dogs")}" '
            f'data-caravans="{flag_attr(c,"fac_caravans")}" data-motorhomes="{flag_attr(c,"fac_motorhomes")}"')
def yn(value):
    if value is True: return "Yes"
    if value is False: return "No"
    return "Unknown"
def tel_href(phone):
    keep = re.sub(r"[^\d+]", "", phone or "")
    return f"tel:{keep}" if keep else ""
def osm_blocks(c):
    if c.get("category") == "Showground":
        bits = ["<p><strong>Call first.</strong></p>"]
    elif PV_LABEL and c.get("category") == PV_LABEL:
        phone = c.get("phone") or LABELS.get("phone") or ""
        bits = [f'<p><strong>{e(PV_LABEL)}.</strong> {LABELS.get("book_ahead_with") or ""} on <a href="{e(tel_href(phone))}">{e(phone)}</a>.</p>']
    elif c.get("category") == "Pub stay":
        bits = ["<p><strong>Pub stay.</strong> Conditions: check with operator.</p>"]
    else:
        bits = ["<p><strong>Conditions: check with operator.</strong></p>"]
    if c.get("condition_note"):
        bits.append(f'<p class="warn">{e(c["condition_note"])}</p>')
    if c.get("needs_review"):
        bits.append(f'<p class="warn"><strong>Unverified, help us confirm</strong> — <a href="{report_href(c)}">send a correction</a>.</p>')
    desc = c.get("description") or ""
    unknown_overnight = c.get("category") == "Rest area" and not c.get("max_stay")
    if c.get("rest_note"):
        bits.append(f"<p>{e(c['rest_note'])}</p>")
    elif "follow signs on site" in desc.lower() or unknown_overnight:
        bits.append("<p><strong>Follow signs on site.</strong> Overnight stays are not confirmed.</p>")
    if desc: bits.append(f"<p>{e(desc)}</p>")
    elif c.get("fact_summary"):
        bits.append(f'<p class="fact-summary">{e(c["fact_summary"])}</p>')
    bits.append(facts_html(c, fill_unknown=True))
    if c.get("category"): bits.append(f"<p>Type: {e(c['category'])}</p>")
    if c.get("managed_by"): bits.append(f"<p>Operator: {e(c['managed_by'])}</p>")
    return "".join(bits)
def contact_html(c):
    buttons = []
    if c.get("phone") and tel_href(c["phone"]):
        buttons.append(f'<a class="btn" href="{e(tel_href(c["phone"]))}">Call {e(c["phone"])}</a>')
    if c.get("email") and "@" in c["email"]:
        buttons.append(f'<a class="btn" href="mailto:{e(c["email"])}">Email</a>')
    if (c.get("website") or "").startswith("http"):
        buttons.append(f'<a class="btn" href="{e(c["website"])}">Website</a>')
    book = str(c.get("booking_url") or c.get("book_url") or "").strip()
    if book.startswith("https://") and not contacts.is_catalogue(book):
        buttons.append(f'<a class="btn" href="{e(book)}">Book</a>')
    return "<p>" + " ".join(buttons) + "</p>" if buttons else ""
FACILITY_CHECKS = (("Dogs", "fac_dogs"), ("Dump point", "fac_dump"), ("Showers", "fac_showers"), ("Tents", "fac_tents"), ("Caravans", "fac_caravans"), ("Motorhomes", "fac_motorhomes"), ("Self-contained only", "fac_self"))
def checklist_rows(c):
    rows = []
    for label, field in FACILITY_CHECKS:
        if label == "Dogs" and c.get("dogs_text"):
            rows.append((label, c["dogs_text"], True)); continue
        value = c.get(field)
        if value is True: rows.append((label, "Yes", True))
        elif value is False: rows.append((label, "No", True))
        else: rows.append((label, "Unknown", False))
    return rows
def facilities_collapsed(c):
    """Hide unconfirmed rows whenever any facility is still unknown."""
    return any(not row[2] for row in checklist_rows(c))
def facility_items(c, fill_unknown):
    items = []
    collapse = facilities_collapsed(c)
    for label, value, known in checklist_rows(c):
        if known or (fill_unknown and not collapse): items.append((label, value))
    if c.get("toilets_text"): items.append(("Toilets", c["toilets_text"]))
    if c.get("drinking_water"): items.append(("Drinking water", c["drinking_water"]))
    if c.get("water_source"): items.append(("Water source", c["water_source"]))
    if c.get("water_tap"): items.append(("Water tap", c["water_tap"]))
    if c.get("rubbish"): items.append(("Rubbish", c["rubbish"]))
    if c.get("accessibility"): items.append(("Accessibility", c["accessibility"]))
    if c.get("vehicle_notes"): items.append(("Vehicles", c["vehicle_notes"]))
    return items
def facts_html(c, fill_unknown):
    bits = []
    if c.get("fee_label"): bits.append(f"<p><strong>{e(c['fee_label'])}</strong></p>")
    if c.get("booking_label"): bits.append(f"<p><strong>Booking required:</strong> {e(c['booking_label'])}</p>")
    if c.get("area"): bits.append(f"<p><strong>Area:</strong> {e(c['area'])}</p>")
    if c.get("access_notes"): bits.append(f"<p><strong>Access: {e(c['access_notes'])}</strong></p>")
    if c.get("self_sufficient_note"): bits.append(f"<p><strong>{e(c['self_sufficient_note'])}</strong></p>")
    contact = contact_html(c)
    if contact: bits.append(contact)
    line = contacts.lines_html(c)
    if line: bits.append(line)
    if c.get("max_stay"): bits.append(f"<p><strong>Max stay: {e(c['max_stay'])}</strong></p>")
    elif fill_unknown and not c.get("rest_note"): bits.append("<p><strong>Max stay: ask operator</strong></p>")
    items = facility_items(c, fill_unknown)
    collapse = facilities_collapsed(c)
    if items or collapse:
        block = "<h2>Facilities</h2>"
        if items: block += "<ul>" + "".join(f"<li>{label}: {e(value)}</li>" for label, value in items) + "</ul>"
        if collapse: block += f'<p>Other facilities not yet confirmed. Know this spot? <a href="{report_href(c)}">Help us confirm</a>.</p>'
        bits.append(block)
    if c.get("source_scope"): bits.append(f"<p>{e(c['source_scope'])}</p>")
    if c.get("source_note"): bits.append(f"<p>{e(c['source_note'])}</p>")
    if c.get("checked_line"): bits.append(f"<p>{e(c['checked_line'])}</p>")
    if (c.get("source_url") or "").startswith("http"):
        bits.append(f'<p>Source: <a href="{e(c["source_url"])}">official source</a></p>')
    if (c.get("source_url2") or "").startswith("http"):
        bits.append(f'<p>Also: <a href="{e(c["source_url2"])}">official source</a></p>')
    return "".join(bits)
def datavic_facts(c):
    if not c.get("enriched"): return ""
    bits = []
    if c.get("description"): bits.append(f"<p>{e(c['description'])}</p>")
    elif c.get("fact_summary"):
        bits.append(f'<p class="fact-summary">{e(c["fact_summary"])}</p>')
    bits.append(facts_html(c, fill_unknown=False))
    if c.get("overlay_operator"): bits.append(f"<p>Operator: {e(c['overlay_operator'])}</p>")
    return "".join(bits)
for state in statecfg.enabled():
    for key in ("towns", "places"):
        src = statecfg.path(state, key)
        if src and os.path.isfile(src):
            shutil.copyfile(src, os.path.join(OUT, os.path.basename(src)))
def near_line(c):
    """Keep the existing 'Near Town' text, and link the town page when one exists."""
    bits = []
    if c.get("near_place"):
        bits.append(f'Near {e(c["near_place"])}')
    if c.get("town_page"):
        bits.append(f'<a href="{c["town_page"]}">Camping near {e(c["town_page_name"])}</a>')
    for town_url, town_label in c.get("listed_towns") or ():
        if town_url != c.get("town_page"):
            bits.append(f'<a href="{town_url}">Camping near {e(town_label)}</a>')
    if town_pages_v2.enabled() and c.get("town_page_2") and c["town_page_2"] not in {u for u, _ in c.get("listed_towns") or ()} and c["town_page_2"] != c.get("town_page"):
        bits.append(f'<a href="{c["town_page_2"]}">Camping near {e(c["town_page_2_name"])}</a>')
    if not bits:
        return ""
    return f'<p class="muted">{" · ".join(bits)}</p>'
def nearby_camps_html(c, index):
    """Other camps in this state within the town-page radius. Facts already on the camp."""
    hits = town_pages.nearest(index, c)
    if not hits:
        return ""
    items = []
    for dist, other in hits:
        note = town_pages.closure_text(other)
        note_html = f'<span class="near-note">{e(note)}</span>' if note else ""
        label = other.get("page_name") or other["name"]
        items.append(
            f'<li><a href="{camp_url(other)}">{e(label)}</a> {badge(other)} '
            f'<span class="muted">{e(town_pages.km_text(dist))}</span>{note_html}</li>'
        )
    if c.get("wa_kind") == "rest_area":
        return (f'<h2>Nearby camps and rest areas</h2><p class="muted">Other camps and rest areas listed in {e(STATE["name"])} within '
                f'{town_pages.RADIUS_KM:g} kilometres in a straight line, closest first. Distances are not by road. '
                'A nearby camp is not a suggestion that this rest area is for camping.</p>'
                f'<ul class="near-camps">{"".join(items)}</ul>')
    return (f'<h2>Nearby camps</h2><p class="muted">Other camps in {e(STATE["name"])} within '
            f'{town_pages.RADIUS_KM:g} kilometres in a straight line, closest first. Distances are not by road.</p>'
            f'<ul class="near-camps">{"".join(items)}</ul>')
def _town_items(towns):
    return "".join(
        f'<li><a href="{t["url"]}">Camping near {e(t["name"])}</a> '
        f'<span class="muted">— {t["count"]} camps within {town_pages.RADIUS_KM:g} km in a straight line</span></li>'
        for t in sorted(towns, key=lambda t: t["name"].casefold())
    )
def town_section(chosen):
    """State-page links to town pages, under the region that contains the town point."""
    if not chosen:
        return ""
    by = {}
    for town in chosen:
        by.setdefault(town.get("region") or "", []).append(town)
    parts = [
        "<h2>Camping near a town</h2>",
        f'<p class="muted">A town is listed when at least {town_pages.MIN_CAMPS} camps are within '
        f'{town_pages.RADIUS_KM:g} kilometres in a straight line of its place point. '
        f'A place closer than {town_pages.SEPARATION_KM:g} kilometres to one already listed is left off, '
        f'so two pages do not repeat the same camps.</p>',
    ]
    for key, (name, _blurb) in REGIONS.items():
        rows = by.get(key) or []
        if not rows:
            continue
        # A region named for the whole state (South Australia, Tasmania) would
        # repeat the h1. The town list still sits under "Camping near a town".
        heading = ""
        if name.strip().casefold() != (STATE.get("name") or "").strip().casefold():
            heading = f'<h3><a href="/{SLUG}/{key}/">{e(name)}</a></h3>'
        parts.append(f'{heading}<ul class="town-links">{_town_items(rows)}</ul>')
    return "".join(parts)
def town_links_for_region(key, chosen):
    rows = [t for t in chosen if t.get("region") == key]
    if town_pages_v2.enabled():
        rows = rows + [t for t in town_pages_v2.region_extra_towns(key, chosen) if t not in rows]
    if not rows:
        return ""
    return f'<h2>Camping near a town</h2><ul class="town-links">{_town_items(rows)}</ul>'
def _town_map_only(items, label, key):
    """Map, legend and external points without the filter controls (they sit above the town table)."""
    href = e(map_points_href(key, items))
    return (f'<div id="camp-map" class="map" role="region" aria-label="{e(label)}"></div>{LEGEND}'
            f'<script type="application/json" id="camp-map-data" data-url="{href}"></script>')
def write_town_page_v2(town):
    state = dict(STATE)
    state["slug"] = SLUG
    roads = LINKS.get("roads") or ""
    roads_name = LINKS.get("roads_name") or ""
    road_label = "Check Live Traffic NSW" if roads_name == "Live Traffic NSW" else ("Check QLDTraffic" if roads_name == "QLDTraffic" else "Check road closures")
    roads_link = f'<p><a class="btn" href="{e(roads)}" target="_blank" rel="noopener noreferrer">{road_label}</a></p>' if str(roads).startswith("https://") else ""
    label = town.get("label") or town["name"]
    ctx = {"state": state, "regions": REGIONS, "badge": badge, "camp_url": camp_url, "crumb_nav": crumb_nav,
           "crumbs": crumbs, "site": SITE, "alerts": alerts_line(SLUG), "safety": SAFETY, "roads_link": roads_link,
           "map_only": _town_map_only, "type_filter": LABELS.get("type_filter") or "",
           "signup": inline_signup("town", label), "news": news_section(),
           "windows": notice_phase.windows_tag([x["camp"] for x in town["v2"]["entries"]])}
    title, desc, body, lds, head = town_pages_v2.render(town, ctx)
    page(town["url"], title, desc, body, lds, head=leaflet_head(True) + head, foot=leaflet_foot(True))
def write_town_page(town, index):
    """One town page. Counts, distances, status and closures come from this build's camps."""
    if town_pages_v2.enabled() and town.get("v2"):
        return write_town_page_v2(town)
    pairs = [(dist, index.camps[i]) for dist, i in town["nearby"]]
    lst = [camp for _dist, camp in pairs]
    region_key = town.get("region") or ""
    region_name = REGIONS[region_key][0] if region_key in REGIONS else ""
    label = town["name"]
    if town["slug"] != town_pages.slugify(town["name"]) and region_name:
        label = f'{town["name"]}, {region_name}'
    town["label"] = label
    n_closed = sum(camp["status"] == "closed" for camp in lst)
    n_check = sum(camp["status"] == "check" for camp in lst)
    where = f" in the {region_name} region" if region_name else ""
    plain = (f"{len(lst)} camps within {town_pages.RADIUS_KM:g} kilometres, in a straight line, of {label}{where}, "
             f"{STATE['name']}. {n_closed} closed and {n_check} to check in this build. "
             "Distances are straight-line, not by road.")
    region_html = f'<p>Listed with the <a href="/{SLUG}/{region_key}/">{e(region_name)} campgrounds</a>.</p>' if region_name else ""
    rows = "".join(
        f'<tr {row_attrs(camp)}><td><a href="{camp_url(camp)}">{e(camp.get("page_name") or camp["name"])}</a></td>'
        f'<td>{dist:.1f} km</td><td>{e(camp.get("category") or "")}</td>'
        f'<td class="camp-badge">{badge(camp)}</td><td class="camp-note">{e(list_note(camp))}</td></tr>'
        for dist, camp in pairs
    )
    others = town.get("siblings") or []
    sibling_html = f'<h2>Other towns in {e(region_name)}</h2><ul class="town-links">{_town_items(others)}</ul>' if others and region_name else ""
    crumbs_items = [("Home", "/"), (STATE["name"], f"/{SLUG}/")]
    if region_name and region_name.strip().casefold() != (STATE.get("name") or "").strip().casefold():
        crumbs_items.append((region_name, f"/{SLUG}/{region_key}/"))
    crumbs_items.append((f"Camping near {label}", town["url"]))
    item_list = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Camping near {label}",
                 "numberOfItems": len(lst), "itemListElement": [
                     {"@type": "ListItem", "position": i + 1, "url": f"{SITE}{camp_url(camp)}", "name": camp["name"]}
                     for i, (_dist, camp) in enumerate(pairs)]}
    place_ld = {"@context": "https://schema.org", "@type": "Place", "name": town["name"], "url": SITE + town["url"],
                "description": plain,
                "geo": {"@type": "GeoCoordinates", "latitude": round(town["lat"], 5), "longitude": round(town["lon"], 5)},
                "address": {"@type": "PostalAddress", "addressRegion": STATE.get("abbrev") or "", "addressCountry": "AU"}}
    if region_name:
        place_ld["containedInPlace"] = {"@type": "AdministrativeArea", "name": region_name}
    page(town["url"], f"Camping near {label}, {STATE['name']} | CampConditions.au", plain,
         f'{crumb_nav(crumbs_items)}<h1>Camping near {e(label)}</h1><p>{e(plain)}</p>{region_html}'
         f'{inline_signup("town", label)}'
         f'{map_block(lst, f"Map of camps within {town_pages.RADIUS_KM:g} km of {label}", external=SLUG + "-near-" + town["slug"])}'
         f'{SAFETY}'
         f'<div class="table-wrap"><table id="camp-list" class="near-table"><thead><tr><th>Campground</th><th>Straight-line</th><th>Type</th><th>Status</th><th>Notes</th></tr></thead>'
         f'<tbody>{rows}</tbody></table></div>{sibling_html}{news_section()}',
         [crumbs(crumbs_items), item_list, place_ld], head=leaflet_head(True), foot=leaflet_foot(True))
def _static_more_links():
    """Region pages already list every camp. One link, or one per region."""
    links = []
    state_name = (STATE.get("name") or "").strip()
    for key, (name, _blurb) in REGIONS.items():
        label = f"View all {name} campgrounds" if name.strip().casefold() == state_name.casefold() else name
        links.append(f'<a href="/{SLUG}/{key}/">{e(label)}</a>')
    if not links:
        return ""
    if len(links) == 1:
        return links[0] + "."
    return "View all on the region pages: " + ", ".join(links) + "."
def _static_camp_items(camps, place_for):
    items = []
    for camp in camps:
        label = camp.get("page_name") or camp.get("name") or ""
        bits = [f'<a href="{camp_url(camp)}">{e(label)}</a>']
        if camp.get("status") == "closed":
            bits.append('<span class="badge closed">Closed</span>')
        place = place_for(camp)
        if place:
            bits.append(f'<span class="muted">{e(place)}</span>')
        items.append("<li>" + " ".join(bits) + "</li>")
    return "".join(items)
def static_camp_section(camps):
    """Real /camp/ links on a state hub. Closed camps first, capped. A short sample when none are closed."""
    shown, mode, total_closed = seo.pick_hub_camps(camps)
    if not shown:
        return ""
    state_name = STATE.get("name") or ""
    if mode == "closed":
        heading = "Closed campgrounds"
        if total_closed > len(shown):
            intro = f"{total_closed} campgrounds are recorded as closed. {len(shown)} are listed here."
        elif total_closed == 1:
            intro = "1 campground is recorded as closed."
        else:
            intro = f"{total_closed} campgrounds are recorded as closed."
    else:
        heading = "Campgrounds"
        intro = f"No confirmed closures in {state_name} in this build. A few campgrounds:"
    def place_for(camp):
        region = REGIONS.get(camp.get("region") or "", ("", ""))[0]
        if region and region.casefold() != state_name.casefold():
            return region
        return ""
    more = _static_more_links()
    more_html = f'<p class="muted static-camp-more">{more}</p>' if more else ""
    heading_id = f"static-camps-{SLUG}"
    return (
        f'<section class="static-camps" data-static-camps="{mode}" aria-labelledby="{heading_id}">'
        f'<h2 id="{heading_id}">{heading}</h2>'
        f'<p class="muted">{e(intro)}</p>'
        f'<ul class="static-camp-links">{_static_camp_items(shown, place_for)}</ul>'
        f"{more_html}</section>"
    )
HOME_TOWNS_PER_STATE = 4


def _home_state_links(state):
    """Region links, then a few town links, for one state on the homepage.

    Labels are the ones the state page already uses: the region name, or
    "View all {State} campgrounds" when the only region repeats the state name,
    and "Camping near {Town}". No new wording.
    """
    slug = state["slug"]
    state_name = (state.get("name") or "").strip()
    links = []
    regions = list(statecfg.regions(state))
    for key, name, _blurb in regions:
        if not os.path.isfile(os.path.join(OUT, slug, key, "index.html")):
            continue
        label = f"View all {name} campgrounds" if len(regions) == 1 and name.strip().casefold() == state_name.casefold() else name
        links.append(f'<a href="/{slug}/{key}/">{e(label)}</a>')
    towns = [t for t in TOWN_PAGES if t.get("state") == slug and os.path.isfile(os.path.join(OUT, t["url"].strip("/"), "index.html"))]
    towns.sort(key=lambda t: (-int(t.get("count") or 0), t["name"].casefold()))
    for town in towns[:HOME_TOWNS_PER_STATE]:
        links.append(f'<a href="{town["url"]}">Camping near {e(town["name"])}</a>')
    if not links:
        return ""
    return '<ul class="browse-by-state-more"><li>' + "</li><li>".join(links) + "</li></ul>"


def national_static_section():
    """Browse-by-state block on the homepage. One line per live state, with its region and town links. No individual camps."""
    items = []
    for state in statecfg.enabled():
        camps = by_state.get(state["slug"]) or []
        n_closed = sum(c["status"] == "closed" for c in camps)
        name = state.get("name") or ""
        label = f"{name}: {n_closed} closed, view all ›"
        items.append(f'<li><a href="/{state["slug"]}/">{e(label)}</a>{_home_state_links(state)}</li>')
    if not items:
        return ""
    return (
        '<section class="browse-by-state" aria-labelledby="browse-by-state">'
        '<h2 id="browse-by-state">Browse by state</h2>'
        f'<ul class="browse-by-state-links">{"".join(items)}</ul>'
        "</section>"
    )
def apply_closed_meta(camp, title, region_name):
    """Closed camps lead with status, park or region, and dates. No open disclaimer."""
    if camp.get("status") != "closed":
        return title, None
    record = camp.get("closure") or {}
    end_spoken, end_label = "", "Reopens"
    if record.get("reopen"):
        end_spoken = spoken_day(record["reopen"], record.get("reopen_time"))
        if record.get("reopen_expected"):
            end_label = "Expected to reopen"
    elif record.get("end"):
        end_spoken = spoken_day(record["end"], record.get("end_time"))
        end_label = "Until"
    desc = seo.closed_meta(
        camp.get("name") or "",
        STATE.get("name") or "",
        region_name,
        seo.park_label(camp),
        seo.closed_summary(camp),
        start_spoken=spoken_day(record["start"], record.get("start_time")) if record.get("start") else "",
        end_spoken=end_spoken,
        end_label=end_label,
        weekly=weekly_when(record) if record.get("closed_days") else "",
    )
    if "is it open?" in title:
        title = title.replace(" campground — is it open? Conditions today", " — Closed")
    return title, desc

def assign_page_titles(camps):
    """Set camp['page_title'] from the nearest city/town or the region."""
    abbrev = STATE.get("abbrev") or SLUG.upper()
    state_name = STATE.get("name") or ""
    def make(camp, with_region=False, extra=""):
        region_name = REGIONS.get(camp.get("region") or "", ("",))[0]
        return seo.camp_page_title(
            camp.get("page_name") or camp.get("name") or "",
            abbrev,
            town=camp.get("title_town") or "",
            region=region_name,
            state_name=state_name,
            extra=extra,
            with_region=with_region,
        )
    titles = seo.resolve_title_collisions(camps, lambda camp: make(camp), make)
    for camp, title in zip(camps, titles):
        camp["page_title"] = title
        if camp.get("wa_kind") == "rest_area":
            # A rest area title never says camping.
            import wa_inventory
            camp["page_title"] = wa_inventory.page_title(camp, abbrev)


def assign_fact_summaries(camps):
    """Short fact-only lead on pages with no real description and at least two facts."""
    state_name = STATE.get("name") or ""
    count = 0
    for camp in camps:
        region_name = REGIONS.get(camp.get("region") or "", ("",))[0]
        text = seo.fact_summary(camp, region_name, state_name)
        if text:
            camp["fact_summary"] = text
            count += 1
    print(f"Fact summaries ({STATE.get('slug')}): {count}")
    return count

def emit_state(state, camps, include_home):
    """Write one state's pages. Home is the Victoria page, so only the primary state includes it."""
    bind(state)
    assign_page_titles(camps)
    assign_fact_summaries(camps)
    camp_index = town_pages.CampIndex(camps)
    known_regions = set(REGIONS)
    def region_of(lon, lat):
        key = statecfg.region_id(state, lon, lat) or ""
        return key if key in known_regions else ""
    names = town_pages.PREFERRED.get(state["slug"]) or ()
    chosen, skipped = town_pages.choose_named(town_pages.candidate_rows(state), camp_index, region_of, names)
    for row in skipped:
        print(f"Town page skipped ({state['slug']}): {row['name']}: {row['why']}")
    for town in chosen:
        town["url"] = f"/{SLUG}/near/{town['slug']}/"
        town["state"] = SLUG
        region_name = REGIONS[town["region"]][0] if town.get("region") in REGIONS else ""
        town["label"] = town["name"]
        if town["slug"] != town_pages.slugify(town["name"]) and region_name:
            town["label"] = f'{town["name"]}, {region_name}'
    by_region_towns = {}
    for town in chosen:
        by_region_towns.setdefault(town.get("region") or "", []).append(town)
    for town in chosen:
        town["siblings"] = [other for other in by_region_towns.get(town.get("region") or "", []) if other is not town]
    town_pages.attach(camps, chosen)
    if town_pages_v2.enabled():
        town_pages_v2.prepare_state(state, camps, chosen, {"camp_url": camp_url, "scrub": facts.scrub_money})
        town_pages_v2.second_town_links(camps, chosen)
    TOWN_PAGES.extend(chosen)
    by_reg = {k: [c for c in camps if c["region"] == k] for k in REGIONS}
    n_closed = sum(c["status"] == "closed" for c in camps)
    n_check = sum(c["status"] == "check" for c in camps)
    n_osm = sum(c.get("source") == "osm" for c in camps)
    n_dv = len(camps) - n_osm
    reg_cfg = STATE.get("regions") or {}
    reg_cards = "".join(f'<div class="card" data-region="{k}"><a href="/{SLUG}/{k}/">{e(n)}</a><p class="muted region-counts">{len(by_reg[k])} {e((reg_cfg.get(k) or {}).get("unit") or "campgrounds")} · {sum(c["status"]=="closed" for c in by_reg[k])} closed · {sum(c["status"]=="check" for c in by_reg[k])} to check</p><p>{e(d)}</p></div>' for k, (n, d) in REGIONS.items())
    home_counts = {"count": len(camps), "osm": n_osm, "official": n_dv}
    def full_home(path, on_home):
        plan_link = weekend_line(SLUG) if path != "/" else ""
        home_ld = hub_jsonld(path, COPY["website_description"].format(count=len(camps)), COPY.get("faq"))
        if path == f"/{SLUG}/":
            # The Victoria hub uses the site home layout; give it the same breadcrumb as the other states.
            home_ld = list(home_ld) + [crumbs([("Home", "/"), (STATE["name"], path)])]
        page(path, COPY["home_title"].format(count=len(camps)), COPY["home_description"].format(**home_counts),
         f"""<div class="page-head"><h1>{COPY["home_h1"]}</h1><p class="head-counts"><span class="badge closed" id="count-closed">{n_closed} closed</span> <span class="badge check" id="count-check">{n_check} to check</span></p></div><p>{COPY["home_intro"].format(**home_counts)}</p>{plan_link}
{map_block(camps, COPY["home_map"], external=SLUG)}{SAFETY}<h2>Regions</h2><div class="grid">{reg_cards}</div>
{static_camp_section(camps)}
<p>{COPY["home_weather"]}</p>{town_section(chosen)}{news_section()}{notice_phase.windows_tag(camps)}""", home_ld, head=leaflet_head(True), foot=leaflet_foot(True), on_home=on_home)
    multi = len(statecfg.enabled()) > 1
    state_is_home = multi and state.get("slug") == primary["slug"] and not include_home
    if include_home:
        full_home("/", True)
    if state_is_home:
        full_home(f"/{SLUG}/", True)
    else:
        sa_note = ""
        wa_roads_note = ""
        if state.get("slug") == "sa":
            import sa_signup
            if not sa_signup.forms_allowed():
                sa_note = sa_signup.coming_soon_html()
        elif state.get("slug") == "tas":
            import tas_signup
            if not tas_signup.forms_allowed():
                sa_note = tas_signup.coming_soon_html()
        elif state.get("slug") == "nt":
            import nt_signup
            if not nt_signup.forms_allowed():
                sa_note = nt_signup.coming_soon_html()
        elif state.get("slug") == "wa":
            import wa_inventory
            _wa_events = WA_ROADS["events"] if WA_ROADS else []
            # The Main Roads box is real content (closure status and the CC BY credit). It sits
            # below the map so the map is where it is on the other state pages.
            wa_roads_note = wa_inventory.road_events_html(_wa_events, WA_ROADS, built=STAMP)
        state_body = f"<div class=\"page-head\"><h1>{COPY['state_h1']}</h1><p class=\"head-counts\"><span class=\"badge closed\" id=\"count-closed\">{n_closed} closed</span> <span class=\"badge check\" id=\"count-check\">{n_check} to check</span></p></div><p>{COPY['state_intro'].format(count=len(camps))}</p>{sa_note}{weekend_line(SLUG)}{map_block(camps, COPY['home_map'], external=SLUG)}{wa_roads_note}{"" if SLUG == "wa" else SAFETY}<div class='grid'>{reg_cards}</div>{static_camp_section(camps)}{town_section(chosen)}{notice_phase.windows_tag(camps)}"
        if SLUG in ("nt", "sa", "tas", "wa"):
            _az = sorted(camps, key=lambda c: (c.get("page_name") or c["name"]).casefold())
            _az_rows = "".join(f'<li><a href="{camp_url(c)}">{e(c.get("page_name") or c["name"])}</a></li>' for c in _az)
            state_body += f'<section class="state-camp-az" aria-labelledby="state-camp-az-{SLUG}"><h2 id="state-camp-az-{SLUG}">Campgrounds</h2><ul class="static-camp-links">{_az_rows}</ul></section>'
        # WA keeps its road-events note and still shows the digest form once signup is allowed.
        # A coming-soon note (SA/TAS/NT while held) leaves news_section empty because the slug is not offered.
        if multi:
            state_body += news_section()
        state_ld = hub_jsonld(f"/{SLUG}/", COPY["website_description"].format(count=len(camps)), COPY.get("faq"))
        state_ld.append(crumbs([("Home", "/"), (STATE["name"], f"/{SLUG}/")]))
        page(f"/{SLUG}/", COPY["state_title"].format(count=len(camps)), COPY["state_description"].format(count=len(camps)),
             state_body, state_ld, head=leaflet_head(True), foot=leaflet_foot(True))
    for town in chosen:
        write_town_page(town, camp_index)
        for _dist, _i in town["nearby"]:
            camp_index.camps[_i].setdefault("listed_towns", []).append((town["url"], town["label"]))
    for k, (n, d) in REGIONS.items():
        lst = by_reg[k]
        rows = "".join(f'<tr {row_attrs(c)}><td><a href="{camp_url(c)}">{e(c["name"])}</a></td><td>{e(c.get("category") or "")}</td><td class="camp-badge">{badge(c)}</td><td class="camp-note">{e(list_note(c))}</td></tr>' for c in sorted(lst, key=lambda c: ({"closed":0,"check":1,"open":2}[c["status"]], c["name"])))
        il = {"@context": "https://schema.org", "@type": "ItemList", "name": COPY["region_list_name"].format(name=n), "numberOfItems": len(lst), "itemListElement": [{"@type": "ListItem", "position": i+1, "url": f"{SITE}{camp_url(c)}", "name": c["name"]} for i, c in enumerate(lst)]}
        if n.strip().casefold() == (STATE.get("name") or "").strip().casefold():
            region_items = [("Home", "/"), (STATE["name"], f"/{SLUG}/"), (f"{n} campgrounds", f"/{SLUG}/{k}/")]
        else:
            region_items = [("Home", "/"), (STATE["name"], f"/{SLUG}/"), (n, f"/{SLUG}/{k}/")]
        region_crumb = crumb_nav(region_items)
        region_ld = crumbs(region_items)
        if SLUG in ("nt", "sa", "tas", "wa") and n.strip().casefold() == (STATE.get("name") or "").strip().casefold():
            CANONICAL_OVERRIDES[f"/{SLUG}/{k}/"] = f"/{SLUG}/"
        page(f"/{SLUG}/{k}/", COPY["region_title"].format(name=n, count=len(lst)), COPY["region_description"].format(count=len(lst), name=n, blurb=d),
             f'{region_crumb}<h1>{e((reg_cfg.get(k) or {}).get("h1") or (n + " campgrounds"))}</h1><p>{e(d)} <strong>{len(lst)}</strong> sites.</p>{town_links_for_region(k, chosen)}{inline_signup("region", n)}{map_block(lst, f"Map of {n} campgrounds", external=SLUG + "-" + k)}{SAFETY}<table id="camp-list"><thead><tr><th>{e((reg_cfg.get(k) or {}).get("col") or "Campground")}</th><th>Type</th><th>Status</th><th>Notes</th></tr></thead><tbody>{rows or "<tr><td colspan=4>No campgrounds listed.</td></tr>"}</tbody></table>{news_section()}',
             [region_ld, il], head=leaflet_head(True), foot=leaflet_foot(True))
    for c in camps:
        rn = REGIONS[c["region"]][0]
        cl = c.get("closure"); parts = []
        osm = c.get("source") == "osm"
        if cl:
            parts.append(f'<div class="warn"><strong>Closed:</strong> {quoted_html(cl["desc"] or cl["reason"] or "Full closure", c, cl)} {("· "+e(reopen_label(cl))) if cl.get("reopen") else ""}</div>')
            if cl.get("outdated"): parts.append(COPY["outdated_html"].format(date=e(spoken_day(cl.get("reopen"), cl.get("reopen_time")))))
        else:
            upcoming = c.get("upcoming_closure") or None
            if upcoming:
                label = upcoming.get("desc") or upcoming.get("reason") or "Closure"
                when = ""
                if upcoming.get("start"):
                    when += " · Starts " + e(spoken_day(upcoming["start"], upcoming.get("start_time")))
                if upcoming.get("reopen"):
                    when += " · " + e(reopen_label(upcoming))
                parts.append(f'<div class="warn"><strong>Upcoming closure:</strong> {quoted_html(label, c, upcoming)}{when}</div>')
        if c["nearby_closures"]: parts.append("<h2>Road and track closures within 5 km</h2><ul>" + "".join(f'<li>{e(x["type"])}{": "+e(x["name"]) if x["name"] else ""}{" — "+e(x["reason"]) if x["reason"] else ""}{" · reopens "+e(x["reopens"]) if x.get("reopens") else ""}</li>' for x in c["nearby_closures"]) + "</ul>")
        info_bits = []
        for heading, raw in (("About", c["about"]), ("Camping", c["camping"]), ("Caravans and campervans", c["caravans"]), ("Getting there", c["access"])):
            text = facts.without_prices(raw)
            if text: info_bits.append(f"<h2>{heading}</h2><p>{e(text)}</p>")
        info = "".join(info_bits)
        page_name = c.get("page_name") or c["name"]
        if osm:
            condition = osm_blocks(c)
            wording = str((cl or {}).get("desc") or "").strip()
            source_url = str((cl or {}).get("source_url") or "").strip()
            upcoming = c.get("upcoming_closure") or None
            if wording and source_url:
                if (c.get("state_slug") == "nsw" and "nationalparks.nsw.gov.au" in source_url) or (c.get("state_slug") == "qld" and "parks.qld.gov.au" in source_url):
                    block = official_npws_closure(wording, source_url, (cl or {}).get("source_published"), cl.get("start"), cl.get("reopen"), start_time=cl.get("start_time"), reopen_time=cl.get("reopen_time"), record=cl, agency=_agency(c))
                else:
                    reopen = str((cl or {}).get("reopen") or "")[:10]
                    when = f" · {e(reopen_label(cl))}" if reopen else ""
                    block = f'<div class="warn"><strong>Closed:</strong> {quoted_html(wording, c, cl)}{when} <a href="{e(source_url)}">{e(source_url)}</a></div>'
                condition = closure_div(c, block) + condition
            elif upcoming and ((c.get("state_slug") == "nsw" and str(upcoming.get("source_url") or "").startswith("https://www.nationalparks.nsw.gov.au/"))
                               or (c.get("state_slug") == "qld" and str(upcoming.get("source_url") or "").startswith("https://parks.qld.gov.au/"))):
                block = official_npws_closure(upcoming.get("desc") or "", upcoming.get("source_url") or "", upcoming.get("source_published"), upcoming.get("start"), upcoming.get("reopen"), upcoming=True, start_time=upcoming.get("start_time"), reopen_time=upcoming.get("reopen_time"), record=upcoming, agency=_agency(c))
                condition = closure_div(c, block) + condition
            notes = alert_notes_html(c)
            if notes:
                condition += notes
            title = f"{page_name} showground — call first | CampConditions.au" if c.get("category") == "Showground" else f"{page_name} — check with the operator | CampConditions.au"
            desc = COPY["osm_place"].format(name=c["name"], region=rn, category=c.get("category") or "camp")
            if c.get("status") == "closed":
                # A closed camp has its official closure on the page; do not also say check with the operator.
                title = f"{page_name} — closed | CampConditions.au"
                desc = desc.replace("Conditions: check with the operator.", "Status: closed.")
            dated = COPY["osm_source_line"]
        elif c.get("source") in ("npws", "qpws"):
            agency = _agency(c)
            bits = []
            upcoming = c.get("upcoming_closure") or None
            if cl and (cl.get("desc") or cl.get("reason")):
                url = str(cl.get("source_url") or "")
                wording = cl.get("desc") or cl.get("reason")
                if url.startswith("https://"):
                    block = official_npws_closure(wording, url, cl.get("source_published"), cl.get("start"), cl.get("reopen"), start_time=cl.get("start_time"), reopen_time=cl.get("reopen_time"), record=cl, agency=agency)
                else:
                    block = f'<div class="warn"><strong>Closed:</strong> {quoted_html(wording, c, cl)}</div>'
                bits.append(closure_div(c, block))
            elif upcoming and (upcoming.get("desc") or upcoming.get("start")):
                block = official_npws_closure(upcoming.get("desc") or "", upcoming.get("source_url") or "", upcoming.get("source_published"), upcoming.get("start"), upcoming.get("reopen"), upcoming=True, start_time=upcoming.get("start_time"), reopen_time=upcoming.get("reopen_time"), record=upcoming, agency=agency)
                bits.append(closure_div(c, block))
            elif agency == "QPWS":
                bits.append("<p><strong>No QPWS closure alert names this camping area or closes its park.</strong> The QSpatial record does not include open or closed status, fees or facilities. Check the park page and book with QPWS before you go.</p>")
            else:
                bits.append("<p><strong>No status in this layer.</strong> The NPWS Visitor Area record does not include open or closed status, fees or facilities.</p>")
            notes = alert_notes_html(c)
            if notes:
                bits.append(notes)
            if c.get("parks"):
                bits.append(f"<p>Park: {e('; '.join(c['parks']))}</p>")
            if c.get("permit_area"):
                bits.append(f"<p>Camping permit area: {e(c['permit_area'])} ({e(c.get('permit_park') or '')}), as listed in the QPWS camping permits data.</p>")
            if c.get("asset_style"):
                bits.append(f"<p>Visitor area style: {e(c['asset_style'])}</p>")
            if c.get("asset_type"):
                bits.append(f"<p>Visitor area type: {e(c['asset_type'])}</p>")
            if c.get("source_ref"):
                bits.append(f"<p>{'Feature id' if agency == 'QPWS' else 'Asset id'}: {e(c['source_ref'])}</p>")
            buttons = contacts.specific_html(c)
            if buttons:
                bits.append(buttons)
            line = contacts.lines_html(c)
            if line:
                bits.append(line)
            condition = "".join(bits)
            title = f"{page_name} | CampConditions.au"
            desc = COPY["official_place"].format(name=c["name"], region=rn)
            feed = str(c.get("alerts_feed") or "")
            if agency == "QPWS":
                dated = "Source: " + (LABELS.get("official_layer") or "QSpatial tourist points layer (camping grounds)")
                if c.get("data_date"):
                    dated += f", point dated {e(long_date(c['data_date']))}"
            else:
                dated = "Source: NPWS Visitor Area layer (camping areas)"
            if c.get("alerts_checked") and feed.startswith("https://"):
                dated += f'. <a href="{e(feed)}">{agency} alerts</a>'
        elif c.get("source") == "tas":
            import tas_alerts
            condition = tas_alerts.html_block(c)
            label = c.get("status_label") or "No current alert"
            title = f"{page_name} — {label} | CampConditions.au"
            summary = c.get("tas_list_note") or label
            desc = seo.with_disclaimer(c["name"], "Tasmania", summary)
            dated = c.get("attribution") or ""
        elif c.get("source") == "wa":
            import wa_inventory
            condition = wa_inventory.html_block(c)
            title = c.get("page_title") or f"{page_name} | CampConditions.au"
            desc = wa_inventory.description(c)
            dated = wa_inventory.source_line(c)
        elif c.get("source") in ("parks_sa", "sa_operator", "council", "tourism", "operator"):
            label = c.get("status_label") or "No current notice"
            summary = c.get("notice_summary") or "No current Parks SA campground notice is matched to this camp."
            notice_url = str(c.get("notice_url") or "")
            link = f' <a href="{e(notice_url)}">Parks SA notice</a>' if notice_url.startswith("https://www.parks.sa.gov.au/") else ""
            box = "warn" if c.get("status") == "closed" else "box"
            if c.get("manual_closure"):
                # Operator or official closure from data/sa/sa-closures.csv. The same wording as the list row.
                mc = c.get("closure") or {}
                src = (f'<a href="{e(mc.get("source_url"))}" target="_blank" rel="noopener noreferrer">{e(mc.get("source_name"))}</a>')
                bits = [closure_div(c, f'<strong>Closed until {e(mc.get("until_label"))}</strong> (source: {src}, checked {e(mc.get("checked"))})', box)]
            else:
                bits = [closure_div(c, f'<strong>{e(label)}.</strong> {quoted_html(summary, c, c.get("closure") or c.get("upcoming_closure"), agency_for_sa(c))}{link}', box)]
            if c.get("needs_review"):
                bits.append('<p class="warn"><strong>Needs a check.</strong> This camp was not confirmed by the spot-check.</p>')
            if c.get("managed_by"):
                bits.append(f'<p>Operator: {e(c["managed_by"])}</p>')
            contact = contact_html(c)
            if contact:
                bits.append(contact)
            if c.get("phone_alt") and tel_href(c["phone_alt"]):
                bits.append(f'<p><a class="btn" href="{e(tel_href(c["phone_alt"]))}">Call {e(c["phone_alt"])}</a></p>')
            if c.get("source_note"):
                note_url = str(c.get("source_note_url") or "")
                note_link = f' <a href="{e(note_url)}">Source</a>' if note_url.startswith("https://") else ""
                bits.append(f'<p>{e(c["source_note"])}{note_link}</p>')
            source_url = str(c.get("source_url") or "")
            if source_url.startswith("https://"):
                bits.append(f'<p>Camp record: <a href="{e(source_url)}">{e(source_url)}</a></p>')
            condition = "".join(bits)
            title = f"{page_name} — {label} | CampConditions.au"
            desc = seo.with_disclaimer(c["name"], "South Australia", summary)
            dated = c.get("attribution") or ""
        elif c.get("source") == "nt":
            import nt_inventory
            condition = nt_inventory.html_block(c)
            label = c.get("status_label") or "Check before you travel"
            title = f"{page_name} — {label} | CampConditions.au"
            desc = f"{c['name']} in the Northern Territory. {c.get('status_note') or label} Check with NT Parks before you travel."
            dated = c.get("attribution") or ""
        else:
            closure = "".join(parts) or "<p>No closure is recorded for this campground, and no road or track closures were found within 5 km.</p>"
            condition = closure_div(c, closure) + datavic_facts(c)
            title = f"{page_name} campground — is it open? Conditions today | CampConditions.au"
            desc = COPY["official_place"].format(name=c["name"], region=rn)
            if seo.has_camp_word(c["name"]):
                # A7: "Is Beeripmo Campground campground open?" -> "Is Beeripmo Campground open?"
                desc = desc.replace(f"Is {c['name']} campground open?", f"Is {c['name']} open?", 1)
            dated = f"Campground data dated {e(long_date(c.get('data_date') or ''))}"
        # Titles use town or region and the state abbreviation. Keep the park
        # and closed helpers for the meta description only; do not put the park
        # or "is it open?" back into <title>.
        title = c.get("page_title") or f"{page_name} | CampConditions.au"
        if c.get("parks"):
            import qld_conditions
            _ignored_title, desc = qld_conditions.park_title_and_description(
                title, desc, c.get("name") or "", c.get("page_name") or c.get("name") or "", c.get("parks"))
        if c.get("status") == "closed":
            _ignored_title, closed_desc = apply_closed_meta(c, title, rn)
            if closed_desc:
                desc = closed_desc
        camp_path = camp_url(c)
        camp_ld = {"@context": "https://schema.org", "@type": c.get("ld_type") or "Campground", "name": c["name"], "url": f"{SITE}{camp_path}", "description": seo.clip_words(c.get("description") or c["about"] or desc, 300),
                   "geo": {"@type": "GeoCoordinates", "latitude": c["lat"], "longitude": c["lon"]}, "address": {"@type": "PostalAddress", "addressRegion": STATE.get("abbrev") or "", "addressCountry": "AU"},
                   "containedInPlace": {"@type": "AdministrativeArea", "name": COPY["place_admin"].format(region=rn)}, "publicAccess": c["status"] != "closed", "identifier": str(c["id"])}
        if rn.strip().casefold() == (STATE.get("name") or "").strip().casefold():
            camp_items = [("Home", "/"), (STATE["name"], f"/{SLUG}/"), (c["name"], camp_path)]
            admin_name = STATE["name"]
        else:
            camp_items = [("Home", "/"), (STATE["name"], f"/{SLUG}/"), (rn, f"/{SLUG}/{c['region']}/"), (c["name"], camp_path)]
            admin_name = COPY["place_admin"].format(region=rn)
        camp_crumb = crumb_nav(camp_items)
        camp_ld_crumbs = crumbs(camp_items)
        camp_ld["containedInPlace"]["name"] = admin_name
        lds = [camp_ld, camp_ld_crumbs]
        if cl:
            posted = feed_iso(cl.get("source_published")) or NOW.isoformat()
            lds.append({"@context": "https://schema.org", "@type": "SpecialAnnouncement", "name": f"Closure: {c['name']}", "text": cl.get("desc") or cl.get("reason") or "This campground is recorded as closed.", "datePosted": posted, "spatialCoverage": {"@type": "Place", "name": c["name"]}, "url": f"{SITE}{camp_path}"})
        _camp_head = ""
        if qld_thin_noindex.qld_noindex(SLUG, c, c.get("_osm_row"), NOW.date()):
            QLD_NOINDEX_PATHS.add(camp_path)
            _camp_head = '<meta name="robots" content="noindex,follow">'
        page(camp_path, title, desc,
         f"""{camp_back_html()}{camp_crumb}<h1>{e(page_name)}</h1>{near_line(c)}<p class="status-line" data-camp="{e(c['slug'])}">{badge(c)} <span class="muted" id="checked-line">Checked {STAMP}</span></p>{fire_line(c)}
{inline_signup("closed" if c["status"] == "closed" else "camp", rn, c)}
{vicemergency_button(c)}
{map_block([c], f"Approximate map of {c['name']}" if c.get("approximate_location") else f"Map of {c['name']}", small=True)}{directions(c)}
{condition}{SAFETY}{info}
{nearby_camps_html(c, camp_index)}
<p class="muted">{'Approximate location' if c.get("approximate_location") else 'Location'}: {c['lat']}, {c['lon']} · <a href="https://www.google.com/maps?q={c['lat']},{c['lon']}">{'Open in maps (approximate location)' if c.get("approximate_location") else 'Open in maps'}</a>{(' · <a href="%s">BOM forecast</a>' % LINKS['bom_forecast']) if str(LINKS.get('bom_forecast') or '').startswith('https://') else ''} · {dated}</p>
{camper_reports(c)}{visitor_report_box(c)}{news_section()}""", lds, head=leaflet_head(False) + CAMP_BACK_CSS + _camp_head, foot=leaflet_foot(False) + BACK_SCRIPT)
multi_state = len(statecfg.enabled()) > 1
emit_state(primary, by_state[primary["slug"]], not multi_state)
for state in statecfg.page_states():
    if state["slug"] == primary["slug"]:
        continue
    emit_state(state, by_state[state["slug"]], False)
bind(primary)
if multi_state:
    all_rows = []
    for state in statecfg.enabled():
        all_rows.extend(by_state[state["slug"]])
    home_closed = sum(c["status"] == "closed" for c in all_rows)
    home_check = sum(c["status"] == "check" for c in all_rows)
    type_labels, seen_types = [], set()
    for label in ("Showground", "Council", "Rest area"):
        type_labels.append(label)
        seen_types.add(label)
    for state in statecfg.enabled():
        label = (facts.state_labels(state["slug"]).get("type_filter") or "").strip()
        if label and label not in seen_types:
            type_labels.append(label)
            seen_types.add(label)
    _n = [state["name"] for state in statecfg.enabled()]
    names = _n[0] if len(_n) == 1 else ", ".join(_n[:-1]) + " and " + _n[-1]
    # One national box under the map. State hubs and camp pages keep safety_html.
    safety = seo.national_disclaimer()
    browse = _browse_links()
    write_home_map_js()
    NATIONAL_TOTAL = len(all_rows)
    national_ld = [{"@context": "https://schema.org", "@type": "WebSite", "name": "CampConditions.au", "url": SITE + "/", "inLanguage": "en-AU", "description": f"Camp and campground conditions for {len(all_rows)} sites in {names}."},
                   {"@context": "https://schema.org", "@type": "Organization", "name": "CampConditions.au", "url": SITE + "/", "sameAs": list(ORG_SAME_AS)}]
    page("/", f"Camp conditions and closures for {_state_codes()} | CampConditions.au",
         f"Closures and camp conditions for {len(all_rows)} campgrounds in {names}.",
         f"""<div class="page-head"><h1>Camp conditions</h1><p class="head-counts"><span class="badge closed" id="count-closed">{home_closed} closed</span> <span class="badge check" id="count-check">{home_check} to check</span></p></div><p><a href="/closures-this-weekend/">Closures</a> and camp conditions for <strong>{len(all_rows)}</strong> campgrounds in {linked_state_list()}.</p>{notice_phase.windows_tag(all_rows)}
{map_block(all_rows, f"Map of {names} campgrounds", types=tuple(type_labels), external="home")}{safety}{national_static_section()}{browse}{news_section("Get the free weekly digest", "")}""",
         national_ld, head=leaflet_head(True), foot=LEAFLET_JS + CLUSTER_JS + f'<script src="{versioned_url("/map-home.js")}" defer></script>', on_home=True)


TIP_CHECKOUTS = (
    ("Chip in A$5", "https://buy.stripe.com/4gM00cfJ40nh3YHeHKfQI04"),
    ("Chip in A$10", "https://buy.stripe.com/dRmaEQ8gCgmfbr98jmfQI05"),
    ("Chip in A$20", "https://buy.stripe.com/eVqfZadAW8TN0MvfLOfQI06"),
)
# Each button opens its own fixed-amount Stripe checkout (no add-ons, no custom amount).
# Version B copy (Nev, 27 Nov 2026): live Version A plus Lex's approved gift lines.
page("/support/", "Chip in | CampConditions.au",
 "A one-off tip to help keep CampConditions.au free. The site and the weekly digests stay free either way.",
 "<h1>Help keep CampConditions.au free for everyone</h1>\n"
 "<p>The site and the weekly digests stay free, with no paywall and no logins.</p>\n"
 "<p>If we’ve saved you a wasted drive, a one-off tip of A$5, A$10 or A$20 is a genuine help. Thank you.</p>\n"
 "<p><strong>As a thank-you, supporters get the Supporter Pack — an All-Year Trip-Prep Kit and a printable Camp Logbook. It's our way of saying thanks.</strong> You can download it straight after you chip in.</p>\n"
 "<section class=\"pays-for\"><h2>What a tip helps with</h2>\n"
 "<ul><li>the domain</li>\n"
 "<li>hosting and email, as the site and the list grow</li>\n"
 "<li>the time it takes to check camp conditions and add new states</li></ul></section>\n"
 "<ul class=\"tip-list\">"
 + "".join(f'<li><a class="tip-btn" href="{url}">{label}</a></li>' for label, url in TIP_CHECKOUTS) + "</ul>\n"
 "<p class=\"optional-line muted\">Totally optional. The site and the digest stay free either way.</p>\n"
 + SUPPORT_SMALL_PRINT_HTML)
# Static unpaid fallback for /support/thanks/ (Nev, 27 Nov 2026). The Pages Function adds the download only after a paid session is confirmed. Still noindex, not in the sitemap, and the static HTML does not read the session.
page("/support/thanks/", "Thanks | CampConditions.au",
 "Thanks for a one-off tip that helps keep CampConditions.au free.",
 "<h1>Thanks for chipping in</h1>\n"
 "<p>Your tip helps keep CampConditions.au free for everyone. Thank you.</p>\n"
 "<p>If something is wrong, email us at <a href=\"mailto:campconditions@outlook.com\">campconditions@outlook.com</a> and we'll help or refund you.</p>\n"
 "<p><a class=\"back-map\" href=\"/\">← Back to the camps</a></p>",
 head='<meta name="robots" content="noindex">')
page("/unsubscribe/", "Unsubscribe | CampConditions.au", "Unsubscribe from the CampConditions.au weekly digest.",
 """<h1>Unsubscribe</h1>
<p>Every CampConditions email has a one-click unsubscribe link. It works without an account, and you don't need to log in. Open the link in the email, press Unsubscribe me, and you're off the list.</p>
<p>Can't find that email? Enter your address and we'll send a fresh one-click link. You stay subscribed until you open it.</p>
<form id="unsub-form" class="signup box" action="/api/unsubscribe-request" method="post" data-js-submit="1" data-bot-check="1"><label for="unsub-email">Your email</label><div class="signup-row"><input id="unsub-email" type="email" name="email" required placeholder="you@example.com" autocomplete="email"> <button type="submit">Email me an unsubscribe link</button></div></form>
<div id="unsub-note" class="notice" role="alert" aria-live="assertive" tabindex="-1" hidden></div>
<script>
const preset = new URLSearchParams(location.search).get("e");
if (preset) document.getElementById("unsub-email").value = preset;
document.getElementById("unsub-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const form = ev.target;
  const note = document.getElementById("unsub-note");
  const button = form.querySelector("button");
  button.disabled = true;
  const show = (kind, message) => {
    note.hidden = false;
    note.className = "notice " + kind;
    note.textContent = message;
    note.focus();
    note.scrollIntoView({ behavior: "smooth", block: "center" });
  };
  try {
    if (window.ccBotCheck) { try { await window.ccBotCheck(form); } catch (err) {} }
    const res = await fetch("/api/unsubscribe-request", { method: "POST", body: new FormData(form), headers: { accept: "text/html" } });
    const text = (await res.text()).replace(/<[^>]+>/g, " ").replace(/\\s+/g, " ").trim();
    if (res.ok) {
      show("ok", "Check your email for a one-click unsubscribe link. You stay on the list until you open it.");
      form.reset();
      Array.from(form.elements).forEach((el) => { el.disabled = true; });
      return;
    }
    button.disabled = false;
    if (window.ccBotReset) window.ccBotReset(form);
    show("err", text.slice(0, 240) || "Something went wrong. Please try again.");
  } catch (err) {
    button.disabled = false;
    show("err", "Something went wrong. Please try again.");
  }
});
</script>""",
 head='<meta name="robots" content="noindex,follow">')
# Listed in the sitemap only. Not added to the nav, footer or llms.txt. The address and the sitemap are the ways in.
_trip_desc = "This page is a waitlist only. Nobody is charged, and joining does not create a booking or a subscription."
_trip_ld = {"@context": "https://schema.org", "@type": "WebPage", "name": "Trip Check waitlist",
            "url": SITE + "/trip-check/", "description": _trip_desc, "inLanguage": "en-AU",
            "isPartOf": {"@type": "WebSite", "name": "CampConditions.au", "url": SITE + "/"}}
page("/trip-check/", "Trip Check waitlist | CampConditions.au",
     _trip_desc,
     """<h1>Trip Check waitlist</h1>
<p>Trip Check is a planned add-on for CampConditions.au. You would enter the camps or towns you plan to stay at, and the dates, and we would check each night against the same closure data we already publish. You would get a printable trip pack, and an email if a camp on your dates changes status before or during the trip. You can edit the trip with a private link if your dates or stops change.</p>
<p>This page is a waitlist only. Nobody is charged, and joining does not create a booking or a subscription.</p>
<p>The weekly digest stays free.</p>
<p>Trip Check would cover camps in Victoria, New South Wales, Queensland, South Australia, Tasmania, Western Australia and the Northern Territory.</p>
<p>Planned prices (these are planned, not a charge):</p>
<ul>
<li>Single trip: A$4.99 per trip</li>
<li>Season pass: A$24.99 a year</li>
<li>Founding offer for everyone on this waitlist and current digest subscribers: A$14.99 for the first year</li>
</ul>
<form class="signup box trip-form" action="/api/trip-check-waitlist" method="post" data-bot-check="1">
<div class="sr-only" aria-hidden="true"><input id="trip-company" type="text" name="company" tabindex="-1" autocomplete="off" value=""></div>
<label for="trip-email">Email</label>
<div class="signup-row"><input id="trip-email" type="email" name="email" required autocomplete="email" placeholder="you@example.com"></div>
<label for="trip-name">First name</label>
<div class="signup-row"><input id="trip-name" type="text" name="first_name" autocomplete="given-name" maxlength="80"></div>
<fieldset>
<legend>Which states are you interested in?</legend>
<p class="muted">(interest only, this does not sign you up to the digest)</p>
<label class="state-choice"><input type="checkbox" name="states" value="vic"> VIC</label>
<label class="state-choice"><input type="checkbox" name="states" value="nsw"> NSW</label>
<label class="state-choice"><input type="checkbox" name="states" value="qld"> QLD</label>
<label class="state-choice"><input type="checkbox" name="states" value="sa"> SA</label>
<label class="state-choice"><input type="checkbox" name="states" value="tas"> TAS</label>
<label class="state-choice"><input type="checkbox" name="states" value="wa"> WA</label>
<label class="state-choice"><input type="checkbox" name="states" value="nt"> NT</label>
</fieldset>
<label class="consent"><input type="checkbox" name="consent" value="yes" required> I understand this is a waitlist, not a purchase. CampConditions.au can email me at this address about Trip Check. I can ask to be removed at any time.</label>
<button type="submit">Join the waitlist</button>
</form>""",
     [_trip_ld],
     head="""<style>
.trip-form input[type=email],.trip-form input[type=text]{width:100%;font-size:1.05rem;padding:.85rem .9rem;min-height:48px}
.trip-form .signup-row{margin:0 0 .85rem}
.trip-form fieldset{border:0;margin:.9rem 0 .2rem;padding:0}
.trip-form legend{font-weight:700;padding:0}
.trip-form .state-choice{display:inline-flex;align-items:center;gap:.35rem;font-weight:700;min-height:44px;margin:0 .85rem .15rem 0}
.trip-form .state-choice input,.trip-form .consent input{width:1.15rem;height:1.15rem;margin:0}
.trip-form .consent{display:flex;align-items:flex-start;gap:.55rem;font-weight:400;margin:1rem 0}
.trip-form .consent input{margin:.35rem 0 0;flex:0 0 auto}
.trip-form button{font-weight:700;min-height:48px;padding:.85rem 1.25rem}
</style>""")
if not TRIP_CHECK_ENABLED:
    # Shelved: the page above is built as before, then left out of the published site.
    shutil.rmtree(os.path.join(OUT, "trip-check"), ignore_errors=True)
REPORT_PAGE_JS = r"""<script>
(function () {
  var params = new URLSearchParams(location.search);
  function one(value, max) {
    return String(value || "").replace(/\s+/g, " ").trim().slice(0, max);
  }
  function line(label, value, max) {
    var text = one(value, max);
    return text ? label + ": " + text : label + ":";
  }
  var slug = params.get("camp") || "";
  var given = params.get("name") || "";
  var name = one(given, 120) || one(String(slug).replace(/-/g, " "), 120);
  var visited = one(params.get("visited"), 40);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(visited)) visited = "";
  var who = one(params.get("by"), 40);
  var state = one(params.get("state"), 12);
  var campPage = one(params.get("page"), 160);
  var subject = name ? "Camp conditions report: " + name : "Camp conditions report";
  var lines = [
    "Camp: " + name,
    line("Date visited", visited, 40),
    line("How full", params.get("full"), 80),
    line("Road access", params.get("access"), 80),
    line("Notes", params.get("notes"), 500)
  ];
  if (who) lines.push("Name: " + who);
  if (state === "vic" || state === "nsw" || state === "qld") lines.push("State: " + state);
  if (/^\/(vic|nsw|qld)\/camp\/[a-z0-9-]+\/$/.test(campPage)) lines.push("Page: " + campPage);
  var link = document.getElementById("report-mail");
  if (link) link.href = "mailto:campconditions@outlook.com?subject=" + encodeURIComponent(subject) + "&body=" + encodeURIComponent(lines.join("\n") + "\n");
  var summary = document.getElementById("report-camp");
  if (summary && name) {
    var shown = ["Camp: " + name];
    var full = one(params.get("full"), 80);
    var access = one(params.get("access"), 80);
    var notes = one(params.get("notes"), 500);
    if (visited) shown.push("Date visited: " + visited);
    if (full) shown.push("How full: " + full);
    if (access) shown.push("Road access: " + access);
    if (notes) shown.push("Notes: " + notes);
    if (who) shown.push("Name: " + who);
    summary.textContent = shown.join("\n");
  }
})();
</script>"""
page("/report/", "Report campground conditions | CampConditions.au", "Email campconditions@outlook.com with what you saw: how full, access, water, coverage.",
 """<p><a class="back-map" href="/">← Back to map</a></p><h1>Report conditions</h1>
<p>This page does not store a report and it has no form to submit. It opens an email to <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a> with the camp name filled in when you opened a camp's report link, and with the date, how full, road access and notes when you used the form on a camp page. The message is sent only when you send that email.</p>
<p id="report-camp" class="muted"></p>
<p><a class="btn" id="report-mail" href="mailto:campconditions@outlook.com?subject=Camp%20conditions%20report&amp;body=Camp%3A%0ADate%20visited%3A%0AHow%20full%3A%0ARoad%20access%3A%0ANotes%3A%0A">Email a report</a></p>
""" + REPORT_PAGE_JS)
def about_body():
    lead = COPY["about_lead"]
    roads = f"<p>{COPY['about_roads']}</p>"
    sources = f"<h2>Sources</h2><p>{e(CREDIT)}</p><ul>{COPY['about_sources']}</ul><p>{COPY['about_tail']}</p>"
    safety = SAFETY
    if len(statecfg.enabled()) > 1:
        lead = 'CampConditions.au is a free digest of campground conditions in Victoria and New South Wales, built for motorhomers, caravanners and campers by the team behind the YouTube channel <a href="https://www.youtube.com/@OptimumQuestforBigThings">Optimum Quest for Big Things</a>.'
        nsw = statecfg.by_slug("nsw")
        nsw_copy = nsw.get("copy") or {}
        # Each state's warning stays. A box that never names the state gets a label.
        safety = "".join(seo.about_warning(state) for state in statecfg.enabled())
        roads += '<p>Every New South Wales camp page has a Check Live Traffic NSW button. It opens <a href="https://www.livetraffic.com/">Live Traffic NSW</a>. Road-closure data is not copied onto this site.</p>'
        sources = (
            '<h2>Sources</h2><h3 id="vic-sources">Victoria</h3><p>' + e(CREDIT) + "</p><ul>" + COPY["about_sources"] + "</ul>"
            + (COPY.get("footer_attribution") or "") + "<p>" + COPY["about_tail"] + "</p>"
            + '<h3 id="nsw-sources">New South Wales</h3><ul>' + (nsw_copy.get("about_sources") or "")
            + '<li>Live Traffic NSW (<a href="https://www.livetraffic.com/">livetraffic.com</a>) is linked from New South Wales camp pages. Road-closure data is not copied onto this site.</li></ul>'
            + (nsw_copy.get("footer_attribution") or "") + "<p>" + (nsw_copy.get("about_tail") or "") + "</p>"
        )
        if _qld_enabled():
            qld_copy = statecfg.by_slug("qld").get("copy") or {}
            roads += "<p>" + (qld_copy.get("about_roads") or "") + " Road-closure data is not copied onto this site.</p>"
            sources += ('<h3 id="qld-sources">Queensland</h3><ul>' + (qld_copy.get("about_sources") or "") + "</ul>"
                        + (qld_copy.get("footer_attribution") or "") + "<p>" + (qld_copy.get("about_tail") or "") + "</p>")
        if _sa_enabled():
            lead = lead.replace(
                "in Victoria and New South Wales",
                "in Victoria, New South Wales, Queensland and South Australia",
            )
            sa_copy = statecfg.by_slug("sa").get("copy") or {}
            roads += "<p>" + (sa_copy.get("directions_note") or "Check the SA Country Fire Service and official road conditions before you travel.") + "</p>"
            sources += ('<h3 id="sa-sources">South Australia</h3><ul>' + (sa_copy.get("about_sources") or "") + "</ul>"
                        + "<p>" + (sa_copy.get("about_tail") or "") + "</p>")
        if _tas_enabled():
            lead = lead.replace(
                "in Victoria, New South Wales, Queensland and South Australia",
                "in Victoria, New South Wales, Queensland, South Australia and Tasmania",
            )
            tas_copy = statecfg.by_slug("tas").get("copy") or {}
            roads += "<p>" + (tas_copy.get("directions_note") or "Check the Tasmania Fire Service, TasALERT and Tasmanian roadworks before you travel.") + "</p>"
            sources += ('<h3 id="tas-sources">Tasmania</h3><ul>' + (tas_copy.get("about_sources") or "") + "</ul>"
                        + "<p>" + (tas_copy.get("about_tail") or "") + "</p>")
        if any(state["slug"] == "wa" for state in statecfg.page_states()):
            # Only when WA is enabled, or in a local preview written outside dist.
            wa_copy = statecfg.by_slug("wa").get("copy") or {}
            wa_sources = '<h3 id="wa-sources">Western Australia</h3><ul>' + (wa_copy.get("about_sources") or "") + "</ul>"
        else:
            wa_sources = ""
        if any(state["slug"] == "nt" for state in statecfg.enabled()):
            lead = lead.replace(
                "South Australia and Tasmania",
                "South Australia, Tasmania and the Northern Territory",
            )
        if any(state["slug"] == "wa" for state in statecfg.enabled()):
            lead = lead.replace(
                "South Australia, Tasmania and the Northern Territory",
                "South Australia, Tasmania, the Northern Territory and Western Australia",
            )
            nt_copy = statecfg.by_slug("nt").get("copy") or {}
            sources += ('<h3 id="nt-sources">Northern Territory</h3><p>' + e(statecfg.by_slug("nt").get("credit") or "") + "</p><ul>" + (nt_copy.get("about_sources") or "") + "</ul>"
                        + "<p>" + (nt_copy.get("about_tail") or "") + "</p>")
        sources += wa_sources
    lead += " CampConditions.au is run by Camp Conditions, a registered Australian business name."
    about_body.plain = plain_fragment(lead)
    lead = link_plain_state_names(lead)
    return f"""<h1>{lead}</h1><p>Feedback, corrections or questions? Email us at <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>.</p>{SMALL_PRINT_HTML}<p>Common questions are on the <a href="/faq/">FAQ</a>. Sources, update times and coverage are on <a href="/about-the-data/">About the data</a>. This weekend's closures are on <a href="/closures-this-weekend/">Closures this weekend</a>.</p>{safety}
<h2>Add to your home screen</h2><p>On an iPhone or iPad, open this site in Safari, tap Share, then Add to Home Screen. The icon opens CampConditions full screen. Tap Refresh under the header for the latest camp status.</p><p>On an Android phone, open this site in Chrome, tap the menu ⋮, then Add to Home screen or Install app.</p>
<h2>Nearby toilets</h2><p>Every camp page has a Find nearby toilets button. It opens the <a href="https://toiletmap.gov.au/">National Public Toilet Map</a>, an Australian Government site.</p>{roads}
{sources}"""
_about_html = about_body()
page("/about/", about_title(about_body.plain), about_body.plain, _about_html)
privacy_who = COPY["privacy_who"]
if len(statecfg.enabled()) > 1:
    privacy_who = 'CampConditions.au is operated by Camp Conditions (ABN 35 589 319 392), a registered business name. We publish a free weekly digest of campground conditions for Victoria and New South Wales. Contact us at <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>.'
    if _signup_open("sa") and _signup_open("tas") and _signup_open("wa") and _signup_open("nt"):
        privacy_who = 'CampConditions.au is operated by Camp Conditions (ABN 35 589 319 392), a registered business name. We publish a free weekly digest of campground conditions for Victoria, New South Wales, Northern Territory, Queensland, South Australia, Tasmania and Western Australia. Contact us at <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>.'
    elif _signup_open("sa") and _signup_open("tas") and _signup_open("wa"):
        privacy_who = 'CampConditions.au is operated by Camp Conditions (ABN 35 589 319 392), a registered business name. We publish a free weekly digest of campground conditions for Victoria, New South Wales, Queensland, South Australia, Tasmania and Western Australia. Contact us at <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>.'
    elif _signup_open("sa") and _signup_open("tas"):
        privacy_who = 'CampConditions.au is operated by Camp Conditions (ABN 35 589 319 392), a registered business name. We publish a free weekly digest of campground conditions for Victoria, New South Wales, Queensland, South Australia and Tasmania. Contact us at <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>.'
# Policy text follows Lex's legal review of 25 Nov 2026 (section 5.4), trimmed to what the
# site and the consent-retention job actually record. Change this date when the text changes.
privacy_date = "2 December 2026" if _signup_open("nt") else ("1 December 2026" if _signup_open("wa") else "27 November 2026")
page("/privacy/", "Privacy | CampConditions.au", "How CampConditions.au handles your email address and other personal information.",
 f"<h1>Privacy</h1><p>Last updated {privacy_date}.</p>\n<h2>Who we are</h2><p>{privacy_who}</p>\n{SMALL_PRINT_HTML}\n" + """<h2>What we collect</h2><p>If you subscribe to the digest: nothing is stored until you click the confirmation link. Then we keep your email address, the states you choose, and the date and time you confirmed. If you unsubscribe, we record the date we first see that you have unsubscribed. We don't record your IP address with your subscription.</p>
<p>If you join the Trip Check waitlist: your email address, first name, the states you're interested in, and the date and time you confirmed.</p>
<p>If you email us a camper report: your email address and anything in the report, including your name if you give it.</p>
<p>If you leave a tip: Stripe collects your payment details. We receive your name, email address, country and the amount, plus your card type and last four digits, but never your full card number. If you pay with Link, Zip or Klarna, that service also handles your details under its own privacy policy.</p>
<p>Our emails don't track opens or clicks. We don't use tracking cookies. Cloudflare, which hosts this site, may log technical data such as IP addresses for security, and our analytics don't use cookies.</p>
<h2>Why we collect it</h2><p>To send the emails you asked for, run the waitlist, check and publish camper reports, process tips, keep the site secure and meet our legal obligations, including proving that you agreed to our emails.</p>
<h2>Who we share it with</h2><p>Only the services we use to run CampConditions: Resend (email delivery and our subscriber list; emails are sent from Japan and account data is stored in the United States), Cloudflare (hosting and analytics), Stripe (payments), Microsoft Outlook (our inbox, including camper report emails) and Google Drive (business records, including any backup of the subscriber list). These providers may store data outside Australia, including in Japan and the United States. We don't sell, rent or swap your personal information. If you send a camper report, we publish the report and, if you give it, your first name and initial, but never your email address.</p>
<h2>Double opt-in</h2><p>Signing up is double opt-in. We email you a confirmation link, and you are not on the list until you click it.</p>
<h2>Unsubscribe, access, correction and deletion</h2><p id="unsubscribe">Every email includes an unsubscribe link. You can unsubscribe any time with the link in any email or on our <a href="/unsubscribe/">unsubscribe page</a>; it takes effect immediately. To leave the waitlist, have a report removed, or ask for access, correction or deletion, email <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>.</p>
<h2>How long we keep it</h2><p>We keep your email address while you are subscribed. We delete your email address and preferences within 30 days after you unsubscribe or ask us to delete them, including from any backup copies of the list. We keep two limited records. First, a coded version of your email address (a keyed hash) on our do-not-email list, so we don't email you again by mistake. Second, a record of when you confirmed and when you stopped our emails, linked only to that keyed hash. We keep the consent record for 6 years after the last email we sent you, because that's how long Australia's spam regulator (ACMA) has to start court action under the Spam Act 2003, and then delete it automatically.</p>
<p>We delete camper report emails within 12 months and take published reports down after 12 months, or sooner if you ask. We keep tip records for as long as tax law requires.</p>
<h2>Complaints</h2><p>If you have a complaint, email us. You can also contact the Office of the Australian Information Commissioner (OAIC) at <a href="https://www.oaic.gov.au/">oaic.gov.au</a>.</p>
<h2>Changes to this policy</h2><p>If we change this policy, we will update this page and the date at the top.</p>""")
def terms_body():
    """Restate the disclaimers already on the site. No extra legal claims."""
    parts = ["<h1>Terms of use</h1>", "<p>Last updated 27 October 2026.</p>",
             "<p>Conditions change quickly. Information on CampConditions.au is provided as is, without warranty.</p>"]
    for state in statecfg.enabled():
        disc = (state.get("copy") or {}).get("feed_disclaimer") or ""
        if disc:
            parts.append(f"<p><strong>{e(state['name'])}.</strong> {e(disc)}</p>")
    parts.append("<p>Check the official sources linked on each page before you travel. In an emergency call 000.</p>")
    parts.append('<p>Questions: <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>. The <a href="/privacy/">privacy page</a> covers the email list.</p>')
    return "".join(parts)
page("/terms/", "Terms of use | CampConditions.au", "How to use CampConditions.au. Not an official warning service.", terms_body())

# Feeds & SEO files
bind(primary)
home_camps = by_state[primary["slug"]]
attribution = []
for state in statecfg.enabled():
    credit = state.get("credit") or ""
    extra = (state.get("copy") or {}).get("feed_attribution_extra") or ""
    if credit and credit not in attribution:
        attribution.append(credit)
    if extra and extra not in attribution:
        attribution.append(extra)
    for line in (state.get("copy") or {}).get("status_credits") or []:
        if line and line not in attribution:
            attribution.append(line)
if len(statecfg.enabled()) > 1:
    feed_region = names + ", Australia"
    feed_disclaimer = " ".join(
        f"{state['name']}: {(state.get('copy') or {}).get('feed_disclaimer') or ''}".strip()
        for state in statecfg.enabled()
        if (state.get("copy") or {}).get("feed_disclaimer")
    )
else:
    feed_region = COPY["feed_region"]
    feed_disclaimer = COPY["feed_disclaimer"]
def status_camp(c):
    row = {k: c[k] for k in ("slug", "name", "region", "lat", "lon", "status", "closure", "nearby_closures", "source", "category", "needs_review")}
    if c.get("status_label"):
        row["status_label"] = c["status_label"]
    if c.get("notice_status"):
        row["notice_status"] = c["notice_status"]
    row["url"] = f"{SITE}{camp_url(c)}"
    upcoming = c.get("upcoming_closure")
    if upcoming:
        flagged = dict(upcoming)
        flagged["upcoming"] = True
        row["upcoming_closure"] = flagged
    return row
feed = {"name": "CampConditions.au status feed", "region": feed_region, "generated": NOW.isoformat(),
        "attribution": attribution,
        "disclaimer": feed_disclaimer, "sources": SRC,
        "camps": [status_camp(c) for c in camps]}
if ALERTS_UPDATED:
    # When each state's park alerts were last updated by the agency.
    feed["alerts_updated"] = {slug: info.get("updated") or None for slug, info in ALERTS_UPDATED.items()}
import quarantine
# Camps handled by quarantine in this build. scripts/test.py decides whether there are
# too many to deploy and lists them in the job summary.
quarantine.write_log(os.path.join(ROOT, "data", "quarantine.json"), QUARANTINE, NOW.isoformat())
feed["quarantine"] = quarantine.feed_block(QUARANTINE)
feed["closure_warnings"] = closure_guard(camps)
json.dump(feed, open(os.path.join(OUT, "status.json"), "w"), ensure_ascii=False, indent=1)
# --- Shared info pages: FAQ, About the data, Closures this weekend ---
# Text here restates the state configs and the build workflow. No values are invented:
# counts come from this build and closure dates from the official records.
UPDATE_CADENCE = ("The site is rebuilt from the official sources about every three hours, with extra builds at about 10am and 2pm "
                  "Melbourne time during daylight saving (AEDT), when many NPWS closures start or end. OpenStreetMap campgrounds and towns are refreshed weekly. "
                  "Each page shows when it was built. A browser with JavaScript also compares a notice's start and end with the clock when you open the page, "
                  "so a closure can change from upcoming to closed, or from closed to ended, between builds. Without JavaScript, the label stays as it was at the last build.")
INFO_LINKS = '<p class="muted">See also: <a href="/faq/">FAQ</a> · <a href="/about-the-data/">About the data</a> · <a href="/closures-this-weekend/">Closures this weekend</a> · <a href="/about/">About</a></p>'
def _enabled_names():
    """'Victoria, New South Wales, Queensland, South Australia and Tasmania' from the enabled configs."""
    names = [state["name"] for state in statecfg.enabled()]
    if len(names) <= 1:
        return names[0] if names else ""
    return ", ".join(names[:-1]) + " and " + names[-1]
def faq_items():
    """General questions first, then each state's approved FAQ copy."""
    items = [
        ("What is CampConditions.au?",
         "CampConditions.au is a free site that shows campground conditions and closures for " + _enabled_names() + ", built for motorhomers, caravanners and campers. "
         "It is not an official warning service."),
        ("Where does the information come from?",
         "Victoria: DataVic Recreation Sites and Explore Outdoors (DEECA), Parks Victoria / DEECA MapShare closures and CFA fire danger ratings. "
         "New South Wales: the NPWS Visitor Area layer, the NPWS alerts and closures data and NSW RFS fire danger ratings. "
         + ("Northern Territory: campground names and locations from the NT Parks booking system, with links to NT Fire and Rescue. " if _nt_enabled() else "")
         + ("Queensland: QPWS camping grounds from the QSpatial tourist points layer, the QPWS park alerts RSS and Bureau of Meteorology fire danger ratings. " if _qld_enabled() else "")
         + ("South Australia: Parks SA campgrounds and notices, council and community camps, and the SA Country Fire Service ratings page linked from each camp. " if _sa_enabled() else "")
         + ("Tasmania: Parks and Wildlife Service campgrounds, camps outside reserves, and links to the Tasmania Fire Service and TasALERT. " if _tas_enabled() else "")
         + ("Western Australia: council-checked OpenStreetMap camps, Main Roads 24-hour rest areas and Main Roads road closures, with links to EmergencyWA. " if _wa_enabled() else "")
         + "Extra campgrounds come from OpenStreetMap. The About the data page lists every source."),
        ("How often is the site updated?", UPDATE_CADENCE),
        ("What do Closed, Check conditions and No known issues mean?",
         "Closed means an official source records a closure for that campground. Check conditions means there is no closure on record, "
         "but the site cannot confirm the camp is open, so check the official source before you go. Do not treat Check conditions as open. "
         "No known issues means the official Victorian record shows no closure. OpenStreetMap campgrounds are not in the closure feeds, so their pages say to check with the operator, and showgrounds say to call first."),
        ("Why does a camp show an upcoming closure but not Closed?",
         "A closure that starts later is shown as an upcoming closure with its start and reopening dates. The camp is marked Closed once the closure has started. "
         "NPWS times such as 2pm are taken into account."),
        ("Does the site show bushfire, flood or other emergency warnings?",
         "No. Incident warnings are linked, not republished. Check VicEmergency in Victoria, NSW Rural Fire Service and NSW SES in New South Wales, "
         + ("NT Fire and Rescue in the Northern Territory, " if _nt_enabled() else "")
         + ("the Queensland Fire Department and QLDTraffic in Queensland, " if _qld_enabled() else "")
         + ("the SA Country Fire Service in South Australia, " if _sa_enabled() else "")
         + ("the Tasmania Fire Service and TasALERT in Tasmania, " if _tas_enabled() else "")
         + ("EmergencyWA in Western Australia, " if _wa_enabled() else "")
         + "and the Bureau of Meteorology before you travel. In an emergency call 000."),
        ("Which camps are closed this weekend?",
         "The Closures this weekend page lists every camp with a recorded closure over the coming Saturday and Sunday, and closures that start during the weekend. It is rebuilt with the rest of the site."),
        ("Something is wrong or missing. How do I tell you?",
         "Use the Report conditions page, or email campconditions@outlook.com. Reports are checked against the official sources before anything changes."),
        ("Is there an email digest?",
         "Yes. The free weekly digest covers what's closed, which roads are shut and what campers are reporting. Signing up is double opt-in, and every email has an unsubscribe link."),
        ("Is the data available as a feed?",
         "Yes. status.json lists every campground's status, closure dates, sources and attribution. llms.txt summarises the site for AI tools."),
    ]
    for state in statecfg.enabled():
        for item in (state.get("copy") or {}).get("faq") or []:
            if item.get("q") and item.get("a"):
                items.append((item["q"], item["a"]))
    return items
def faq_page():
    items = faq_items()
    rows = "".join(f"<h2>{e(q)}</h2><p>{e(a)}</p>" for q, a in items)
    links = ('<p>More: <a href="/about-the-data/">About the data</a> · <a href="/closures-this-weekend/">Closures this weekend</a> · '
             '<a href="/report/">Report conditions</a> · <a href="/status.json">status.json</a> · <a href="/llms.txt">llms.txt</a></p>')
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": "en-AU", "url": SITE + "/faq/",
              "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items]}
    page("/faq/", "FAQ | CampConditions.au", "Common questions about CampConditions.au: sources, update times, what each status means and where to find warnings.",
         f"<h1>Frequently asked questions</h1>{rows}{links}",
         [faq_ld, crumbs([("Home", "/"), ("FAQ", "/faq/")])])
faq_page()
def data_page():
    rows, sections = [], []
    for state in statecfg.enabled():
        bind(state)
        rows_state = by_state[state["slug"]]
        n_osm = sum(c.get("source") == "osm" for c in rows_state)
        official = len(rows_state) - n_osm
        rows.append(f'<tr><th scope="row"><a href="/{SLUG}/">{e(state["name"])}</a></th><td>{len(rows_state)}</td><td>{official}</td><td>{n_osm}</td>'
                    f'<td>{sum(c["status"] == "closed" for c in rows_state)}</td><td>{sum(c["status"] == "check" for c in rows_state)}</td><td>{len(REGIONS)}</td></tr>')
        info = ALERTS_UPDATED.get(state["slug"]) or {}
        updated = feed_date(info.get("updated")) if info.get("updated") else ""
        alerts = f'<p class="muted">{e(info.get("label") or "Park alerts")} last updated by the agency {e(updated)}.</p>' if updated else ""
        sections.append(f'<h2 id="{SLUG}">{e(state["name"])}</h2><p>{e(CREDIT)}</p><ul>{COPY["about_sources"]}</ul>'
                        f'{COPY.get("footer_attribution") or ""}<p>{COPY["about_tail"]}</p>{alerts}'
                        f'<p><strong>Regions:</strong> ' + " · ".join(f'<a href="/{SLUG}/{k}/">{e(n)}</a>' for k, (n, _) in REGIONS.items()) + "</p>")
    bind(primary)
    def source_when(info):
        when = feed_date(info.get("fetched")) or ""
        if info.get("snapshot"):
            return (when + " (saved snapshot)") if when else "Saved snapshot"
        return when
    source_rows = "".join(
        f'<tr><td>{e(key)}</td><td>{"Yes" if info.get("ok") else "No"}</td><td>{e(source_when(info))}</td></tr>'
        for key, info in sorted(SRC.items()) if isinstance(info, dict))
    body = f"""<h1>About the data</h1>
<p>CampConditions.au uses official government data for campground details and closures in {e(_enabled_names())}, with extra campgrounds from OpenStreetMap. It is not an official warning service. Values a source does not provide are left blank.</p>
<h2>Coverage</h2>
<div class="table-wrap"><table><thead><tr><th scope="col">State</th><th scope="col">Campgrounds</th><th scope="col">Official records</th><th scope="col">OpenStreetMap</th><th scope="col">Closed now</th><th scope="col">Check conditions</th><th scope="col">Regions</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<p class="muted">Counts are from this build, {e(STAMP)}.</p>
<h2>Update cadence</h2><p>{e(UPDATE_CADENCE)}</p>
<p>A camp is marked Closed only where an official source records a closure. A closure that starts later is shown as an upcoming closure until it starts. Do not treat Check conditions as open.</p>
{"".join(sections)}
<h2>Source status for this build</h2><p class="muted">Whether each source was read in this build. The same details are in <a href="/status.json">status.json</a>.</p>
<div class="table-wrap"><table><thead><tr><th scope="col">Source</th><th scope="col">Read</th><th scope="col">Fetched</th></tr></thead><tbody>{source_rows}</tbody></table></div>
<h2>Warnings</h2><p>Incident warnings are linked, not republished. Check <a href="https://emergency.vic.gov.au/">VicEmergency</a>, the <a href="https://www.rfs.nsw.gov.au/">NSW Rural Fire Service</a>, <a href="https://www.ses.nsw.gov.au/">NSW SES</a> and the <a href="https://www.bom.gov.au/weather-and-climate/warnings-and-alerts">Bureau of Meteorology</a> before you travel. In an emergency call 000.</p>
{INFO_LINKS}"""
    dataset = {"@context": "https://schema.org", "@type": "Dataset", "name": "CampConditions.au campground status", "url": SITE + "/about-the-data/",
               "description": "Campground status and closures for " + _enabled_names() + ", Australia, from official sources and OpenStreetMap.",
               "inLanguage": "en-AU", "dateModified": NOW.isoformat(),
               "creator": {"@type": "Organization", "name": "CampConditions.au", "url": SITE + "/", "sameAs": list(ORG_SAME_AS)},
               "license": SITE + "/about-the-data/", "spatialCoverage": [{"@type": "Place", "name": s["name"] + ", Australia"} for s in statecfg.enabled()],
               "creditText": " ".join(attribution) if isinstance(attribution, list) else str(attribution),
               "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/status.json"}]}
    page("/about-the-data/", "About the data | CampConditions.au", "Sources, update times and coverage for " + _enabled_names() + " campground conditions on CampConditions.au.",
         body, [dataset, crumbs([("Home", "/"), ("About the data", "/about-the-data/")])])
data_page()
def status_feed_dataset():
    """Dataset for /status.json. Sources and cadence are the ones this build uses.

    The feed mixes source licences, so license points at the site Terms of use
    rather than a single open licence. Attribution stays on /about-the-data/.
    The source sentence is the one already used on the FAQ, not a new claim.
    """
    sources = (
        "Victoria: DataVic Recreation Sites and Explore Outdoors (DEECA), Parks Victoria / DEECA MapShare closures and CFA fire danger ratings. "
        "New South Wales: the NPWS Visitor Area layer, the NPWS alerts and closures data and NSW RFS fire danger ratings. "
        + ("Queensland: QPWS camping grounds from the QSpatial tourist points layer, the QPWS park alerts RSS and Bureau of Meteorology fire danger ratings. " if _qld_enabled() else "")
        + ("South Australia: Parks SA campgrounds and notices, council and community camps, and the SA Country Fire Service ratings page linked from each camp. " if _sa_enabled() else "")
        + ("Tasmania: Parks and Wildlife Service campgrounds, camps outside reserves, and links to the Tasmania Fire Service and TasALERT. " if _tas_enabled() else "")
        + "Extra campgrounds come from OpenStreetMap."
    )
    description = re.sub(r"\s+", " ", " ".join([
        "Machine-readable campground status for " + _enabled_names() + ".",
        sources,
        UPDATE_CADENCE,
        "Attribution for each source is on " + SITE + "/about-the-data/.",
    ])).strip()
    return {
        "@context": "https://schema.org",
        "@type": "Dataset",
        "name": "CampConditions.au status feed",
        "url": SITE + "/status.json",
        "description": description,
        "inLanguage": "en-AU",
        "isAccessibleForFree": True,
        "dateModified": NOW.isoformat(),
        "creator": {"@type": "Organization", "name": "CampConditions.au", "url": SITE + "/", "sameAs": list(ORG_SAME_AS)},
        "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE + "/status.json"}],
        "usageInfo": SITE + "/about-the-data/",
        "license": SITE + "/terms/",
        "creditText": "Attribution for each source is on " + SITE + "/about-the-data/.",
    }
def insert_jsonld(url_path, blocks):
    if url_path == "/":
        fp = os.path.join(OUT, "index.html")
    elif url_path.endswith("/"):
        fp = os.path.join(OUT, url_path.strip("/"), "index.html")
    else:
        fp = os.path.join(OUT, url_path.lstrip("/"))
    html_text = open(fp, encoding="utf-8").read()
    snippet = "".join(ld(block) for block in blocks)
    if snippet in html_text:
        return
    updated = html_text.replace("</head>", snippet + "</head>", 1)
    if updated == html_text:
        raise SystemExit("JSON-LD insert failed: " + url_path)
    open(fp, "w", encoding="utf-8").write(updated)
insert_jsonld("/", [status_feed_dataset()])
insert_jsonld("/about/", [
    {"@context": "https://schema.org", "@type": "Organization", "name": "CampConditions.au", "url": SITE + "/", "sameAs": list(ORG_SAME_AS)},
    status_feed_dataset(),
])
insert_jsonld("/about-the-data/", [status_feed_dataset()])
def weekend_window(now):
    """This Saturday 00:00 to Monday 00:00 (Melbourne) on a weekend, otherwise the next one.
    The window never starts before now, so a closure that already ended is left out."""
    today = now.date()
    sat = today - dt.timedelta(days=today.weekday() - 5) if today.weekday() >= 5 else today + dt.timedelta(days=5 - today.weekday())
    start = dt.datetime.combine(sat, dt.time(0, 0), tzinfo=now.tzinfo)
    end = start + dt.timedelta(days=2)
    return sat, max(start, now), end
def record_at(day, clock, instant=None):
    """A record's day and optional HH:MM as a Melbourne datetime. None when there is no day.

    An absolute instant (the time the notice printed, with its offset) wins, so a
    9pm Adelaide end is not read as 9pm Melbourne.
    """
    if instant:
        try:
            when = dt.datetime.fromisoformat(str(instant))
        except ValueError:
            when = None
        if when is not None:
            if when.tzinfo is None:
                when = when.replace(tzinfo=NOW.tzinfo)
            return when
    try:
        when = dt.date.fromisoformat(str(day or "")[:10])
    except ValueError:
        return None
    hour, minute = 0, 0
    match = re.fullmatch(r"(\d{2}):(\d{2})", str(clock or ""))
    if match:
        hour, minute = int(match.group(1)), int(match.group(2))
    return dt.datetime.combine(when, dt.time(hour, minute), tzinfo=NOW.tzinfo)
def weekend_rows(now=None):
    """(state, camp, record, upcoming) for each closure in force during the weekend window."""
    now = now or NOW
    sat, win_start, win_end = weekend_window(now)
    out = []
    for state in statecfg.enabled():
        for c in by_state[state["slug"]]:
            rec = c.get("closure") or c.get("upcoming_closure") or {}
            if rec.get("closed_days") and not {5, 6} & set(rec["closed_days"]):
                # Weekly closure that leaves the camp open at weekends (Flea Creek).
                continue
            if c.get("status") == "closed":
                rec = c.get("closure") or {}
                ends = record_at(rec.get("reopen"), rec.get("reopen_time"), rec.get("reopen_instant"))
                if ends is None or ends > win_start or rec.get("outdated"):
                    out.append((state, c, rec, False))
            elif c.get("upcoming_closure"):
                rec = c["upcoming_closure"]
                starts = record_at(rec.get("start"), rec.get("start_time"), rec.get("start_instant"))
                ends = record_at(rec.get("reopen"), rec.get("reopen_time"), rec.get("reopen_instant"))
                if starts is not None and starts < win_end and (ends is None or ends > win_start):
                    out.append((state, c, rec, True))
    return sat, out
def weekend_page():
    sat, rows = weekend_rows()
    sun = sat + dt.timedelta(days=1)
    span = f"Saturday {sat.day} {sat:%B} – Sunday {sun.day} {sun:%B %Y}" if sat.month != sun.month else f"Saturday {sat.day} – Sunday {sun.day} {sun:%B %Y}"
    n_closed = sum(not up for _, _, _, up in rows)
    n_up = len(rows) - n_closed
    parts, items = [], []
    for state in statecfg.enabled():
        bind(state)
        mine = [(c, rec, up) for s, c, rec, up in rows if s["slug"] == state["slug"]]
        parts.append(f'<h2 id="{SLUG}"><a href="/{SLUG}/">{e(state["name"])}</a> ({len(mine)})</h2>')
        if not mine:
            parts.append("<p>No campground closures are recorded for this weekend.</p>")
            continue
        groups = [(key, name) for key, (name, _) in REGIONS.items()]
        if any(r[0].get("region") not in REGIONS for r in mine):
            groups.append((None, "Other areas"))
        for key, name in groups:
            here = sorted([r for r in mine if (r[0].get("region") not in REGIONS if key is None else r[0].get("region") == key)], key=lambda r: r[0]["name"].lower())
            if not here:
                continue
            lis = []
            for c, rec, up in here:
                wording = str(rec.get("desc") or rec.get("reason") or "").strip()
                if len(wording) > 220:
                    wording = wording[:217].rsplit(" ", 1)[0] + "…"
                dates = []
                if rec.get("start") and up:
                    dates.append("Starts " + spoken_day(rec["start"], rec.get("start_time")))
                if weekly_when(rec):
                    dates.append(weekly_when(rec))
                elif rec.get("reopen"):
                    dates.append(reopen_label(rec))
                elif rec.get("estimated_end"):
                    dates.append("NPWS estimated end date " + spoken_day(rec["estimated_end"]))
                elif not up:
                    dates.append("No reopening date recorded")
                status = f'<span class="badge check"{notice_phase.notice_attr(c)}>Closure starts this weekend</span>' if up else badge(c)
                note = ' <span class="muted">This closure record may be outdated.</span>' if rec.get("outdated") else ""
                src = str(rec.get("source_url") or "")
                link = f' <a href="{e(src)}">Official source</a>' if src.startswith("https://") else ""
                lis.append(f'<li><a href="{camp_url(c)}">{e(c.get("page_name") or c["name"])}</a> {status}'
                           f'{"<br>" + quoted_html(wording, c, rec) if wording else ""}<br><span class="muted">{e(" · ".join(dates))}</span>{note}{link}</li>')
                items.append(c)
            head = f'<a href="/{SLUG}/{key}/">{e(name)}</a>' if key else e(name)
            parts.append(f'<h3>{head}</h3><ul class="closure-list weekend-list">{"".join(lis)}</ul>')
    bind(primary)
    body = f"""<h1>Campground closures this weekend</h1>
<p><strong>{e(span)}</strong>. <span id="weekend-closed">{n_closed}</span> campgrounds closed and <span id="weekend-upcoming">{n_up}</span> closures starting during the weekend, from the official closure records in this build ({e(STAMP)}).</p>
<p>Listed: camps marked Closed whose closure runs into the weekend, and upcoming closures that start before Monday. Closure wording is shortened here; the camp page and official source have the full text. Camps not listed can still be affected, so check the official source before you go. Not an official warning service. In an emergency call 000.</p>
{"".join(parts)}
{INFO_LINKS}"""
    item_list = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Campground closures this weekend, {span}", "url": SITE + "/closures-this-weekend/",
                 "numberOfItems": len(items),
                 "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": SITE + camp_url(c), "name": c.get("page_name") or c["name"]} for i, c in enumerate(items)]}
    page("/closures-this-weekend/", "Campground closures this weekend | CampConditions.au",
         f"Campgrounds closed in {_enabled_names()} this weekend ({span}), from official closure records.",
         body, [item_list, crumbs([("Home", "/"), ("Closures this weekend", "/closures-this-weekend/")])])
weekend_page()
def fire_season_page():
    """Static explainer. Rules are the ones read from the linked official pages.
    No live rating or warning text is copied here. Not added to the nav."""
    desc = ("How fire danger ratings and Total Fire Bans affect camping in Victoria, New South Wales, "
            "Queensland, South Australia, Tasmania, the Northern Territory and Western Australia. Links to the official sources.")
    body = """<h1>Fire season</h1>
<div class="warn"><strong>Not an official warning service.</strong> Check the official sources linked on each page before you travel. In an emergency call <a href="tel:000">000</a>.</div>
<p>This page is for campers in Victoria, New South Wales, Queensland, South Australia, Tasmania, the Northern Territory and Western Australia. It explains fire danger ratings and Total Fire Bans. It does not list today's ratings or warnings.</p>
<p>Ratings and bans change. Check the official source on the day you travel, including the morning you leave.</p>
<h2>Fire danger ratings</h2>
<p>The <a href="https://www.afdrs.com.au/">Australian Fire Danger Rating System</a> is used across Australia. A rating describes how dangerous a fire could be if one started. The <a href="https://www.cfs.sa.gov.au/warnings-restrictions/restrictions/total-fire-bans-ratings/">SA Country Fire Service</a> says it is not a prediction that a bushfire will start. The same four levels are used in every state.</p>
<ul>
<li><strong>Moderate.</strong> Plan and prepare.</li>
<li><strong>High.</strong> Be ready to act.</li>
<li><strong>Extreme.</strong> Take action now to protect your life and property.</li>
<li><strong>Catastrophic.</strong> For your survival, leave bushfire risk areas.</li>
</ul>
<p><strong>No Rating</strong> is also an official level. The <a href="https://www.cfa.vic.gov.au/warnings-and-restrictions/fire-bans-ratings-and-restrictions/about-fire-danger-ratings">Country Fire Authority</a> and the <a href="https://www.bom.gov.au/resources/learn-and-explore/fire-weather-knowledge-centre/fire-weather-services">Bureau of Meteorology</a> describe it as a day when no proactive action is required. Fires can still start. They are not likely to move in a way that threatens the community. No Rating is not the same thing as a camp with no district on this site. That difference is set out below.</p>
<h2>Total Fire Bans and camping</h2>
<p>A rating describes the danger if a fire starts. A Total Fire Ban is a decision by the fire agency to restrict fires in the open. The <a href="https://www.bom.gov.au/resources/learn-and-explore/fire-weather-knowledge-centre/fire-weather-services">Bureau of Meteorology</a> says each state and territory fire agency is responsible for total fire bans. Read the rules for the state you are camping in.</p>
<h3>Victoria</h3>
<p>The <a href="https://www.cfa.vic.gov.au/warnings-and-restrictions/fire-bans-ratings-and-restrictions/can-i-or-cant-i">Country Fire Authority</a> says that on a Total Fire Ban day you can't light a campfire. Campfires and fires for warmth are banned. Solid-fuel barbecues are banned in the open air. A gas or electric barbecue is allowed only when the conditions on that CFA page are met.</p>
<p>CFA also says a state forest or national park may have other rules. During the Fire Danger Period the rules are different, and CFA sets them out on the same page.</p>
<p>Ratings and bans: <a href="https://www.cfa.vic.gov.au/warnings-and-restrictions/fire-bans-ratings-and-restrictions/total-fire-bans-fire-danger-ratings">CFA Total Fire Bans and Fire Danger Ratings</a>. Warnings: <a href="https://emergency.vic.gov.au/respond/">VicEmergency</a>. VicEmergency Hotline <a href="tel:1800226226">1800 226 226</a>.</p>
<h3>New South Wales</h3>
<p>The <a href="https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans/total-fire-ban-rules">NSW Rural Fire Service</a> says a total fire ban means no fires out in the open. You cannot light, maintain or use a fire in the open. A solid-fuel barbecue cannot be used outside. An electric or gas barbecue can be used only when the conditions on that RFS page are met.</p>
<p>The RFS says Total Fire Bans are usually declared when the fire danger rating is Extreme or Catastrophic. Outside those days, a solid fuel ban or a park fire ban may still be declared in a NSW state forest or national park.</p>
<p>Ratings and bans: <a href="https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans">NSW RFS Fire Danger Ratings and Total Fire Bans</a>. Warnings: <a href="https://www.nsw.gov.au/emergency/hazards-near-me-app">Hazards Near Me</a>.</p>
<h3>Queensland</h3>
<p>The <a href="https://www.fire.qld.gov.au/safety-education/using-fire-outdoors/fire-bans-and-restrictions">Queensland Fire Department</a> does not use the term Total Fire Ban. It may declare a local fire ban for all or part of a council area. During a fire ban or a state of fire emergency it is illegal to light certain types of fires, and permits to light a fire are cancelled.</p>
<p>QFD says you must check for a fire ban before you light a fire, including a campfire. The ban notice says which fires are covered. Phone <a href="tel:1800020440">1800 020 440</a>.</p>
<p>The <a href="https://www.bom.gov.au/news-and-media/queenslands-fire-weather-districts-have-changed">Bureau of Meteorology</a> says the Queensland Fire Department sets the fire danger rating for each Queensland fire weather district, using Bureau forecasts. The Bureau publishes the rating. District ratings: <a href="https://reg.bom.gov.au/qld/forecasts/fire-danger-ratings.shtml">Queensland fire danger ratings</a>.</p>
<h3>South Australia</h3>
<p>The <a href="https://www.cfs.sa.gov.au/warnings-restrictions/restrictions/total-fire-bans-ratings/">SA Country Fire Service</a> publishes fire danger ratings and Total Fire Bans for each fire ban district. The CFS says a Total Fire Ban is declared on days when the rating is Extreme or Catastrophic.</p>
<p>On a Total Fire Ban day, the <a href="https://www.cfs.sa.gov.au/warnings-restrictions/restrictions/what-can-i-do/">CFS</a> says a campfire, bonfire or fire for cooking, warmth or comfort is not permitted unless you have a Schedule 10 permit from the local council. Those permits are generally only issued for emergencies. Fires are not permitted in a national or conservation park, or in a forest reserve. A gas or electric barbecue has conditions on that page.</p>
<p>The Fire Danger Season, generally November to April, has its own restrictions. Check the CFS page for both. CFS Information Hotline <a href="tel:1800362361">1800 362 361</a>.</p>
<h3>Tasmania</h3>
<p>The <a href="https://www.fire.tas.gov.au/about/rules-during-fire-permit-periods-and-total-fire-bans/">Tasmania Fire Service</a> says that during a Total Fire Ban you are not allowed to light any fires outside. A campfire or bonfire is not allowed. An electric or gas barbecue is allowed only when the conditions on that page are met. Fire use is also subject to park and reserve restrictions.</p>
<p>Outside a Total Fire Ban, a Fire Permit Period can apply to a council area, a region, or the whole state. Campfires then have conditions on the same TFS page.</p>
<p>A Total Fire Ban can cover a council area, a region, or the whole state. Current bans: <a href="https://www.fire.tas.gov.au/total-fire-bans-fire-permits-burn-registrations/">Tasmania Fire Service Total Fire Bans</a>. Warnings: <a href="https://alert.tas.gov.au/">TasALERT</a>. TFS Information Line <a href="tel:1800000699">1800 000 699</a>.</p>
<h3>Northern Territory</h3>
<p>This site does not show a fire danger rating for Northern Territory camps. Check <a href="https://www.pfes.nt.gov.au/fire-and-rescue-service">NT Fire and Rescue</a> before you travel.</p>
<h3>Western Australia</h3>
<p>This site does not show a fire danger rating for Western Australia camps. Check <a href="https://www.emergency.wa.gov.au/">EmergencyWA</a> for fire danger ratings and total fire bans before you travel.</p>
<h2>How this site shows fire information</h2>
<p>Camp pages do not copy incident warnings. What they show depends on the state.</p>
<ul>
<li><strong>Victoria.</strong> The camp page shows the CFA fire danger rating and Total Fire Ban status for that camp's Total Fire Ban district.</li>
<li><strong>New South Wales.</strong> The camp page shows the NSW RFS fire danger rating and Total Fire Ban status for that camp's fire weather district.</li>
<li><strong>Queensland.</strong> The camp page shows the Bureau of Meteorology fire danger rating for that camp's Queensland fire weather district. Local fire bans are not copied. The page links to the Queensland Fire Department.</li>
<li><strong>South Australia.</strong> The camp page links to the SA Country Fire Service. It does not show a district rating.</li>
<li><strong>Tasmania.</strong> The camp page links to the Tasmania Fire Service and TasALERT. It does not show a rating.</li>
<li><strong>Northern Territory.</strong> The camp page links to NT Fire and Rescue. It does not show a rating.</li>
<li><strong>Western Australia.</strong> The camp page links to EmergencyWA. It does not show a rating.</li>
</ul>
<h3>No fire district mapped</h3>
<p>Some camps in Victoria, New South Wales and Queensland are outside every official district. That is often an offshore island. Those pages say <strong>No fire district mapped</strong>.</p>
<p>That sentence is not a fire danger rating. Do not read it as No Rating. This site uses the words No Rating only when the agency published that rating for the camp's district.</p>
<p>A camp within 1 kilometre of a district boundary can show the nearest official district. The page says it is the nearest district. South Australia, Tasmania, the Northern Territory and Western Australia camp pages do not use the "No fire district mapped" sentence. They link out, as above.</p>
<h2>Official sources</h2>
<p>Use these pages for the day you travel. This site does not republish them.</p>
<ul>
<li><a href="https://www.afdrs.com.au/">Australian Fire Danger Rating System</a></li>
<li><a href="https://www.bom.gov.au/resources/learn-and-explore/fire-weather-knowledge-centre/fire-weather-services">Bureau of Meteorology fire weather services</a></li>
<li>Victoria: <a href="https://www.cfa.vic.gov.au/warnings-and-restrictions/fire-bans-ratings-and-restrictions/total-fire-bans-fire-danger-ratings">CFA Total Fire Bans and Fire Danger Ratings</a>, <a href="https://www.cfa.vic.gov.au/warnings-and-restrictions/fire-bans-ratings-and-restrictions/can-i-or-cant-i">Can I or can't I?</a>, <a href="https://emergency.vic.gov.au/respond/">VicEmergency</a></li>
<li>New South Wales: <a href="https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans">RFS ratings and Total Fire Bans</a>, <a href="https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans/total-fire-ban-rules">Total Fire Ban rules</a>, <a href="https://www.nsw.gov.au/emergency/hazards-near-me-app">Hazards Near Me</a></li>
<li>Queensland: <a href="https://www.fire.qld.gov.au/safety-education/using-fire-outdoors/fire-bans-and-restrictions">QFD fire bans and restrictions</a>, <a href="https://reg.bom.gov.au/qld/forecasts/fire-danger-ratings.shtml">Bureau of Meteorology Queensland fire danger ratings</a></li>
<li>South Australia: <a href="https://www.cfs.sa.gov.au/warnings-restrictions/restrictions/total-fire-bans-ratings/">CFS Total Fire Bans and ratings</a>, <a href="https://www.cfs.sa.gov.au/warnings-restrictions/restrictions/what-can-i-do/">What can I do?</a></li>
<li>Tasmania: <a href="https://www.fire.tas.gov.au/total-fire-bans-fire-permits-burn-registrations/">TFS Total Fire Bans</a>, <a href="https://www.fire.tas.gov.au/about/rules-during-fire-permit-periods-and-total-fire-bans/">rules during a Total Fire Ban</a>, <a href="https://alert.tas.gov.au/">TasALERT</a></li>
<li>Northern Territory: <a href="https://www.pfes.nt.gov.au/fire-and-rescue-service">NT Fire and Rescue</a></li>
<li>Western Australia: <a href="https://www.emergency.wa.gov.au/">EmergencyWA</a></li>
</ul>
<p class="muted">See also: <a href="/summer/">Summer Camp Check Kit</a> · <a href="/faq/">FAQ</a> · <a href="/about-the-data/">About the data</a></p>"""
    webpage = {"@context": "https://schema.org", "@type": "WebPage", "name": "Fire season",
               "url": SITE + "/fire-season/", "description": desc, "inLanguage": "en-AU",
               "isPartOf": {"@type": "WebSite", "name": "CampConditions.au", "url": SITE + "/"}}
    page("/fire-season/", "Fire season | CampConditions.au", desc, body,
         [webpage, crumbs([("Home", "/"), ("Fire season", "/fire-season/")])])
fire_season_page()
# HTML and JSON revalidate. Local .js and .css are named with ?v=<content hash>,
# so a changed file is a new URL and those files can be cached for a long time.
# Do not also set Cache-Control on /assets/*: Pages joins every matching
# Cache-Control, and the strictest directive wins.
# iOS standalone still pins the saved HTML; pages refetch /status.json with cache: no-store.
def versioned_asset_cache():
    """Long cache for fingerprinted local scripts and stylesheets.

    Cloudflare Pages matches the path, not the query string, so /map-home.js
    covers /map-home.js?v=<hash>. /assets/* is left unset on purpose.
    """
    found = []
    for dirpath, dirnames, filenames in os.walk(OUT):
        dirnames[:] = [name for name in dirnames if name != "assets"]
        for name in filenames:
            if name.endswith((".js", ".css")):
                rel = os.path.relpath(os.path.join(dirpath, name), OUT).replace(os.sep, "/")
                found.append("/" + rel)
    parts = []
    for rel in sorted(found):
        parts += [rel, "  Cache-Control: public, max-age=31536000, immutable", ""]
    return parts
# Security headers on every static file. functions/_middleware.js sends the same list on
# Function-rendered pages; scripts/test.py checks the two match.
# The CSP is report-only (browsers log what it would block). Do NOT switch it to an
# enforced Content-Security-Policy without telling Micky first.
SECURITY_HEADERS = [
    ("X-Frame-Options", "DENY"),
    ("X-Content-Type-Options", "nosniff"),
    ("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=(), accelerometer=(), gyroscope=(), magnetometer=()"),
    ("Content-Security-Policy-Report-Only", "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://challenges.cloudflare.com https://static.cloudflareinsights.com; style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com; img-src 'self' data: https://cdnjs.cloudflare.com https://tile.openstreetmap.org https://*.tile.openstreetmap.org; font-src 'self'; connect-src 'self' https://cloudflareinsights.com https://challenges.cloudflare.com; frame-src https://challenges.cloudflare.com; frame-ancestors 'none'; form-action 'self'; base-uri 'self'; object-src 'none'"),
]
def headers_text():
    """Security headers for every path, then cache rules. State paths are filled from the enabled configs and keep this order."""
    # Pages already sends nosniff on static files; listing it again would duplicate it.
    parts = ["/*"] + [f"  {name}: {value}" for name, value in SECURITY_HEADERS if name != "X-Content-Type-Options"] + [""]
    parts += ["/", "  Cache-Control: no-cache", "", "/index.html", "  Cache-Control: no-cache", "", "/404.html", "  Cache-Control: no-cache", ""]
    for state in statecfg.page_states():
        parts += [f"/{state['slug']}/*", "  Cache-Control: no-cache", ""]
    parts += ["/about/*", "  Cache-Control: no-cache", "", "/faq/*", "  Cache-Control: no-cache", "", "/about-the-data/*", "  Cache-Control: no-cache", "", "/closures-this-weekend/*", "  Cache-Control: no-cache", "", "/privacy/*", "  Cache-Control: no-cache", "", "/terms/*", "  Cache-Control: no-cache", "", "/report/*", "  Cache-Control: no-cache", "", "/summer/*", "  Cache-Control: no-cache", "", "/fire-season/*", "  Cache-Control: no-cache", "", "/summer-camp-check-kit.pdf", "  Cache-Control: no-cache", "", "/unsubscribe/*", "  Cache-Control: no-cache", ""] + (["/trip-check/*", "  Cache-Control: no-cache", ""] if TRIP_CHECK_ENABLED else []) + ["/status.json", "  Cache-Control: no-cache", ""]
    for state in statecfg.enabled():
        flag = statecfg.public_file(state, "flags")
        if flag:
            parts += [flag, "  Cache-Control: no-cache", ""]
    parts += ["/build-report.json", "  Cache-Control: no-cache", ""]
    for state in statecfg.enabled():
        for key in ("towns", "places"):
            town = statecfg.public_file(state, key)
            if town:
                parts += [town, "  Cache-Control: no-cache", ""]
    parts += versioned_asset_cache()
    parts += ["/site.webmanifest", "  Cache-Control: no-cache", ""]
    parts += ["/map-points/*", "  Cache-Control: public, max-age=86400", ""]
    return "\n".join(parts)
def back_name_map():
    """Short names for the camp-page back link. Unknown paths fall back in back.js."""
    names = {
        "/": "the map",
        "/closures-this-weekend/": "Closures this weekend",
        **({"/trip-check/": "Trip Check"} if TRIP_CHECK_ENABLED else {}),
        "/faq/": "FAQ",
        "/about/": "About",
        "/about-the-data/": "About the data",
        "/fire-season/": "Fire season",
        "/summer/": "Summer Camp Check Kit",
        "/report/": "Report conditions",
        "/privacy/": "Privacy",
        "/terms/": "Terms",
        "/support/": "Support",
        "/unsubscribe/": "Unsubscribe",
    }
    for state in statecfg.page_states():
        slug = state["slug"]
        names[f"/{slug}/"] = state["name"]
        for key, region_name, _blurb in statecfg.regions(state):
            names[f"/{slug}/{key}/"] = region_name
        for camp in by_state.get(slug) or []:
            label = camp.get("page_name") or camp.get("name") or ""
            if camp.get("slug") and label:
                names[f"/{slug}/camp/{camp['slug']}/"] = label
    for town in TOWN_PAGES:
        label = town.get("label") or town.get("name") or ""
        if town.get("url") and label:
            names[town["url"]] = "Camps near " + label
    return names
def write_back_link():
    """Write the path map and script, then stamp ?v= on camp pages.

    Camp HTML is written earlier, before this file exists, so the script tag
    is still unversioned. The hash is filled in once the bytes are final.
    """
    blob = json.dumps(back_name_map(), ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    with open(os.path.join(OUT, "back-names.json"), "wb") as handle:
        handle.write(blob)
    names_v = hashlib.sha256(blob).hexdigest()[:8]
    src = open(os.path.join(ROOT, "assets", "back.js"), encoding="utf-8").read()
    if src.count("__BACK_NAMES_URL__") != 1:
        raise SystemExit("assets/back.js must contain __BACK_NAMES_URL__ once")
    script = src.replace("__BACK_NAMES_URL__", f"/back-names.json?v={names_v}")
    with open(os.path.join(OUT, "back.js"), "w", encoding="utf-8", newline="\n") as handle:
        handle.write(script)
    _ASSET_HASH.pop("/back.js", None)
    version = asset_version("/back.js")
    if not version:
        raise SystemExit("back.js was not written")
    stamped = f'src="/back.js?v={version}"'
    camp_count = 0
    for state in statecfg.page_states():
        root = os.path.join(OUT, state["slug"], "camp")
        if not os.path.isdir(root):
            continue
        for slug in os.listdir(root):
            fp = os.path.join(root, slug, "index.html")
            if not os.path.isfile(fp):
                continue
            html_text = open(fp, encoding="utf-8").read()
            updated, n = re.subn(r'src="/back.js(?:\?v=[0-9a-fA-F]+)?"', stamped, html_text, count=1)
            if n != 1 or 'id="camp-back"' not in updated:
                raise SystemExit(f"camp page missing back link: {fp}")
            if updated != html_text:
                open(fp, "w", encoding="utf-8", newline="\n").write(updated)
            camp_count += 1
    print(f"Back link: {camp_count} camp pages, names v={names_v}, script v={version}")
write_back_link()
def add_nearby_backlinks():
    """Link discovered-but-not-indexed camp pages from neighbouring camps' Nearby camps.

    Reads data/discovered-keep-camps.json (camp pages Google lists as discovered,
    currently not indexed, and worth keeping). When such a camp is within the
    30 km nearby radius of another camp but no camp page lists it under Nearby
    camps, it is added to the Nearby camps list of the closest camp within 30 km,
    using the same label and distance text as the other entries. Pages the QLD
    noindex test hides are not in the list.
    """
    import math
    path = os.path.join(ROOT, "data", "discovered-keep-camps.json")
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as handle:
        targets = json.load(handle)
    radius = town_pages.RADIUS_KM
    by_state = {}
    for camp in camps:
        by_state.setdefault(camp.get("state_slug") or "", []).append(camp)
    url_of = {camp_url(c): c for c in camps}

    def dist_km(a, b):
        r = 6371.0088
        p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
        dp = p2 - p1
        dl = math.radians(b["lon"] - a["lon"])
        h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        return 2 * r * math.asin(math.sqrt(h))

    listed_by = {}
    pages = {}
    for camp in camps:
        fp = os.path.join(OUT, camp_url(camp).strip("/"), "index.html")
        if not os.path.isfile(fp):
            continue
        text = open(fp, encoding="utf-8").read()
        pages[camp_url(camp)] = (fp, text)
        for m in re.finditer(r'<ul class="near-camps">(.*?)</ul>', text, re.S):
            for href in re.findall(r'href="(/[a-z]+/camp/[^"#?]+/)"', m.group(1)):
                listed_by.setdefault(href, set()).add(camp_url(camp))
    added = 0
    for target in targets:
        target_camp = url_of.get(target)
        if target_camp is None or listed_by.get(target):
            continue
        state = target.split("/")[1]
        options = []
        for other in by_state.get(state, []):
            if other is target_camp or camp_url(other) not in pages:
                continue
            d = dist_km(target_camp, other)
            if d <= radius:
                options.append((d, camp_url(other)))
        if not options:
            continue
        d, host = min(options, key=lambda item: (item[0], item[1]))
        fp, text = pages[host]
        label = target_camp.get("page_name") or target_camp["name"]
        item = (f'<li><a href="{target}">{e(label)}</a> {badge(target_camp)} '
                f'<span class="muted">{e(town_pages.km_text(d))}</span></li>')
        m = re.search(r'<ul class="near-camps">.*?</ul>', text, re.S)
        if m:
            text = text[: m.end() - len("</ul>")] + item + text[m.end() - len("</ul>"):]
        else:
            block = (f'<h2>Nearby camps</h2><p class="muted">Other camps in {e(by_state_name(state))} within '
                     f'{radius:g} kilometres in a straight line, closest first. Distances are not by road.</p>'
                     f'<ul class="near-camps">{item}</ul>')
            marker = '<div class="box" id="visitor-report">'
            if marker not in text:
                continue
            text = text.replace(marker, block + marker, 1)
        open(fp, "w", encoding="utf-8", newline="\n").write(text)
        pages[host] = (fp, text)
        added += 1
    print(f"Nearby back-links added: {added}")


def by_state_name(slug):
    for state in statecfg.enabled():
        if state["slug"] == slug:
            return state.get("name") or slug
    return slug


def extract_shared_assets():
    """Move repeated inline CSS and JavaScript into shared, cache-busted files.

    A <style> or classic <script> block whose exact text appears on two or more
    pages is written once to /shared-<hash>.css or /shared-<hash>.js and each
    copy is replaced by a link or a synchronous script tag in the same place.
    Page data (application/json, ld+json) and blocks used once stay inline.
    The cascade and execution order are unchanged because each replacement sits
    where the inline block was.
    """
    pages = []
    for dirpath, _dirnames, filenames in os.walk(OUT):
        for name in filenames:
            if name.endswith(".html"):
                pages.append(os.path.join(dirpath, name))
    style_re = re.compile(r"<style>(.*?)</style>", re.S)
    script_re = re.compile(r"<script>(.*?)</script>", re.S)
    counts = {}
    texts = {}
    for fp in pages:
        text = open(fp, encoding="utf-8").read()
        texts[fp] = text
        seen = set()
        for kind, rx in (("css", style_re), ("js", script_re)):
            for body in rx.findall(text):
                if body.strip():
                    seen.add((kind, body))
        for key in seen:
            counts[key] = counts.get(key, 0) + 1
    shared = {}
    for (kind, body), n in counts.items():
        if n < 2:
            continue
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()[:10]
        filename = f"shared-{digest}.{kind}"
        with open(os.path.join(OUT, filename), "w", encoding="utf-8", newline="\n") as handle:
            handle.write(body.strip("\n") + "\n")
        shared[(kind, body)] = "/" + filename
    replaced = 0
    for fp in pages:
        text = texts[fp]

        def style_sub(match):
            nonlocal replaced
            href = shared.get(("css", match.group(1)))
            if not href:
                return match.group(0)
            replaced += 1
            return f'<link rel="stylesheet" href="{href}">'

        def script_sub(match):
            nonlocal replaced
            src = shared.get(("js", match.group(1)))
            if not src:
                return match.group(0)
            replaced += 1
            return f'<script src="{src}"></script>'

        updated = script_re.sub(script_sub, style_re.sub(style_sub, text))
        if updated != text:
            updated = stamp_local_assets(updated)
            open(fp, "w", encoding="utf-8", newline="\n").write(updated)
    print(f"Shared assets: {len(shared)} files, {replaced} inline blocks replaced")
    return shared


open(os.path.join(OUT, "_headers"), "w", encoding="utf-8").write(headers_text())
def slug_redirect_lines():
    """301s for camp slugs that changed in correction batches."""
    lines = []
    doc = {}
    for st in ("nsw", "qld"):
        path = os.path.join(ROOT, "data", f"{st}-slug-redirects.json")
        if not os.path.isfile(path) or not os.path.isdir(os.path.join(OUT, st)):
            continue
        with open(path, encoding="utf-8") as handle:
            sdoc = json.load(handle)
        if st == "nsw":
            doc = sdoc
        for group in ("renamed", "duplicates", "excluded_replaced"):
            for old, new in sorted((sdoc.get(group) or {}).items()):
                old_dir = os.path.join(OUT, st, "camp", old)
                new_dir = os.path.join(OUT, st, "camp", new)
                if os.path.isdir(old_dir) or not os.path.isfile(os.path.join(new_dir, "index.html")):
                    print(f"WARN slug redirect skipped: {old} -> {new}", file=sys.stderr)
                    continue
                lines += [f"/{st}/camp/{old} /{st}/camp/{new}/ 301", f"/{st}/camp/{old}/ /{st}/camp/{new}/ 301"]
    # DataVic camps that left the official feed: send the old page to its region page.
    vic_path = os.path.join(ROOT, "data", "vic-slug-redirects.json")
    if os.path.isfile(vic_path) and os.path.isdir(os.path.join(OUT, "vic")):
        with open(vic_path, encoding="utf-8") as handle:
            for old, target in sorted((json.load(handle).get("removed") or {}).items()):
                if os.path.isdir(os.path.join(OUT, "vic", "camp", old)) or not os.path.isfile(os.path.join(OUT, target, "index.html")):
                    print(f"WARN slug redirect skipped: vic/{old} -> {target}", file=sys.stderr)
                    continue
                lines += [f"/vic/camp/{old} /{target}/ 301", f"/vic/camp/{old}/ /{target}/ 301"]
    # QLD camps removed on purpose (commercial caravan parks): old page goes to the state page.
    qld_path = os.path.join(ROOT, "data", "qld-slug-redirects.json")
    if os.path.isfile(qld_path) and os.path.isdir(os.path.join(OUT, "qld")):
        with open(qld_path, encoding="utf-8") as handle:
            for old, target in sorted((json.load(handle).get("removed") or {}).items()):
                if os.path.isdir(os.path.join(OUT, "qld", "camp", old)) or not os.path.isfile(os.path.join(OUT, target, "index.html")):
                    print(f"WARN slug redirect skipped: qld/{old} -> {target}", file=sys.stderr)
                    continue
                lines += [f"/qld/camp/{old} /{target}/ 301", f"/qld/camp/{old}/ /{target}/ 301"]
    # Camps that were built under the wrong state: full paths, e.g. "vic/camp/x": "nsw/camp/y".
    for old, new in sorted((doc.get("cross_state") or {}).items()):
        if os.path.isdir(os.path.join(OUT, old)) or not os.path.isfile(os.path.join(OUT, new, "index.html")):
            print(f"WARN slug redirect skipped: {old} -> {new}", file=sys.stderr)
            continue
        lines += [f"/{old} /{new}/ 301", f"/{old}/ /{new}/ 301"]
    # Tasmania theLIST points that collapsed onto one camp. The mapping is
    # computed when the Tasmania list is loaded for this build.
    import tas_inventory
    mapping = getattr(tas_inventory.load_camps, "slug_redirects", None) or {}
    if mapping and os.path.isdir(os.path.join(OUT, "tas")):
        for old, new in sorted(mapping.items()):
            old_dir = os.path.join(OUT, "tas", "camp", old)
            new_dir = os.path.join(OUT, "tas", "camp", new)
            if old == new or os.path.isdir(old_dir) or not os.path.isfile(os.path.join(new_dir, "index.html")):
                print(f"WARN slug redirect skipped: {old} -> {new}", file=sys.stderr)
                continue
            lines += [f"/tas/camp/{old} /tas/camp/{new}/ 301", f"/tas/camp/{old}/ /tas/camp/{new}/ 301"]
    return lines
open(os.path.join(OUT, "_redirects"), "w", encoding="utf-8").write("""/contact /about/ 301
/contact/ /about/ 301
/summer-camp-check-kit /summer/ 301
/summer-camp-check-kit/ /summer/ 301
/nsw/nsw /nsw/ 301
/nsw/nsw/ /nsw/ 301
""" + ("" if TRIP_CHECK_ENABLED else "# Trip Check is shelved: the old waitlist address goes to the home page.\n/trip-check / 302\n/trip-check/ / 302\n/trip-check/* / 302\n") + "".join(line + "\n" for line in slug_redirect_lines()))
# Cloudflare Pages applies only the first 100 _redirects rules, so later slug
# redirects returned 404 on the live site. functions/_middleware.js serves the
# same redirects from this generated map when a request would otherwise be 404.
# Only redirects to a camp page are included: never the homepage, a state hub or a region hub.
_redirect_map = {}
for _line in open(os.path.join(OUT, "_redirects"), encoding="utf-8"):
    _parts = _line.split()
    if len(_parts) != 3 or _parts[2] != "301" or "*" in _parts[0]:
        continue
    _target = _parts[1]
    if not re.fullmatch(r"/[a-z]+/camp/[^/]+/", _target):
        continue
    if not os.path.isfile(os.path.join(OUT, _target.strip("/"), "index.html")):
        continue
    if os.path.isfile(os.path.join(OUT, _parts[0].strip("/"), "index.html")):
        continue
    _redirect_map[_parts[0]] = _target
os.makedirs(os.path.join(ROOT, "functions", "_lib"), exist_ok=True)
with open(os.path.join(ROOT, "functions", "_lib", "camp-redirects.js"), "w", encoding="utf-8", newline="\n") as _handle:
    _handle.write("// Generated by scripts/build.py from dist/_redirects. Do not edit.\n")
    _handle.write("export const CAMP_REDIRECTS = " + json.dumps(dict(sorted(_redirect_map.items())), indent=0).replace("\n", "") + ";\n")
print(f"Camp redirects for middleware: {len(_redirect_map)}")
urls = ["/", f"/{SLUG}/", "/report/", "/about/", "/faq/", "/about-the-data/", "/closures-this-weekend/", "/privacy/", "/terms/", "/support/", "/summer/", "/fire-season/"] + (["/trip-check/"] if TRIP_CHECK_ENABLED else []) + [f"/{SLUG}/{k}/" for k in REGIONS] + [camp_url(c) for c in home_camps]
if len(statecfg.enabled()) > 1:
    for state in statecfg.enabled():
        if state["slug"] == primary["slug"]:
            continue
        bind(state)
        urls.append(f"/{SLUG}/")
        urls += [f"/{SLUG}/{k}/" for k in REGIONS]
        urls += [camp_url(c) for c in by_state[state["slug"]]]
    bind(primary)
urls += [town["url"] for town in TOWN_PAGES if not (town_pages_v2.enabled() and town.get("v2_noindex"))]
# lastmod is the build date for pages built from live data. Pages whose text only
# changes with a code edit carry the date of that edit, so crawlers are not told
# they changed every three hours.
STATIC_LASTMOD = {"/privacy/": "2026-11-25", "/terms/": "2026-10-27", "/faq/": "2026-11-01", "/summer/": "2026-11-16", "/fire-season/": "2026-11-19"}
urls = list(dict.fromkeys(urls))
# Content-based lastmod: a hash of each page's meaningful content compared with the
# committed record in data/sitemap-lastmod.json (scripts/sitemap_lastmod.py).
import sitemap_lastmod
_CONTENT_LASTMOD = sitemap_lastmod.lastmod_dates(ROOT, OUT, urls, NOW.date().isoformat())
def lastmod(u):
    fixed = STATIC_LASTMOD.get(u)
    if fixed and fixed <= NOW.date().isoformat():
        return fixed
    return _CONTENT_LASTMOD.get(u) or NOW.date().isoformat()
def _urlset(items):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"<url><loc>{SITE}{u}</loc><lastmod>{lastmod(u)}</lastmod></url>\n" for u in items) + "</urlset>\n")

# Per-state sitemaps under an index at /sitemap.xml, so coverage per state can be tracked.
_state_slugs = [state["slug"] for state in statecfg.enabled()]
_groups = {slug: [] for slug in _state_slugs}
_groups["pages"] = []
for u in urls:
    first = u.strip("/").split("/")[0]
    if u in QLD_NOINDEX_PATHS:
        continue
    _groups[first if first in _state_slugs and u != "/" else "pages"].append(u)
_index = []
for name in ["pages"] + _state_slugs:
    items = _groups[name]
    if not items:
        continue
    open(os.path.join(OUT, f"sitemap-{name}.xml"), "w").write(_urlset(items))
    newest = max(lastmod(u) for u in items)
    _index.append(f"<sitemap><loc>{SITE}/sitemap-{name}.xml</loc><lastmod>{newest}</lastmod></sitemap>\n")
open(os.path.join(OUT, "sitemap.xml"), "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(_index) + "</sitemapindex>\n")
open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n")
llms_sections = []
llms_intros = []
for state in statecfg.enabled():
    bind(state)
    rows_state = by_state[state["slug"]]
    intro = COPY["llms_intro"].format(count=len(rows_state))
    llms_intros.append(intro)
    regions = "".join(f"- [{name}]({SITE}/{SLUG}/{key}/): {blurb}\n" for key, (name, blurb) in REGIONS.items())
    town_lines = "".join(
        f"- [Camping near {town['label']}]({SITE}{town['url']}): {town['count']} camps within {town_pages.RADIUS_KM:g} km in a straight line\n"
        for town in sorted((town for town in TOWN_PAGES if town["state"] == state["slug"] and not (town_pages_v2.enabled() and town.get("v2_noindex"))), key=lambda town: town["name"].casefold())
    )
    towns_section = f"\n### {state['name']} towns\n{town_lines}" if town_lines else ""
    n_osm = sum(c.get("source") == "osm" for c in rows_state)
    llms_sections.append(f"""## {state['name']}
{intro}

- State page: {SITE}/{SLUG}/
- Coverage in this build: {len(rows_state)} campgrounds ({len(rows_state) - n_osm} from official records, {n_osm} from OpenStreetMap), {sum(c["status"] == "closed" for c in rows_state)} closed, {sum(c["status"] == "check" for c in rows_state)} to check.
- Closures: {COPY["llms_closures"]}
- Attribution: {CREDIT}

### {state['name']} regions
{regions}{towns_section}""")
bind(primary)
llms_states = "".join(f"- [{s['name']}]({SITE}/{s['slug']}/)\n" for s in statecfg.enabled())
_sn = [s["name"] for s in statecfg.enabled()]
state_names = _sn[0] if len(_sn) == 1 else ", ".join(_sn[:-1]) + " and " + _sn[-1]
open(os.path.join(OUT, "llms.txt"), "w").write(f"""# CampConditions.au

> Campground conditions and closures for {state_names}, Australia, from official sources and OpenStreetMap. Each state is covered on the same terms. Rebuilt several times daily. Not an official warning service.

Machine-readable status for every campground: {SITE}/status.json (includes attribution, sources and last-updated times).
Built {STAMP}.

""" + "\n".join(llms_sections) + f"""
## Key pages
{llms_states}- [Closures this weekend]({SITE}/closures-this-weekend/)
- [FAQ]({SITE}/faq/)
- [About the data: sources, update cadence and coverage]({SITE}/about-the-data/)
- [Report conditions]({SITE}/report/)
- [About]({SITE}/about/)
- [Privacy]({SITE}/privacy/)
- [Terms of use]({SITE}/terms/)
- [Unsubscribe]({SITE}/unsubscribe/)
""")
open(os.path.join(OUT, "404.html"), "w").write(stamp_local_assets(external_blank(f"""<!doctype html><html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="verification" content="Awin">
<!-- Awin -->
<title>Not found</title>{ICONS}<style>{CSS}</style></head><body>
{banner()}
<main><p>Page not found. <a href="/">Back to CampConditions.au</a></p></main><footer>{footer_credits(len(statecfg.enabled()) > 1)}<p>© 2026 Camp Conditions · ABN {ABN} · CampConditions.au · <a href="/privacy/">Privacy</a> · <a href="/terms/">Terms</a></p></footer></body></html>""")))
add_nearby_backlinks()
extract_shared_assets()
open(os.path.join(OUT, "_headers"), "w", encoding="utf-8").write(headers_text())
json.dump(SRC, open(os.path.join(OUT, "build-report.json"), "w"), indent=1)
from collections import Counter
n_osm = sum(c.get("source") == "osm" for c in camps)
n_dv = len(camps) - n_osm
n_closed = sum(c["status"] == "closed" for c in camps)
n_check = sum(c["status"] == "check" for c in camps)
print(f"Built {len(urls)} pages, {len(camps)} camps ({n_dv} {LABELS.get('official_short') or 'official'}, {n_osm} OSM, {n_closed} closed, {n_check} check), {len(closures)} closure features")
print(f"Town pages: {len(TOWN_PAGES)} (radius {town_pages.RADIUS_KM:g} km, minimum {town_pages.MIN_CAMPS}, separation {town_pages.SEPARATION_KM:g} km)")
for town in TOWN_PAGES:
    print(f"  {town['count']:3d}  {town['url']}  {town['label']}  {town.get('region') or ''}")
renamed = [c for c in camps if c.get("former_name")]
print(f"Renamed {len(renamed)} indexed OSM names; slugs unchanged")
for camp in sorted(renamed, key=lambda c: c["former_name"].lower()):
    print(f"  {camp['former_name']} -> {camp['name']}  {camp_url(camp)}")
print("Duplicate page names")
for camp in camps:
    if camp.get("page_name"): print(f"  {camp['name']} -> {camp['page_name']}  {camp_url(camp)}")
for name, count in Counter(c.get("category") or "?" for c in camps).most_common():
    print(f"  {count:4d}  {name}")
print("Filters")
for label, pred in (
    ("Cost Known to be free", lambda c: c.get("cost") == "free"),
    ("Cost Known to be paid", lambda c: c.get("cost") == "paid"),
    ("Cost unknown", lambda c: not c.get("cost")),
    ("Type Showground", lambda c: c.get("type_filter") == "Showground"),
    ("Type Council", lambda c: c.get("type_filter") == "Council"),
    ("Type Rest area", lambda c: c.get("type_filter") == "Rest area"),
    (f"Type {LABELS.get('type_filter') or ''}", lambda c: c.get("type_filter") == (LABELS.get("type_filter") or "")),
    ("Type none", lambda c: not c.get("type_filter")),
    ("Dogs OK", lambda c: c.get("fac_dogs") is True),
    ("Known to suit caravans", lambda c: c.get("fac_caravans") is True),
    ("Known to suit motorhomes", lambda c: c.get("fac_motorhomes") is True),
    ("Hide closed", lambda c: c.get("status") == "closed"),
):
    print(f"  {sum(1 for c in camps if pred(c)):4d}  {label}")
for k, v in SRC.items(): print(("OK  " if v["ok"] else "FAIL"), k, v.get("error", ""), ("(" + v["fallback"] + ")") if v.get("fallback") else "")
for state in statecfg.enabled():
    checker_name = (state.get("closure_checker") or "").strip()
    if not checker_name:
        continue
    flag_count = 0
    try:
        checker = importlib.import_module(checker_name)
        dest_name = os.path.basename((state.get("files") or {}).get("flags") or "")
        if dest_name:
            flag_count = checker.write_flags(camps, os.path.join(OUT, dest_name))
    except Exception as exc:
        print(f"WARN parksvic check: {exc}", file=sys.stderr)
    print(f"{state.get('closure_flag_log') or 'ParksVic closure flags'}: {flag_count}")

# IndexNow key file: public by design, written only when INDEXNOW_KEY is set.
# The repository secret INDEXNOW_KEY could not be created (the available token has no
# Secrets permission), so the public key is committed in config/indexnow-key.txt.
# The key file is public once deployed; it only proves ownership of the host.
_indexnow_key = os.environ.get("INDEXNOW_KEY", "").strip()
if not _indexnow_key and os.path.isfile(os.path.join(ROOT, "config", "indexnow-key.txt")):
    _indexnow_key = open(os.path.join(ROOT, "config", "indexnow-key.txt"), encoding="utf-8").read().strip()
if _indexnow_key:
    if re.fullmatch(r"[A-Za-z0-9-]{8,128}", _indexnow_key):
        with open(os.path.join(OUT, _indexnow_key + ".txt"), "w", encoding="utf-8") as _handle:
            _handle.write(_indexnow_key)
        print("IndexNow key file written")
    else:
        print("WARN IndexNow key has an invalid format; key file not written", file=sys.stderr)
else:
    print("WARN INDEXNOW_KEY not set; IndexNow key file not written", file=sys.stderr)
