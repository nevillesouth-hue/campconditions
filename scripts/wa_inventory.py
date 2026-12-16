#!/usr/bin/env python3
"""Western Australia layers for a hidden preview. WA stays disabled.

Three parts, kept apart on purpose:

1. Camps: OpenStreetMap features from data/wa/wa-inventory.v1.csv. Only rows
   with decision "eligible" are published, the same OSM-only rule as Tasmania,
   South Australia and the Northern Territory drafts: an OSM-only record is held
   until an official page confirms it. Held and excluded rows stay out.
   Commercial caravan, holiday and tourist parks were excluded in that file.
2. Rest areas: Main Roads WA Road Stopping Places, CC BY 4.0, the rows whose
   own STAY_24_HOUR field is "Yes", roadhouses left out. A separate layer with
   its own region and the "Rest area" type. The wording never says camping is
   allowed, because no field in that layer says so.
3. Road events: Main Roads WA WebEOC road closures (and closure-type incidents),
   CC BY 4.0, read live at build time. Road-level information only. A road
   event never marks a camp or rest area closed.

Park Stay, DBCA park alerts and EmergencyWA are link-outs only. No DBCA, ATDW,
Landgate, CMCA, iOverlander or shire data is read here.
"""
import csv
import html
import json
import math
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ELIGIBLE = "eligible"
CAMP_REGION = "western-australia"
REST_REGION = "main-roads-rest-areas"

OSM_CREDIT = "© OpenStreetMap contributors (ODbL)"
OSM_URL = "https://www.openstreetmap.org/copyright"
MRWA_LICENCE = "CC BY 4.0"
MRWA_LICENCE_URL = "https://creativecommons.org/licenses/by/4.0/"
REST_SOURCE_URL = "https://catalogue.data.wa.gov.au/dataset/mrwa-road-stopping-places"
REST_LAYER_URL = "https://gisservices.mainroads.wa.gov.au/arcgis/rest/services/OpenData/RoadAssets_DataPortal/MapServer/19"
CLOSURES_SOURCE_URL = "https://catalogue.data.wa.gov.au/dataset/mrwa-webeoc-road-closures"
INCIDENTS_SOURCE_URL = "https://catalogue.data.wa.gov.au/dataset/mrwa-webeoc-road-incidents"
CLOSURES_LAYER = "https://services2.arcgis.com/cHGEnmsJ165IBJRM/arcgis/rest/services/WebEoc_RoadClosures/FeatureServer/4"
INCIDENTS_LAYER = "https://services2.arcgis.com/cHGEnmsJ165IBJRM/arcgis/rest/services/WebEoc_RoadIncidents/FeatureServer/1"
TRAVEL_MAP_URL = "https://www.mainroads.wa.gov.au/travelmap/"
QUERY = "/query?where=1%3D1&outFields=*&outSR=4326&f=json"

REST_CREDIT = ("Rest areas: Road Stopping Places, Main Roads Western Australia, licensed under CC BY 4.0. "
               "CampConditions shows only the stops Main Roads flags as 24-hour stays, leaves roadhouses out, and tidies capital letters in names.")
ROAD_CREDIT = "Road closures: WebEOC Road Closures and Road Incidents, Main Roads Western Australia, licensed under CC BY 4.0."
CAMP_CREDIT = "Camp locations: © OpenStreetMap contributors (ODbL)."

REST_LINE = ("Main Roads lists this as a 24-hour rest area. Main Roads' public guidance is that 24-hour rest areas are not intended for camping, "
             "and stopping should not exceed 24 consecutive hours. Check the signs on arrival — the signs are what apply.")
# Lex, 29 Nov 2026. Nev still has to approve the legal wording before WA is published.
REST_BLURB = ("Rest areas Main Roads WA lists as 24-hour stops. Main Roads says these are not intended for camping, "
              "and stopping should not exceed 24 consecutive hours. Check signs on arrival.")
REST_STATUS = "Check signs on arrival"
CAMP_STATUS = "Check before you go"
STATION_PRODUCT = "shire_listed_station_camp"
LEASED_PRODUCT = "council_confirmed_leased_park"
STATION_TYPE_LINE = "Station-managed camp, listed by the shire"
STATION_NOTE = "Managed by a station, not the shire. Check with operator before you go."
ROAD_RADIUS_KM = 20

LINK_OUTS = (
    ("Park Stay WA", "https://parkstay.dbca.wa.gov.au/"),
    ("Explore Parks WA park alerts", "https://alerts.dbca.wa.gov.au/"),
    ("EmergencyWA", "https://www.emergency.wa.gov.au/"),
)


