#!/usr/bin/env python3
"""B3 town pages v2: richer "Camping near {Town}" pages, behind TOWN_PAGES_V2.

The flag defaults to on. With TOWN_PAGES_V2=0 nothing in this module runs and the
build output is the previous layout. By default the town pages use Rank's
layout (Search/2027-01-02-town-page-spec.md), limited to the fields George
marked reliable (george-fields.md, george-camps.md, 2 Jan 2027).

Micky's rule for towns below the minimum replaces spec section 5: a town with
fewer than TOWN_INDEX_MIN_VERIFIED distinct real-data camps within 30 km keeps
its page and URL, shows only its verified camps (plus the collapsed unverified
section), gets <meta name="robots" content="noindex,follow"> and is left out of
the sitemap and llms.txt. The count is recalculated on every build.
"""
import csv
import datetime
import html
import json
import math
import os
import re
import urllib.parse

import town_pages

FLAG = "TOWN_PAGES_V2"
# Single threshold for the noindex rule.
TOWN_INDEX_MIN_VERIFIED = 6

# Fields George marked reliable. "name", "location", "distance" and "closure"
# are safe in every state. The rest count only with an official source.
FIELD_ALLOWLIST = (
    "name", "location", "distance", "closure",
    "category", "fee_type", "dogs", "toilets", "water", "showers", "dump_point",
    "suits", "max_nights", "self_contained_only", "access", "booking",
)
# Official agency datasets. Their own records are official.
AGENCY_SOURCES = frozenset({"datavic", "npws", "qpws", "parks_sa", "council", "tas"})
# SA tourism and private-operator listings are not official (Rank section 2).
UNVERIFIED_SOURCES = frozenset({"tourism", "operator", "sa_operator"})
# George: extra verified camps for the towns below the minimum.
GEORGE_EXTRA_VERIFIED = frozenset({"burdett-park-fernmount", "walkerville-camping-reserve"})

CORRECTION_FILES = {
    "vic": "data/manual-corrections.json",
    "nsw": "data/manual-corrections-nsw.json",
    "qld": "data/manual-corrections-qld.json",
}
OSM_FILES = {
    "vic": "data/osm-camps-vic.json",
    "nsw": "data/osm-camps-nsw.json",
    "qld": "data/osm-camps-qld.json",
}
DATAVIC_FILE = "data/datavic-enrichment.json"

EXCLUDED_HOSTS = {
    "data.qld.gov.au", "opendata.transport.nsw.gov.au", "spatial.infrastructure.gov.au",
    "bom.gov.au", "rfs.nsw.gov.au", "cfa.vic.gov.au", "data.gov.au", "openstreetmap.org",
}
RESTRICTED_DOMAINS = ("nt.gov.au", "dbca.wa.gov.au", "emergency.wa.gov.au")
# Council tourism and community sites, and public land managers that are not on .gov.au.
COMMUNITY_DOMAINS = {
    "centralqueenslandhighlands.com.au", "experiencelongreach.com.au", "experiencesomerset.com.au",
    "experiencewinton.com.au", "explorerockhampton.com.au", "flanaganreservebushcamping.com.au",
    "goldcoasttouristparks.com.au", "luvyalockyer.com.au", "noosaholidayparks.com.au",
    "romarevealed.com.au", "seqwater.com.au", "stgeorgeregion.com.au", "thediamantina.com.au",
    "visitburdekin.com.au", "visitcharterstowers.com.au", "visitgoondiwindiregion.com",
    "whitsundayholidayparks.com.au",
    "northofthemurray.com.au", "captainsflat.org.au", "gleninneshighlands.com",
    "recreationreserve.majorscreek.org.au", "temora.com.au", "walchansw.com.au",
    "bathurstregion.com.au", "inverell.com.au", "myclarencevalley.com", "narrandera.com.au",
    "queanbeyanpalerang.com.au", "tamworthregion.com.au", "uralla.com",
    "warrumbungleregion.com.au", "yassvalley.com.au",
    "greatoceanroadparks.com.au", "bellarinebayside.com.au", "wimmeramalleetourism.com.au",
    "bendigoregion.com.au", "castlemainemaldon.com.au", "thegannawarra.com.au",
    "yoursaywarrnambool.com.au", "wintonwetlands.org.au", "corinellaforeshore.com.au",
    "cribpointstonypointforeshore.com.au",
    "forestrycorporation.com.au", "gwmwater.org.au", "g-mwater.com.au", "waternsw.com.au",
    "sunwater.com.au",
}
# George: show-society sources do not count as official.
SHOW_SOURCE = re.compile(r"show", re.I)
MISSING = {"", "unknown", "none", "null", "n/a"}
DIRECTIONS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
GENERIC_NAMES = frozenset({
    "campground", "camping", "camping area", "campsite", "camp site", "camp", "campsites",
    "rest area", "free camping", "bush camping", "camping ground",
})

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def enabled():
    """On by default. TOWN_PAGES_V2=0 (or false, no, off) restores the previous town pages."""
    value = str(os.environ.get(FLAG, "")).strip().lower()
    if not value:
        return True
    return value in ("1", "true", "yes", "on")


def e(text):
    return html.escape(str(text if text is not None else ""), quote=True)