def e(value):
    return html.escape(str(value or ""), quote=True)


def _path(key):
    import states
    rel = ((states.by_slug("wa").get("files") or {}).get(key) or "").strip()
    if not rel:
        raise SystemExit("WA config is missing files.%s" % key)
    return rel if os.path.isabs(rel) else os.path.join(ROOT, rel)


def _slug(name):
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def _unique_slug(name, seen, suffix):
    base = _slug(name) or "camp"
    tail = _slug(suffix) or "wa"
    candidate = base if base not in seen else f"{base}-{tail}"
    number = 2
    while candidate in seen:
        candidate = f"{base}-{tail}-{number}"
        number += 1
    candidate = candidate[:90].strip("-")
    seen.add(candidate)
    return candidate


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371.0 * 2 * math.asin(min(1.0, math.sqrt(a)))


def _blank_camp(slug, ident, name, lat, lon, region):
    return {
        "slug": slug, "id": ident, "name": name, "lat": round(lat, 6), "lon": round(lon, 6),
        "region": region, "status": "check", "closure": None, "upcoming_closure": None,
        "access": "", "about": "", "camping": "", "caravans": "", "site_class": "",
        "dis_access": None, "managed_by": "", "data_date": "", "nearby_closures": [],
        "source": "wa", "state_slug": "wa", "needs_review": False, "open_inferred": False,
        "wa_road_events": [],
    }


# ---------------------------------------------------------------- camps (OSM)