def _load_json(path):
    try:
        with open(os.path.join(ROOT, path), encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return None


def _host(url):
    if not isinstance(url, str):
        return ""
    try:
        parsed = urllib.parse.urlparse(url.strip())
    except ValueError:
        return ""
    if parsed.scheme not in ("http", "https"):
        return ""
    return (parsed.hostname or "").lower()


def _within(host, domain):
    return host == domain or host.endswith("." + domain)


def official_source_url(url):
    """Government, council, council tourism/community or public land manager. Not show societies."""
    host = _host(url)
    if not host:
        return False
    bare = host[4:] if host.startswith("www.") else host
    if host in EXCLUDED_HOSTS or bare in EXCLUDED_HOSTS or bare.startswith("data."):
        return False
    if any(_within(host, d) for d in RESTRICTED_DOMAINS) or "bom.gov.au" in host:
        return False
    if SHOW_SOURCE.search(host):
        return False
    if host.endswith(".gov.au"):
        return True
    return any(_within(host, d) for d in COMMUNITY_DOMAINS)


def _dated(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        return False
    try:
        return datetime.date.fromisoformat(value.strip()) <= datetime.date.today()
    except ValueError:
        return False


def _missing(value):
    if value is None:
        return True
    if isinstance(value, str) and value.strip().lower() in MISSING:
        return True
    return False


class Provenance:
    """Correction rows and source rows, keyed so a built camp can find its own record."""

    def __init__(self):
        self.corrections = {}
        self.rows = {}
        for state, path in CORRECTION_FILES.items():
            data = _load_json(path) or {}
            if isinstance(data, dict) and "overrides" in data and isinstance(data.get("overrides"), dict):
                data = data["overrides"]
            self.corrections[state] = data if isinstance(data, dict) else {}
        try:
            import build_osm
        except Exception:
            build_osm = None
        for state, path in OSM_FILES.items():
            doc = _load_json(path) or {}
            sites = doc.get("sites") if isinstance(doc, dict) else doc
            sites = list(sites or [])
            if build_osm is not None:
                try:
                    sites = build_osm.apply_corrections(sites, self.corrections[state])
                except Exception:
                    pass
            index = {}
            for row in sites:
                if row.get("lat") is None or row.get("lon") is None:
                    continue
                index.setdefault((round(float(row["lat"]), 4), round(float(row["lon"]), 4)), []).append(row)
            self.rows[state] = index
        dv = _load_json(DATAVIC_FILE) or {}
        self.datavic = dv.get("camps") if isinstance(dv, dict) else {}
        self.datavic = self.datavic if isinstance(self.datavic, dict) else {}
        self.tas_parks = {}
        try:
            with open(os.path.join(ROOT, "data", "tas", "tas-camp-park-map.v2.csv"), encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    name = (row.get("reserve_name") or "").strip()
                    if name:
                        self.tas_parks[(row.get("camp_name") or "").strip().casefold()] = name
        except OSError:
            pass
        # George field sources (george-sources.csv): source and checked date per displayed field.
        self.sources = {}
        try:
            with open(os.path.join(ROOT, "data", "town-pages-v2-sources.csv"), encoding="utf-8") as handle:
                for row in csv.DictReader(handle):
                    self.sources.setdefault((row.get("state"), row.get("camp_slug")), {})[row.get("field")] = row
        except OSError:
            pass
        parks = _load_json("data/town-pages-v2-parks.json") or {}
        self.park_lookup = parks if isinstance(parks, dict) else {}
        self.sa_parks = {}
        doc = _load_json("data/act-sa/inventory/official-campgrounds.json") or {}
        for row in (doc.get("campgrounds") or []) if isinstance(doc, dict) else []:
            name = (row.get("park_name") or "").strip()
            if not name:
                continue
            for bid in row.get("booking_ids") or [row.get("booking_id")]:
                if bid:
                    self.sa_parks[str(bid)] = name

    def osm_row(self, state, camp):
        index = self.rows.get(state) or {}
        osm_id = camp.get("osm_id")
        hits = index.get((round(float(camp["lat"]), 4), round(float(camp["lon"]), 4))) or []
        if osm_id:
            for row in hits:
                if row.get("osm_id") == osm_id:
                    return row
            for rows in index.values():
                for row in rows:
                    if row.get("osm_id") == osm_id:
                        return row
        if len(hits) > 1:
            same = [r for r in hits if (r.get("name") or "").casefold() in {
                (camp.get("name") or "").casefold(), (camp.get("former_name") or "").casefold()}]
            hits = same or hits
        return hits[0] if hits else None

    def correction(self, state, camp):
        row = self.osm_row(state, camp)
        if not row:
            return {}, None
        corr = (self.corrections.get(state) or {}).get(row.get("osm_id"))
        return (corr if isinstance(corr, dict) else {}), row


_PROV = None


def provenance():
    global _PROV
    if _PROV is None:
        _PROV = Provenance()
    return _PROV


GEORGE_OFFICIAL = ("official", "council tourism/community")


def george_field(state, camp, field):
    """George's source row for one field, or None when the camp is not in his file."""
    rows = provenance().sources.get((state, camp.get("slug") or ""))
    if rows is None:
        return None
    return rows.get(field) or {}


def george_official(row):
    if not row:
        return False
    prov = str(row.get("field_provenance") or "").strip().lower()
    if not (prov.startswith("official") or prov in GEORGE_OFFICIAL):
        return False
    if prov.startswith("official inventory") and not prov.endswith(("parks_sa)", "(council)")):
        return False
    url = str(row.get("source_url") or "").strip()
    date = str(row.get("checked_date") or "").strip()
    return url.startswith("http") and _dated(date)


def _official_record(corr):
    if not corr or not _dated(corr.get("checked_date")):
        return False
    return any(official_source_url(corr.get(k)) for k in ("source_url", "source_url2"))


def classify(state, camp):
    """(verified, reason). Real data: official agency dataset, or an OSM camp whose
    correction has a dated official source that names it as camping."""
    slug = camp.get("slug") or ""
    source = camp.get("source") or ""
    if slug in GEORGE_EXTRA_VERIFIED:
        return True, "george-extra"
    if source in AGENCY_SOURCES:
        return True, "agency"
    if source in UNVERIFIED_SOURCES or source != "osm":
        return False, "not-official"
    corr, row = provenance().correction(state, camp)
    if not _official_record(corr):
        return False, "osm-only"
    category = str((row or {}).get("category") or corr.get("category") or "")
    if category == "rest_area" and slug not in GEORGE_EXTRA_VERIFIED:
        # Roadside rest area: only when the official source confirms camping.
        if str((row or {}).get("osm_id") or "").startswith("new:"):
            return True, "council-batch"
        urls = [corr.get("source_url"), corr.get("source_url2")]
        good = [u for u in urls if official_source_url(u)]
        text = " ".join(str(corr.get(k) or "") for k in ("description", "source_note")).lower()
        confirms = re.search(r"overnight|camping", text) and not re.search(r"no camping|not permitted|camping (is )?not", text)
        if good and confirms:
            return True, "rest-confirmed"
        return False, "rest-area"
    return True, "official-source"


def field_record(state, camp):
    """The record that carries official field values for this camp, or {}."""
    source = camp.get("source") or ""
    if source == "datavic":
        prov = provenance()
        rec = prov.datavic.get(str(camp.get("id")))
        if not isinstance(rec, dict):
            rec = next((v for v in prov.datavic.values() if isinstance(v, dict) and v.get("slug") == camp.get("slug")), None)
        return rec if isinstance(rec, dict) else {}
    if source == "osm":
        corr, _row = provenance().correction(state, camp)
        if not isinstance(corr, dict):
            return {}
        rows = provenance().sources.get((state, camp.get("slug") or ""))
        if rows is not None:
            return corr if any(george_official(r) for f, r in rows.items() if not f.startswith("(record")) else {}
        if _official_record(corr) or (camp.get("slug") in GEORGE_EXTRA_VERIFIED and _dated(corr.get("checked_date"))):
            return corr
    return {}


def _yn(value):
    if isinstance(value, bool):
        return value
    text = str(value or "").strip().lower()
    if not text or text in MISSING:
        return None
    if text.startswith("yes") or text in ("true", "1", "y"):
        return True
    if text.startswith("no") or text in ("false", "0", "n"):
        return False
    return None


def camp_facts(state, camp, verified, scrub=None):
    """Display facts for one camp, only from fields George marked reliable."""
    scrub = scrub or (lambda s: s)
    facts = {"fee": "", "place": "", "toilets": None, "dogs": None, "dogs_text": "", "water": None,
             "caravans": None, "motorhomes": None, "access": "", "fourwd": False, "booking": ""}
    source = camp.get("source") or ""
    category = str(camp.get("category") or "").strip()
    rec = field_record(state, camp) if verified else {}
    if source == "osm":
        if "category" in FIELD_ALLOWLIST and "category" in rec and not _missing(rec.get("category")):
            facts["place"] = category
    elif source in AGENCY_SOURCES:
        facts["place"] = category
    if facts["place"].strip().lower() in ("free", "paid", "donation", "camp"):
        facts["place"] = ""
    if verified and "fee_type" in FIELD_ALLOWLIST:
        fee = str(rec.get("fee_type") or "").strip().lower()
        if fee in ("free", "paid", "donation"):
            facts["fee"] = fee
        elif category.startswith("Paid") and "Parks Victoria" in category:
            facts["fee"] = "paid"
    if not verified or not rec:
        if verified:
            _gate_with_george(state, camp, facts, category)
        return facts
    if "toilets" in FIELD_ALLOWLIST:
        facts["toilets"] = _yn(rec.get("toilets"))
    if "dogs" in FIELD_ALLOWLIST and not _missing(rec.get("dogs")):
        facts["dogs"] = _yn(rec.get("dogs"))
        facts["dogs_text"] = scrub(str(rec.get("dogs")).strip())
    if "water" in FIELD_ALLOWLIST:
        for key in ("drinking_water", "potable_water", "water_tap"):
            if key in rec and not _missing(rec.get(key)):
                facts["water"] = _yn(rec.get(key))
                break
    if "suits" in FIELD_ALLOWLIST and not _missing(rec.get("suits")):
        suits = str(rec.get("suits")).lower()
        # classify.py gives showgrounds a default suits value; that is not a source.
        if str(camp.get("category") or "") != "Showground":
            facts["caravans"] = "caravan" in suits
            facts["motorhomes"] = "motorhome" in suits or "rv" in suits.split("|")
    if "access" in FIELD_ALLOWLIST and state != "qld":
        parts = [str(rec.get(k)).strip() for k in ("access_notes", "access", "vehicle_notes") if not _missing(rec.get(k))]
        facts["access"] = scrub(" ".join(parts)).strip()
    access_all = " ".join(str(rec.get(k) or "") for k in ("access_notes", "access", "vehicle_notes", "suits"))
    facts["fourwd"] = bool(re.search(r"\b4wd only\b", access_all, re.I))
    if "booking" in FIELD_ALLOWLIST:
        raw = rec.get("booking_required", rec.get("booking"))
        if not _missing(raw):
            facts["booking"] = str(raw).strip()
    _gate_with_george(state, camp, facts, category)
    return facts


GEORGE_FIELD_OF = {
    "place": "category", "fee": "fee", "toilets": "toilets", "dogs": "dogs", "water": "water",
    "suits": "suits", "access": "access_notes", "booking": "booking",
}


def _gate_with_george(state, camp, facts, category):
    """Keep a field only when george-sources.csv gives it an official source and checked date."""
    rows = provenance().sources.get((state, camp.get("slug") or ""))
    if rows is None:
        return
    source = camp.get("source") or ""
    for key, field in GEORGE_FIELD_OF.items():
        if key == "place" and source in AGENCY_SOURCES:
            continue  # the agency dataset's own category
        if not george_official(rows.get(field)):
            if key in ("toilets", "dogs", "water"):
                facts[key] = None
            elif key == "suits":
                facts["caravans"] = facts["motorhomes"] = None
            elif key == "access":
                facts["access"] = ""
                facts["fourwd"] = False
            else:
                facts[key] = ""
            if key == "dogs":
                facts["dogs_text"] = ""
    # Donation stays separate from free. Only an official donation fee counts.
    fee_row = rows.get("fee") or {}
    if george_official(fee_row) and str(fee_row.get("displayed_value") or "").strip().lower().startswith("donation"):
        facts["fee"] = "donation"
    if facts["fee"] == "free" and str(camp.get("fee_type") or "").strip().lower() == "donation":
        facts["fee"] = "donation"


def bearing(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    deg = (math.degrees(math.atan2(y, x)) + 360) % 360
    return DIRECTIONS[int((deg + 22.5) // 45) % 8]


def distance_direction(dist, direction):
    text = f"{dist:.1f} km"
    if direction and text != "0.0 km":
        text += " " + direction
    return text


def group_of(dist):
    if dist <= 10:
        return 0
    if dist <= 20:
        return 1
    return 2


GROUP_LABELS = ("0–10 km", "10–20 km", "20–30 km")
FEE_LABELS = {"free": "Free", "paid": "Paid", "donation": "Donation"}


TRAIL_NAMES = ("wild south coast way",)


def _park_label(name):
    name = str(name or "").strip()
    if not name or name.casefold() in TRAIL_NAMES:
        return ""
    return name


def parks_of(state, camp):
    return [p for p in (_park_label(x) for x in _parks_raw(state, camp)) if p]


def _parks_raw(state, camp):
    lookup = provenance().park_lookup
    if state == "nsw":
        hit = (lookup.get("nsw") or {}).get(camp.get("slug") or "")
        if hit:
            return [("near " + hit[0]) if hit[1] == "near" else hit[0]]
        return []
    if state == "vic":
        name = (lookup.get("vic") or {}).get(camp.get("slug") or "")
        return [name] if name else []
    if camp.get("parks"):
        return [p for p in camp["parks"] if p]
    prov = provenance()
    if state == "tas":
        name = prov.tas_parks.get((camp.get("name") or "").strip().casefold())
        return [name] if name else []
    if state == "sa":
        ids = []
        for key in ("booking_id", "booking_ids"):
            value = camp.get(key)
            if isinstance(value, list):
                ids += [str(v) for v in value]
            elif value:
                ids.append(str(value))
        for bid in ids:
            if bid in prov.sa_parks:
                return [prov.sa_parks[bid]]
    return []


def prepare_state(state, camps, chosen, ctx):
    """Build the town data objects for one state. ctx carries build helpers."""
    slug = state["slug"]
    index = town_pages.CampIndex(camps)
    scrub = ctx.get("scrub") or (lambda s: s)
    for camp in camps:
        ok, why = classify(slug, camp)
        camp["_v2_verified"] = ok
        camp["_v2_reason"] = why
        camp["_v2_facts"] = camp_facts(slug, camp, ok, scrub)
    for town in chosen:
        entries = []
        seen = set()
        for dist, i in index.within(town["lat"], town["lon"], town_pages.RADIUS_KM):
            camp = index.camps[i]
            url = ctx["camp_url"](camp)
            if url in seen:
                continue
            seen.add(url)
            entries.append({
                "camp": camp, "dist": dist, "url": url,
                "dir": bearing(town["lat"], town["lon"], camp["lat"], camp["lon"]),
                "verified": bool(camp.get("_v2_verified")),
            })
        entries.sort(key=lambda x: (x["dist"], (x["camp"].get("name") or "").casefold()))
        town["v2"] = {
            "entries": entries,
            "verified": [x for x in entries if x["verified"]],
            "unverified": [x for x in entries if not x["verified"]],
        }
        town["v2_count"] = len(town["v2"]["verified"])
        town["v2_noindex"] = town["v2_count"] < TOWN_INDEX_MIN_VERIFIED
    for town in chosen:
        others = []
        for other in chosen:
            if other is town:
                continue
            d = town_pages.km(town["lat"], town["lon"], other["lat"], other["lon"])
            others.append((d, other["name"].casefold(), other, bearing(town["lat"], town["lon"], other["lat"], other["lon"])))
        others.sort(key=lambda x: (x[0], x[1]))
        town["v2"]["others"] = others[:3]
    return chosen


def second_town_links(camps, chosen):
    """Camp -> second-nearest town within 30 km, keeping the nearest link as it is."""
    for camp in camps:
        near = []
        for town in chosen:
            d = town_pages.km(camp["lat"], camp["lon"], town["lat"], town["lon"])
            if d <= town_pages.RADIUS_KM:
                near.append((d, town["name"].casefold(), town))
        near.sort(key=lambda x: (x[0], x[1]))
        first = camp.get("town_page")
        rest = [t for _d, _n, t in near if t["url"] != first]
        if first and rest:
            camp["town_page_2"] = rest[0]["url"]
            camp["town_page_2_name"] = rest[0].get("label") or rest[0]["name"]
        elif not first and near:
            pass


def region_extra_towns(key, chosen):
    """Towns centred in another region that list camps from this region."""
    out = []
    for town in chosen:
        if (town.get("region") or "") == key:
            continue
        if any((x["camp"].get("region") or "") == key for x in town.get("v2", {}).get("verified", [])):
            out.append(town)
    return out



STYLE = """<style>
.town-v2-summary p{margin:.2rem 0}
.town-v2 table th.group{background:#f3f1ea;text-align:left}
.town-v2 .park{display:block;font-size:.85rem;color:#555}
.town-v2 details{margin:.6rem 0}
.town-v2 details summary{cursor:pointer;font-weight:600}
@media (max-width:640px){
.town-v2 table,.town-v2 thead,.town-v2 tbody,.town-v2 tr,.town-v2 td,.town-v2 th{display:block}
.town-v2 thead{position:absolute;left:-9999px}
.town-v2 tr[data-url]{border:1px solid #e3e0d6;border-radius:8px;margin:0 0 .5rem;padding:.3rem .2rem;background:#fff}
.town-v2 td{border:0;padding:.15rem .5rem}
.town-v2 td[data-label]:before{content:attr(data-label) ": ";font-weight:600;color:#444}
.town-v2 .table-wrap{overflow:visible}
}
</style>"""

SYNC_JS = """<script>
(function () {
  var table = document.getElementById("camp-list");
  if (!table) return;
  function sync() {
    var box = document.querySelector('#camp-filters input[data-flag="toilets"]');
    var rows = table.querySelectorAll('tbody tr[data-url]');
    rows.forEach(function (row) {
      if (box && box.checked && row.getAttribute("data-toilets") !== "1") row.hidden = true;
    });
    table.querySelectorAll("tbody").forEach(function (body) {
      var head = body.querySelector("tr.group-head");
      if (!head) return;
      var any = false;
      body.querySelectorAll("tr[data-url]").forEach(function (row) { if (!row.hidden) any = true; });
      head.hidden = !any;
    });
  }
  document.addEventListener("change", function (ev) {
    if (ev.target && ev.target.closest && ev.target.closest("#camp-filters")) setTimeout(sync, 0);
  });
  document.addEventListener("click", function (ev) {
    if (ev.target && ev.target.closest && (ev.target.closest("#filter-clear") || ev.target.closest("#camp-filters"))) setTimeout(sync, 0);
  });
  sync();
})();
<\/script>"""


def _plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def _camp_name(entry, town_label):
    camp = entry["camp"]
    name = camp.get("page_name") or camp.get("name") or ""
    if name.strip().casefold() in GENERIC_NAMES:
        name = name.strip()[:1].upper() + name.strip()[1:] + f" near {town_label}"
    return name


def _filters(verified, ctx):
    """Existing filter controls, limited to options that match a verified camp, plus Toilets."""
    facts = [x["camp"]["_v2_facts"] for x in verified]
    camps = [x["camp"] for x in verified]
    costs = []
    if any(f["fee"] == "free" for f in facts):
        costs.append(("free", "Known to be free"))
    if any(f["fee"] == "paid" for f in facts):
        costs.append(("paid", "Known to be paid"))
    if any(f["fee"] == "donation" for f in facts):
        costs.append(("donation", "Donation"))
    type_order = ("Showground", "Council", "Rest area", ctx.get("type_filter") or "")
    present = {c.get("type_filter") or "" for c in camps}
    types = [t for t in type_order if t and t in present]
    toggles = []
    if any(f["dogs"] is True for f in facts):
        toggles.append(("dogs", "Dogs OK"))
    if any(f["caravans"] is True for f in facts):
        toggles.append(("caravans", "Known to suit caravans"))
    if any(f["motorhomes"] is True for f in facts):
        toggles.append(("motorhomes", "Known to suit motorhomes"))
    if any(f["toilets"] is True for f in facts):
        toggles.append(("toilets", "Toilets"))
    total = f"{len(verified):,}"

    def pop(key, title, body):
        return (f'<div class="filter-pop"><button type="button" class="filter-btn" id="filter-btn-{key}" aria-expanded="false" aria-haspopup="true" aria-controls="filter-panel-{key}">'
                f'<span class="filter-btn-label">{title}</span><span class="filter-caret" aria-hidden="true"> ▾</span></button>'
                f'<div id="filter-panel-{key}" class="filter-panel" role="group" aria-labelledby="filter-btn-{key}" hidden>'
                f'<p class="filter-panel-title">{title}</p>{body}</div></div>')
    pops = ""
    if costs:
        pops += pop("cost", "Cost", '<div class="filter-row">' + "".join(
            f'<label><input type="checkbox" name="cost" value="{k}"> {lab}</label>' for k, lab in costs) + "</div>")
    if types:
        pops += pop("type", "Type", '<div class="filter-row">' + "".join(
            f'<label><input type="checkbox" name="type" value="{e(t)}"> {e(t)}</label>' for t in types) + "</div>")
    if toggles:
        pops += pop("facilities", "Facilities", '<p class="filter-note">These filters only show sites where the detail is confirmed.</p><div class="filter-row">' + "".join(
            f'<label><input type="checkbox" data-flag="{k}"> {lab}</label>' for k, lab in toggles) + "</div>")
    hide = '<label class="hide-closed"><input type="checkbox" data-flag="hide-closed"> Hide closed</label>' if any(
        c.get("status") == "closed" for c in camps) else ""
    return f'''<button type="button" id="filter-backdrop" class="filter-backdrop" hidden aria-label="Close filters"></button><div class="finder"><div class="town-search"><label class="sr" for="town-search">Search by town or camp name</label><div class="town-row"><input id="town-search" type="search" role="combobox" placeholder="Search by town or camp name" autocomplete="off" enterkeyhint="search" aria-autocomplete="list" aria-haspopup="listbox" aria-controls="town-suggest" aria-expanded="false"><button type="button" id="town-clear" hidden>Clear</button></div><ul id="town-suggest" role="listbox" aria-label="Towns and camps" hidden></ul></div>
<button type="button" class="filter-btn filters-all" id="filters-all" aria-expanded="false" aria-controls="camp-filters"><span class="filter-btn-label">Filters</span></button>
<div class="filters" id="camp-filters"><div class="filter-sheet-top"><p class="filter-sheet-title" id="filter-sheet-title">Filters</p><button type="button" class="filter-sheet-close" id="filter-sheet-close" aria-label="Close filters">×</button></div><div class="filter-sheet-body">{pops}<div class="filter-status">{hide}<span class="filter-status-rule" aria-hidden="true"></span><p id="filter-count" class="filter-count" aria-live="polite">Showing {total} of {total} camps</p></div></div><div class="filter-sheet-bottom"><button type="button" class="filter-done" id="filter-done">Show {total} camps</button></div></div></div>
<div id="town-results" aria-live="polite"></div>'''


def _flag(value):
    if value is True:
        return "1"
    if value is False:
        return "0"
    return ""


def _row_attrs(entry):
    camp = entry["camp"]
    f = camp["_v2_facts"]
    return (f'data-slug="{e(camp["slug"])}" data-url="{e(entry["url"])}" data-type="{e(camp.get("type_filter") or "")}" '
            f'data-cost="{e(f["fee"] if f["fee"] in ("free", "paid", "donation") else "")}" data-status="{e(camp["status"])}" '
            f'data-dogs="{_flag(f["dogs"])}" data-caravans="{_flag(f["caravans"])}" data-motorhomes="{_flag(f["motorhomes"])}" '
            f'data-toilets="{_flag(f["toilets"])}"')


def _facilities(entry):
    f = entry["camp"]["_v2_facts"]
    items = []
    if f["fourwd"]:
        items.append("4WD only")
    elif f["access"]:
        text = f["access"]
        if re.search(r"walk[- ]in only", text, re.I):
            items.append("Walk-in only")
        elif len(text) <= 60:
            items.append(e(text))
        else:
            items.append(f'<a href="{e(entry["url"])}">Access notes</a>')
    if f["toilets"] is True:
        items.append("Toilets")
    elif f["toilets"] is False:
        items.append("Toilets: no")
    if f["dogs"] is True:
        text = f["dogs_text"]
        if text.lower() in ("yes", "true", ""):
            items.append("Dogs OK")
        elif text.lower().startswith("yes"):
            items.append(e("Dogs: " + text))
        else:
            items.append(e("Dogs: " + text))
    elif f["dogs"] is False:
        items.append("Dogs: no")
    if f["water"] is True:
        items.append("Drinking water")
    elif f["water"] is False:
        items.append("Drinking water: no")
    suits = []
    if f["caravans"] is True:
        suits.append("caravans")
    if f["motorhomes"] is True:
        suits.append("motorhomes")
    if suits:
        items.append("Suits " + " and ".join(suits))
    if f["booking"] and len(items) < 4 and f["booking"].lower().startswith("yes"):
        items.append("Book ahead")
    return "; ".join(items[:4])


def render(town, ctx):
    """Return (title, description, body, ld_objects, head) for one town page."""
    state = ctx["state"]
    slug = state["slug"]
    abbrev = state.get("abbrev") or slug.upper()
    regions = ctx["regions"]
    label = town.get("label") or town["name"]
    data = town["v2"]
    V, U = data["verified"], data["unverified"]
    region_key = town.get("region") or ""
    region_name = regions[region_key][0] if region_key in regions else ""
    state_name = state.get("name") or ""
    region_is_state = (not region_name) or region_name.strip().casefold() == state_name.strip().casefold()
    badge = ctx["badge"]

    crumbs_items = [("Home", "/"), (state_name, f"/{slug}/")]
    if not region_is_state:
        crumbs_items.append((region_name, f"/{slug}/{region_key}/"))
    crumbs_items.append((f"Camping near {label}", town["url"]))

    n = len(V)
    lines = []
    if n:
        lines.append(f"{_plural(n, 'camp', 'camps')} within 30 km of {label}, {abbrev}.")
    facts = [x["camp"]["_v2_facts"] for x in V]
    bits = []
    for count, word in ((sum(f["fee"] == "free" for f in facts), "free"),
                        (sum(f["fee"] == "paid" for f in facts), "paid"),
                        (sum(f["fee"] == "donation" for f in facts), "donation"),
                        (sum(f["toilets"] is True for f in facts), "with toilets"),
                        (sum(f["dogs"] is True for f in facts), "dogs OK"),
                        (sum(f["fourwd"] for f in facts), "4WD only")):
        if count:
            bits.append(f"{count} {word}")
    if bits:
        lines.append("; ".join(bits) + ".")
    closed = [x for x in V if x["camp"].get("status") == "closed"]
    checks = [x for x in V if x["camp"].get("status") == "check"]
    all_check = bool(V) and len(checks) == len(V)
    check_sentence = "Check with the operator." if all_check else "Check before you travel."
    status_bits = []
    if closed:
        status_bits.append(f"{len(closed)} closed")
    if checks:
        status_bits.append(f"{len(checks)} to check")
    lines.append(("; ".join(status_bits) + ". " if status_bits else "") + check_sentence)
    lines.append("Distances are straight-line, not by road.")
    summary = '<div class="town-v2-summary">' + "".join(f"<p>{e(x)}</p>" for x in lines) + "</div>"

    alerts = ctx.get("alerts") or ""
    closure_items = []
    for x in sorted(closed, key=lambda x: x["dist"]):
        detail = town_pages.closure_text(x["camp"])
        closure_items.append(f'<li><a href="{e(x["url"])}">{e(_camp_name(x, label))}</a> — Closed.' + (f" {e(detail)}" if detail else "") + "</li>")
    upcoming = [x for x in V if x["camp"].get("status") != "closed" and (x["camp"].get("upcoming_closure") or {})]
    for x in sorted(upcoming, key=lambda x: x["dist"]):
        detail = town_pages.closure_text(x["camp"])
        closure_items.append(f'<li><a href="{e(x["url"])}">{e(_camp_name(x, label))}</a> — Upcoming closure.' + (f" {e(detail)}" if detail else "") + "</li>")
    has_camp_closure = bool(closure_items)
    closure_html = alerts
    if closure_items:
        closure_html = '<h2>Closure info</h2>' + alerts + '<ul class="closure-list">' + "".join(closure_items) + "</ul>"

    columns = ["Camp", "Straight-line"]
    type_values, fac_values = {}, {}
    for x in V:
        f = x["camp"]["_v2_facts"]
        fee_label = FEE_LABELS.get(f["fee"], "")
        if fee_label and f["place"].lower().startswith(fee_label.lower()):
            fee_label = ""
        type_values[x["url"]] = "; ".join(p for p in (f["place"], fee_label) if p)
        fac_values[x["url"]] = _facilities(x)
    show_type = any(type_values.values())
    show_fac = any(fac_values.values())
    if show_type:
        columns.append("Type and fees")
    if show_fac:
        columns.append("Facilities and access")
    columns.append("Status")
    head = "".join(f'<th scope="col">{c}</th>' for c in columns)
    bodies = []
    for g in range(3):
        rows = [x for x in V if group_of(x["dist"]) == g]
        if not rows:
            continue
        out = [f'<tr class="group-head"><th scope="rowgroup" colspan="{len(columns)}" class="group">{GROUP_LABELS[g]}</th></tr>']
        for x in rows:
            camp = x["camp"]
            parks = parks_of(slug, camp)
            park = f'<span class="park">{e(parks[0])}</span>' if len(parks) == 1 else ""
            cells = [f'<td><a href="{e(x["url"])}">{e(_camp_name(x, label))}</a>{park}</td>',
                     f'<td data-label="Straight-line">{distance_direction(x["dist"], x["dir"])}</td>']
            if show_type:
                cells.append(f'<td data-label="Type and fees">{e(type_values[x["url"]])}</td>')
            if show_fac:
                cells.append(f'<td data-label="Facilities and access">{fac_values[x["url"]]}</td>')
            cells.append(f'<td class="camp-badge" data-label="Status">{badge(camp)}</td>')
            out.append(f'<tr {_row_attrs(x)}>' + "".join(cells) + "</tr>")
        bodies.append("<tbody>" + "".join(out) + "</tbody>")
    table = ""
    filters = ""
    if V:
        filters = _filters(V, ctx)
        table = (f'<h2>Camps near {e(label)}</h2>{filters}<div class="table-wrap"><table id="camp-list" class="near-table">'
                 f'<thead><tr>{head}</tr></thead>' + "".join(bodies) + "</table></div>")
    unverified = ""
    if U:
        items = "".join(
            f'<li><a href="{e(x["url"])}">{e(_camp_name(x, label))}</a> <span class="muted">{distance_direction(x["dist"], x["dir"])}</span> {badge(x["camp"])}</li>'
            for x in sorted(U, key=lambda x: x["dist"]))
        unverified = f'<details class="unverified"><summary>Unverified, help us confirm ({len(U)})</summary><ul>{items}</ul></details>'
    empty_note = '<p id="filter-empty" class="filter-empty" hidden>No camps match these filters. <a href="#camp-filters" id="filter-clear">Clear filters</a></p>' if V else ""

    map_html = ""
    if V:
        map_items = []
        for x in V:
            c = dict(x["camp"])
            f = x["camp"]["_v2_facts"]
            c["cost"] = f["fee"] if f["fee"] in ("free", "paid", "donation") else ""
            c["fac_dogs"], c["fac_caravans"], c["fac_motorhomes"] = f["dogs"], f["caravans"], f["motorhomes"]
            map_items.append(c)
        map_html = (f'<h2>Map of camps within 30 km of {e(label)}</h2>'
                    + ctx["map_only"](map_items, f"Map of camps within 30 km of {label}", slug + "-near-" + town["slug"]))
    safety = ctx.get("safety") or ""

    fire_html = fire_section(slug)

    roads = {}
    for x in data["entries"]:
        for rc in x["camp"].get("nearby_closures") or []:
            # One item per road: variants of the same road notice are merged.
            key = (re.sub(r"\s+", " ", str(rc.get("name") or "")).strip().casefold(),
                   str(rc.get("type") or "").strip().casefold())
            if not key[0]:
                key = rc.get("id") or (rc.get("name"), rc.get("type"), rc.get("reason"), rc.get("reopens"))
            item = roads.setdefault(key, {"rc": rc, "dist": x["dist"], "camps": [], "reasons": []})
            item["dist"] = min(item["dist"], x["dist"])
            reason = clean_road_reason(rc.get("reason"))
            if reason and reason.casefold() not in {r.casefold() for r in item["reasons"]}:
                item["reasons"].append(reason)
            if x["verified"] and x not in item["camps"] and len(item["camps"]) < 3:
                item["camps"].append(x)
    road_html = ""
    if roads:
        ordered = sorted(roads.values(), key=lambda r: (r["dist"], str(r["rc"].get("name") or "")))

        def road_li(item):
            rc = item["rc"]
            text = " — ".join(p for p in (str(rc.get("name") or "").strip(), str(rc.get("type") or "").strip()) if p)
            reasons = item.get("reasons") or []
            reason = max(reasons, key=len) if reasons else ""
            links = ", ".join(f'<a href="{e(x["url"])}">{e(_camp_name(x, label))}</a>' for x in item["camps"])
            return f'<li>{e(text)}.' + (f" {e(reason)}." if reason else "") + (f" {links}" if links else "") + "</li>"
        first = "".join(road_li(i) for i in ordered[:5])
        rest = ordered[5:]
        more = ('<details><summary>Nearby road closures (' + str(len(rest)) + ')</summary><ul>'
                + "".join(road_li(i) for i in rest) + "</ul></details>") if rest else ""
        road_html = f'<h2>Nearby road closures</h2><ul>{first}</ul>{more}' + (ctx.get("roads_link") or "")

    region_counts = {}
    for x in V:
        rk = x["camp"].get("region") or ""
        if rk in regions:
            region_counts[rk] = region_counts.get(rk, 0) + 1
    order = []
    if region_key in regions:
        order.append(region_key)
    order += sorted((k for k in region_counts if k != region_key), key=lambda k: (-region_counts[k], regions[k][0].casefold()))
    region_items = []
    for k in order:
        rname = regions[k][0]
        count = region_counts.get(k, 0)
        suffix = f" ({_plural(count, 'camp', 'camps')})" if count else ""
        if rname.strip().casefold() == state_name.strip().casefold():
            region_items.append(f'<li><a href="/{slug}/">{e(state_name)} campgrounds</a>{suffix}</li>')
        else:
            region_items.append(f'<li><a href="/{slug}/{k}/">{e(rname)} campgrounds</a>{suffix}</li>')
    park_counts = {}
    for x in V:
        for p in parks_of(slug, x["camp"]):
            park_counts[p] = park_counts.get(p, 0) + 1
    park_items = [f'<li>{e(p)} ({_plural(c, "camp", "camps")})</li>' for p, c in sorted(park_counts.items(), key=lambda kv: (-kv[1], kv[0].casefold()))]
    regions_html = ""
    if region_items or park_items:
        regions_html = f'<h2>{"Regions and parks" if park_items else "Regions"}</h2><ul>' + "".join(region_items + park_items) + "</ul>"

    others_html = ""
    if data["others"]:
        items = "".join(
            f'<li><a href="{e(o["url"])}">Camping near {e(o.get("label") or o["name"])}</a> — {d:.1f} km {dr} in a straight line</li>'
            for d, _n, o, dr in data["others"])
        others_html = f'<h2>Camping near other towns</h2><ul class="town-links">{items}</ul>'

    reports_html = camper_reports(slug, V, label)

    body = (STYLE + ctx["crumb_nav"](crumbs_items) + f'<h1>Camping near {e(label)}</h1><div class="town-v2">'
            + summary + closure_html + table + empty_note + unverified + map_html + safety + fire_html + road_html
            + regions_html + others_html + reports_html + "</div>" + (ctx.get("signup") or "") + (ctx.get("news") or "")
            + (ctx.get("windows") or "") + SYNC_JS)

    # George: fire and alerts are link-out only, so no rating or ban value is shown.
    has_rating = False
    has_road = bool(roads)
    title = town_title(label, abbrev, has_camp_closure or has_road, has_rating)
    desc = town_description(label, abbrev, n, has_camp_closure, has_road, has_rating, False,
                            sum(f["fee"] == "free" for f in facts), sum(f["toilets"] is True for f in facts), all_check)

    site = ctx["site"]
    item_list = {"@context": "https://schema.org", "@type": "ItemList", "name": f"Camping near {label}",
                 "numberOfItems": len(V), "itemListElement": []}
    for i, x in enumerate(V):
        camp = x["camp"]
        item = {"@type": camp.get("ld_type") or "Campground", "@id": f"{site}{x['url']}#campground",
                "name": _camp_name(x, label), "url": site + x["url"],
                "geo": {"@type": "GeoCoordinates", "latitude": round(camp["lat"], 5), "longitude": round(camp["lon"], 5)},
                "address": {"@type": "PostalAddress", "addressRegion": abbrev, "addressCountry": "AU"}}
        parks = [p for p in parks_of(slug, camp) if not p.startswith("near ")]
        rk = camp.get("region") or ""
        if len(parks) == 1:
            item["containedInPlace"] = {"@type": "Place", "name": parks[0]}
        elif rk in regions:
            item["containedInPlace"] = {"@type": "AdministrativeArea", "name": regions[rk][0]}
        f = camp["_v2_facts"]
        if f["dogs"] is True or f["dogs"] is False:
            item["petsAllowed"] = f["dogs"]
        amenities = []
        for key, name_ in (("toilets", "Toilets"), ("water", "Drinking water")):
            if f[key] is True:
                amenities.append({"@type": "LocationFeatureSpecification", "name": name_, "value": True})
        if amenities:
            item["amenityFeature"] = amenities
        item_list["itemListElement"].append({"@type": "ListItem", "position": i + 1, "item": item})
    place_ld = {"@context": "https://schema.org", "@type": "Place", "name": town["name"], "url": site + town["url"],
                "description": " ".join(lines),
                "geo": {"@type": "GeoCoordinates", "latitude": round(town["lat"], 5), "longitude": round(town["lon"], 5)},
                "address": {"@type": "PostalAddress", "addressRegion": abbrev, "addressCountry": "AU"}}
    if region_name:
        place_ld["containedInPlace"] = {"@type": "AdministrativeArea", "name": region_name}
    lds = [ctx["crumbs"](crumbs_items), item_list, place_ld]
    head = '<meta name="robots" content="noindex,follow">' if town.get("v2_noindex") else ""
    return title, desc, body, lds, head


FIRE_LINKS = {
    "vic": ("https://www.cfa.vic.gov.au/warnings-and-restrictions/fire-bans-ratings-and-restrictions/total-fire-bans-fire-danger-ratings", "Check CFA fire danger"),
    "nsw": ("https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans", "Check NSW RFS fire danger ratings"),
    "qld": ("https://www.fire.qld.gov.au/safety-education/using-fire-outdoors/fire-bans-and-restrictions", "Check local fire bans (QFD)"),
    "sa": ("https://www.cfs.sa.gov.au/warnings-restrictions/restrictions/total-fire-bans-ratings/", "SA Country Fire Service ratings"),
    "tas": ("https://www.fire.tas.gov.au/total-fire-bans-fire-permits-burn-registrations/", "Tasmania Fire Service Total Fire Bans"),
}


def clean_road_reason(reason):
    """Drop a leading status word that contradicts the notice ("Open Road closed ...")."""
    text = re.sub(r"\s+", " ", str(reason or "")).strip()
    text = re.sub(r"^(?:open|closed\s*-\s*full|closed)\s+(?=(?:the\s+)?(?:road|track|trail)\b|closed\b|mine\b)", "", text, flags=re.I)
    text = re.sub(r"^open\b[\s:,-]*", "", text, flags=re.I)
    return text.strip()


def fire_section(slug):
    link = FIRE_LINKS.get(slug)
    if not link:
        return ""
    return (f'<h2>Fire danger</h2><p><a class="btn-alert" href="{e(link[0])}" target="_blank" rel="noopener noreferrer">{e(link[1])}</a></p>')


def town_title(label, abbrev, closures, rating):
    endings = []
    if closures and rating:
        endings.append("closures and fire danger")
    if rating:
        endings.append("fire danger")
    endings.append("camp conditions")
    for ending in endings:
        title = f"Camping near {label} {abbrev}: {ending}"
        if len(title) <= 60:
            return title
    return f"Camping near {label} {abbrev}"


def _join(items):
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def town_description(label, abbrev, n, camp_closure, roads, rating, ban, free, toilets, all_check):
    check = "Check with the operator." if all_check else "Check before you travel."
    features = []
    if camp_closure:
        features.append("closure info")
    if roads:
        features.append("nearby road closures")
    if rating:
        features.append("fire danger")
    if ban:
        features.append("total fire ban status")
    fact = ""
    if free:
        fact = f"{_plural(free, 'free camp', 'free camps')}."
    elif toilets:
        fact = f"{_plural(toilets, 'camp', 'camps')} with toilets."
    count = _plural(n, "camp", "camps")

    def build(feats, with_fact):
        start = f"Camping near {label}, {abbrev}: {count} within 30 km" if n else f"Camping near {label}, {abbrev}"
        if feats:
            start += ", " + _join(feats)
        parts = [start + "."]
        if with_fact and fact:
            parts.append(fact)
        parts.append(check)
        return " ".join(parts)
    feats = list(features)
    text = build(feats, True)
    if len(text) > 155:
        text = build(feats, False)
    while len(text) > 155 and feats:
        feats.pop()
        text = build(feats, False)
    return text


def camper_reports(slug, V, label):
    doc = _load_json("data/camper-reports.json") or {}
    rows = []
    for x in V:
        for r in ((doc.get(slug) or {}).get(x["camp"]["slug"]) or []):
            if r.get("visited"):
                rows.append((r["visited"], x))
    if not rows:
        return ""
    rows.sort(key=lambda t: t[0], reverse=True)
    items = "".join(f'<li><a href="{e(x["url"])}">{e(_camp_name(x, label))}</a> — Visited {e(_spoken(day))}</li>' for day, x in rows[:3])
    return ('<h2>Camper reports</h2><p class="muted">Sent in by visitors and not checked by the land manager. '
            'Conditions change, so check the official source before you go.</p><ul>' + items + "</ul>")


def _spoken(day):
    try:
        d = datetime.date.fromisoformat(str(day)[:10])
    except ValueError:
        return str(day)
    return f"{d.day} {d:%B %Y}"