def _read_inventory(path=None):
    with open(path or _path("inventory"), encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def collapse_plan(rows, radius_km=0.5):
    """Eligible rows with the same name within radius_km collapse into the first one."""
    drop = {}
    kept = []
    for row in rows:
        name = (row.get("official_name") or "").strip().casefold()
        lat, lon = _number(row.get("lat")), _number(row.get("lon"))
        twin = next((k for k in kept if k[1] == name and km(lat, lon, k[2], k[3]) <= radius_km), None)
        if twin:
            drop[row["campground_record_id"]] = twin[0]
        else:
            kept.append((row["campground_record_id"], name, lat, lon))
    return drop


def load_camps(seen=None, path=None):
    """Eligible camps only. Council-checked first, in the file's own order."""
    seen = seen if seen is not None else set()
    rows = [row for row in _read_inventory(path) if (row.get("decision") or "").strip() == ELIGIBLE]
    drop = collapse_plan(rows)
    camps = []
    for row in rows:
        ident = (row.get("campground_record_id") or "").strip()
        if ident in drop:
            continue
        name = (row.get("official_name") or row.get("osm_name") or "").strip()
        lat, lon = _number(row.get("lat")), _number(row.get("lon"))
        if not ident or not name or lat is None or lon is None:
            continue
        product = (row.get("product_class") or "").strip()
        camp = _blank_camp(_unique_slug(name, seen, ident), ident, name, lat, lon, CAMP_REGION)
        camp.update({
            "category": "Camping area" if product == STATION_PRODUCT else ("Council park (leased)" if product == LEASED_PRODUCT else "Council park"),
            "wa_kind": "camp",
            "wa_council_checked": product.startswith("council_confirmed"),
            "wa_station_managed": product == STATION_PRODUCT,
            "wa_checked_on": (row.get("booking_page_checked_at_melbourne") or "").strip()[:10],
            "wa_product": product,
            "status_label": CAMP_STATUS,
            "osm_id": (row.get("osm_id") or "").strip(),
            "osm_url": (row.get("osm_url") or "").strip(),
            "lga": (row.get("lga") or "").strip() if (row.get("lga") or "").strip() != "unknown" else "",
            "council_url": (row.get("official_url") or "").strip() if (row.get("official_url") or "").startswith("https://") else "",
            "fee_type": {"no": "", "yes": "paid"}.get((row.get("fee_or_donation") or "").strip(), ""),
            "attribution": CAMP_CREDIT,
            "coordinate_source": "OSM",
        })
        if product == STATION_PRODUCT:
            camp["wa_type_line"] = STATION_TYPE_LINE
        elif product == LEASED_PRODUCT:
            camp["wa_type_line"] = "Council park (leased)"
        elif product.endswith("caravan_park"):
            camp["wa_type_line"] = "Council caravan park"
        else:
            camp["wa_type_line"] = "Council camp"
        camps.append(camp)
    groups = {}
    for camp in camps:
        groups.setdefault(camp["name"].casefold(), []).append(camp)
    for group in groups.values():
        if len(group) == 2:
            # Same council name at two points: label by position, not by an id.
            south, north = sorted(group, key=lambda c: c["lat"])
            south["source_ref"], north["source_ref"] = "south", "north"
    camps.sort(key=lambda c: (not c["wa_council_checked"],))
    load_camps.collapsed = dict(drop)
    load_camps.held = sum(1 for row in _read_inventory(path) if (row.get("decision") or "").strip() == "hold")
    load_camps.excluded = sum(1 for row in _read_inventory(path) if (row.get("decision") or "").strip() == "exclude")
    return camps


# ---------------------------------------------------------- rest areas (MRWA)

SMALL = {"and", "of", "the", "at", "on"}


def tidy_name(name):
    """Capital letters only. ALL-CAPS Main Roads names become title case."""
    text = re.sub(r"\s+", " ", str(name or "")).strip()
    if not text:
        return ""
    letters = [ch for ch in text if ch.isalpha()]
    if letters and all(ch.isupper() for ch in letters):
        words = []
        for i, word in enumerate(text.lower().split(" ")):
            if word in ("24hr", "24hrs"):
                words.append("24hr")
            elif word == "rtaa":
                words.append("RTAA")
            elif i and word in SMALL:
                words.append(word)
            else:
                words.append("/".join(part[:1].upper() + part[1:] for part in word.split("/")))
        text = " ".join(words)
    return re.sub(r"\(([a-z])", lambda m: "(" + m.group(1).upper(), text)


def tidy_lg(name):
    """Local government name without the (S), (T) or (C) type suffix."""
    return re.sub(r"\s*\((S|T|C)\)\s*$", "", tidy_name(name)).strip()


def rest_area_name(attrs):
    name = tidy_name(attrs.get("REST_AREA_NAME"))
    road = tidy_name(attrs.get("ROAD_NAME") or attrs.get("COMMON_USAGE_NAME"))
    if not name:
        lg = tidy_lg(attrs.get("LG_NAME"))
        return f"{road} 24-hour rest area" + (f" ({lg})" if lg else "")
    if not re.search(r"\b(rest|stop|bay|rtaa|area|parking)\b", name, re.I):
        name = f"{name} rest area"
    return name


def select_rest_rows(features):
    """24-hour stays from the layer's own field. Roadhouses are businesses, so they stay out."""
    out = []
    for feature in features or []:
        attrs = feature.get("attributes") or {}
        geom = feature.get("geometry") or {}
        if str(attrs.get("STAY_24_HOUR") or "").strip() != "Yes":
            continue
        if str(attrs.get("REST_AREA_TYPE") or "").strip() == "Roadhouse":
            continue
        if geom.get("x") is None or geom.get("y") is None:
            continue
        out.append(feature)
    return out


def load_rest_areas(seen=None, path=None):
    seen = seen if seen is not None else set()
    with open(path or _path("rest_areas"), encoding="utf-8") as handle:
        doc = json.load(handle)
    rows = select_rest_rows(doc.get("features"))
    camps = []
    for feature in rows:
        attrs, geom = feature["attributes"], feature["geometry"]
        ident = "MRWA-RSP-" + str(attrs.get("OBJECTID"))
        name = rest_area_name(attrs)
        camp = _blank_camp(_unique_slug(name, seen, ident), ident, name, float(geom["y"]), float(geom["x"]), REST_REGION)
        camp.update({
            "category": "Rest area",
            "wa_kind": "rest_area",
            "status_label": REST_STATUS,
            "rest_note": REST_LINE,
            "ld_type": "Place",
            "attribution": REST_CREDIT,
            "coordinate_source": "Main Roads WA",
            "data_date": doc.get("fetched_date") or "",
            "wa_rest": {
                "road": tidy_name(attrs.get("ROAD_NAME")),
                "type": attrs.get("REST_AREA_TYPE") or "",
                "lg": tidy_lg(attrs.get("LG_NAME")),
                "region": attrs.get("RA_NAME") or "",
                "toilets": attrs.get("NUMBER_OF_TOILETS"),
                "tables": attrs.get("NUMBER_OF_TABLES"),
                "bins": attrs.get("NUMBER_OF_BINS"),
                "shelter": attrs.get("CONSTRUCTED_SHELTER") or "",
                "shade": attrs.get("NATURAL_SHADE") or "",
                "dump": attrs.get("EFFLUENT_DUMP_SITE") or "",
                "surface": attrs.get("SURFACE") or "",
                "ownership": attrs.get("OWNERSHIP") or "",
                "object_id": attrs.get("OBJECTID"),
            },
        })
        camps.append(camp)
    camps.sort(key=lambda c: c["name"].casefold())
    load_rest_areas.fetched_date = doc.get("fetched_date") or ""
    load_rest_areas.layer_rows = doc.get("layer_count")
    return camps


def refresh_rest_snapshot(out_path=None):
    """Maintainer step: re-read the public layer and keep the 24-hour rows in the snapshot."""
    import datetime as dt
    import urllib.request
    url = REST_LAYER_URL + QUERY
    req = urllib.request.Request(url, headers={"User-Agent": "CampConditions.au/0.1 (+https://campconditions.au)"})
    with urllib.request.urlopen(req, timeout=90) as response:
        doc = json.loads(response.read())
    features = doc.get("features") or []
    keep = [f for f in features if str((f.get("attributes") or {}).get("STAY_24_HOUR") or "").strip() == "Yes"]
    out = {
        "source": REST_SOURCE_URL,
        "layer": REST_LAYER_URL,
        "licence": MRWA_LICENCE,
        "licence_url": MRWA_LICENCE_URL,
        "attribution": "Road Stopping Places, Main Roads Western Australia",
        "fetched_date": dt.datetime.now().astimezone().date().isoformat(),
        "layer_count": len(features),
        "note": "All rows whose STAY_24_HOUR field is Yes, roadhouses included. The build leaves roadhouses out.",
        "features": keep,
    }
    with open(out_path or _path("rest_areas"), "w", encoding="utf-8") as handle:
        json.dump(out, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    return len(features), len(keep)


# ------------------------------------------------------- road events (MRWA)

CLOSURE_WORDS = re.compile(r"\b(road closed|closed|closure|detour)\b", re.I)


def _clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _mercator_to_lonlat(x, y):
    lon = x / 6378137.0 * 180.0 / math.pi
    lat = (2 * math.atan(math.exp(y / 6378137.0)) - math.pi / 2) * 180.0 / math.pi
    return lon, lat


def _points(geometry, spatial_wkid):
    pts = []
    if not geometry:
        return pts
    if "x" in geometry and "y" in geometry:
        pts.append((geometry["x"], geometry["y"]))
    for path in geometry.get("paths") or []:
        pts.extend((p[0], p[1]) for p in path)
    if spatial_wkid in (102100, 3857):
        pts = [_mercator_to_lonlat(x, y) for x, y in pts]
    return pts


def parse_events(doc, kind):
    """Closures: every published row. Incidents: only rows whose traffic wording says closed."""
    events = []
    if not isinstance(doc, dict):
        return events
    wkid = ((doc.get("spatialReference") or {}).get("latestWkid") or (doc.get("spatialReference") or {}).get("wkid") or 4326)
    for feature in doc.get("features") or []:
        attrs = feature.get("attributes") or {}
        if str(attrs.get("publishExt") or "Yes").strip() != "Yes":
            continue
        location = _clean(attrs.get("Location"))
        closure_type = _clean(attrs.get("ClosureTyp"))
        traffic = _clean(attrs.get("TrafficCon"))
        impact = _clean(attrs.get("TrafficImp"))
        if kind == "incident" and not CLOSURE_WORDS.search(" ".join((traffic, impact, closure_type))):
            continue
        points = _points(feature.get("geometry"), wkid)
        if not location or not points:
            continue
        events.append({
            "kind": kind,
            "location": location,
            "type": closure_type or _clean(attrs.get("IncidentTy")),
            "traffic": traffic,
            "impact": impact,
            "road": _clean(attrs.get("Road")),
            "region": _clean(attrs.get("Region")),
            "updated": _clean(attrs.get("UpdateDate") or attrs.get("EntryDate")),
            "points": points,
        })
    return events


def dedupe_events(events):
    """One row per road event. The closures layer wins over the incidents layer."""
    import digest_kit
    return digest_kit.dedupe_road_events(events)


def load_road_events(fetch):
    """Live read of both Main Roads layers. A failed read returns ok False and no events."""
    fixture = (os.environ.get("CAMPCONDITIONS_WA_ROAD_FIXTURE") or "").strip()
    if fixture:
        if not (os.environ.get("CAMPCONDITIONS_PREVIEW") or "").strip():
            raise SystemExit("CAMPCONDITIONS_WA_ROAD_FIXTURE is for local previews only")
        with open(fixture, encoding="utf-8") as handle:
            doc = json.load(handle)
        events = dedupe_events(parse_events(doc, "closure"))
        return {"ok": True, "fixture": os.path.basename(fixture), "events": events, "closures": len(events), "incidents": 0}
    closures_doc = fetch("mrwa_road_closures", CLOSURES_LAYER + QUERY)
    incidents_doc = fetch("mrwa_road_incidents", INCIDENTS_LAYER + QUERY)
    ok = isinstance(closures_doc, dict) and not closures_doc.get("error")
    closures = parse_events(closures_doc, "closure") if ok else []
    incidents = parse_events(incidents_doc, "incident") if isinstance(incidents_doc, dict) and not incidents_doc.get("error") else []
    # Main Roads publishes most closures in both layers; list each road event once.
    events = dedupe_events(closures + incidents)
    return {"ok": ok, "fixture": "", "events": events, "closures": len(closures), "incidents": len(incidents),
            "duplicates": len(closures) + len(incidents) - len(events)}


def apply_road_events(camps, events, radius_km=ROAD_RADIUS_KM):
    """Road events within radius_km of a camp or rest area. Never changes status."""
    matched = 0
    for camp in camps:
        near = []
        for event in events:
            dist = min(km(camp["lat"], camp["lon"], lat, lon) for lon, lat in event["points"])
            if dist <= radius_km:
                near.append(dict(event, distance_km=round(dist, 1)))
        near.sort(key=lambda ev: ev["distance_km"])
        camp["wa_road_events"] = near[:5]
        if near:
            matched += 1
    return matched


def _event_li(event, with_distance=False):
    bits = [f"<strong>{e(event['location'])}</strong>"]
    if event.get("type"):
        bits.append(e(event["type"]))
    if event.get("impact"):
        bits.append(e(event["impact"]))
    if with_distance and event.get("distance_km") is not None:
        bits.append(f"about {e(event['distance_km'])} km away")
    if event.get("updated"):
        bits.append(f"updated {e(event['updated'])}")
    return "<li>" + " · ".join(bits) + "</li>"


def road_events_html(events, status, heading="Main Roads WA road closures and restrictions", built=""):
    """Hub block. Road-level only. Empty list says so plainly."""
    credit = (f'<p class="muted">{e(ROAD_CREDIT)} <a href="{MRWA_LICENCE_URL}">Licence</a> · '
              f'<a href="{CLOSURES_SOURCE_URL}">Closures data</a> · <a href="{INCIDENTS_SOURCE_URL}">Incidents data</a></p>')
    travel = f'<a href="{TRAVEL_MAP_URL}">Main Roads Travel Map</a>'
    if not (status or {}).get("ok"):
        return (f'<div class="box"><p><strong>{e(heading)}.</strong> Main Roads road closures and restrictions could not be read for this update. '
                f'Check the {travel} before you travel.</p>{credit}</div>')
    note = ""
    if (status or {}).get("fixture"):
        note = f'<p class="warn">Preview only: sample Main Roads closures from an earlier read ({e(status["fixture"])}), not current.</p>'
    if not events:
        body = (f"<p>Main Roads WA listed no road closures or restrictions in the feeds used for this update (as at {e(built)}). "
                f"Conditions can change. Check the {travel} before you travel.</p>")
    else:
        items = "".join(_event_li(ev) for ev in events[:10])
        body = (f"<p><strong>{e(heading)}.</strong> {len(events)} listed by Main Roads WA. Road-level information only: "
                f"a road closure does not mean a camp or rest area is closed.</p><ul>{items}</ul><p>Details: {travel}.</p>")
    return f'<div class="box">{note}{body}{credit}</div>'


def link_outs_html():
    links = " · ".join(f'<a href="{e(url)}">{e(name)}</a>' for name, url in LINK_OUTS)
    return f"<p>Check before you go: {links}.</p>"


# ------------------------------------------------------------ camp pages

def _yes(value):
    return str(value or "").strip() == "Yes"


def rest_facts_html(camp):
    rest = camp.get("wa_rest") or {}
    items = []
    if rest.get("road"):
        items.append(f"Road: {e(rest['road'])}")
    if rest.get("type"):
        items.append(f"Main Roads type: {e(rest['type'])}")
    if rest.get("lg"):
        items.append(f"Local government: {e(rest['lg'])}")
    toilets = rest.get("toilets")
    if isinstance(toilets, (int, float)):
        items.append("Toilets: " + ("yes" if toilets > 0 else "none listed"))
    tables = rest.get("tables")
    if isinstance(tables, (int, float)):
        items.append("Tables: " + ("yes" if tables > 0 else "none listed"))
    if rest.get("shelter"):
        items.append("Shelter: " + ("yes" if _yes(rest["shelter"]) else "none listed"))
    if rest.get("dump"):
        items.append("Dump point: " + ("yes" if _yes(rest["dump"]) else "none listed"))
    if not items:
        return ""
    return "<h2>What Main Roads lists</h2><ul>" + "".join(f"<li>{item}</li>" for item in items) + "</ul>"


def html_block(camp):
    """Condition block for a WA camp or rest area page."""
    bits = []
    if camp.get("wa_kind") == "rest_area":
        bits.append(f'<div class="box" id="camp-closure"><p><strong>{e(REST_LINE)}</strong></p></div>')
        bits.append(rest_facts_html(camp))
    else:
        bits.append('<div class="box" id="camp-closure"><p><strong>Check before you go.</strong> '
                    "We have no live status for this camp. No closure listed here does not mean it is open.</p></div>")
        bits.append(f"<p>Type: {e(camp.get('wa_type_line') or 'Council camp')}</p>")
        if camp.get("wa_station_managed"):
            if camp.get("lga"):
                bits.append(f"<p>Listed by: {e(camp['lga'])}</p>")
            bits.append(f"<p>{e(STATION_NOTE)}</p>")
        elif camp.get("lga"):
            bits.append(f"<p>Council: {e(camp['lga'])}</p>")
        if camp.get("council_url"):
            label = "Shire listing" if camp.get("wa_station_managed") else "Council page"
            bits.append(f'<p><a class="btn" href="{e(camp["council_url"])}">{label}</a></p>')
    near = camp.get("wa_road_events") or []
    if near:
        bits.append(f"<h2>Main Roads road closures and restrictions within {ROAD_RADIUS_KM} km</h2>"
                    "<p class=\"muted\">Road-level information. It does not mean this place is closed.</p><ul>"
                    + "".join(_event_li(ev, with_distance=True) for ev in near) + "</ul>")
    bits.append(link_outs_html())
    return "".join(bits)


def source_line(camp):
    if camp.get("wa_kind") == "rest_area":
        date = camp.get("data_date") or ""
        return (f'{e(REST_CREDIT)} <a href="{MRWA_LICENCE_URL}">CC BY 4.0</a> · '
                f'<a href="{REST_SOURCE_URL}">Source</a>' + (f" · snapshot {e(date)}" if date else ""))
    osm = camp.get("osm_url") or ""
    link = f' · <a href="{e(osm)}">OpenStreetMap feature</a>' if osm.startswith("https://www.openstreetmap.org/") else ""
    return f'Camp location: <a href="{OSM_URL}">{e(OSM_CREDIT)}</a>{link}'


def list_note(camp):
    if camp.get("wa_kind") == "rest_area":
        return "Main Roads 24-hour rest area"
    if camp.get("wa_road_events"):
        return f"Main Roads: {len(camp['wa_road_events'])} road notices within {ROAD_RADIUS_KM} km"
    return camp.get("wa_type_line") or ""


def page_title(camp, abbrev="WA"):
    """Rest area title: name, road, state. Never the word camping."""
    name = camp.get("page_name") or camp["name"]
    road = (camp.get("wa_rest") or {}).get("road") or ""
    if road and road.casefold() not in name.casefold():
        return f"{name}, {road} {abbrev} | CampConditions.au"
    return f"{name} {abbrev} | CampConditions.au"


def description(camp):
    if camp.get("wa_kind") == "rest_area":
        return REST_LINE
    if camp.get("wa_station_managed"):
        return f"{camp['name']}: station-managed camp in Western Australia, listed by the shire. No live status here, so check with the operator before you go."
    return f"{camp['name']}: council-checked camp in Western Australia. No live status here, so check before you go."


def summary(camps):
    kinds = {}
    for camp in camps:
        kinds[camp.get("wa_kind")] = kinds.get(camp.get("wa_kind"), 0) + 1
    return kinds


if __name__ == "__main__":
    if sys.argv[1:] == ["--refresh-rest-areas"]:
        total, kept = refresh_rest_snapshot()
        print(f"Road Stopping Places: {total} rows, {kept} with STAY_24_HOUR Yes")
    else:
        print("usage: wa_inventory.py --refresh-rest-areas")
