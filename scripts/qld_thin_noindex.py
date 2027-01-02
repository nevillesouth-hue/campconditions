"""QLD-only thin-page noindex test.

Rank's rule (Search/2027-01-02-thin-page-rule-draft.md) with the agreed changes:
Somerset Park Campground operator set to Seqwater in the QLD manual corrections,
operator test widened to Seqwater and Sunwater, four Bing-click pages kept,
City of Gold Coast not added. seqwater.com.au is not a council domain: it counts
as official without the operator test.
"""
import datetime
import re
import urllib.parse

# QLD thin-page noindex test (Nev approved via Micky, 2 Jan 2027). Set False to reverse it fully.
QLD_THIN_NOINDEX = True

COUNCIL_DOMAINS = {
    "centralqueenslandhighlands.com.au", "experiencelongreach.com.au",
    "experiencesomerset.com.au", "experiencewinton.com.au",
    "explorerockhampton.com.au", "flanaganreservebushcamping.com.au",
    "goldcoasttouristparks.com.au", "luvyalockyer.com.au",
    "noosaholidayparks.com.au", "romarevealed.com.au",
    "stgeorgeregion.com.au", "thediamantina.com.au", "visitburdekin.com.au",
    "visitcharterstowers.com.au", "visitgoondiwindiregion.com",
    "whitsundayholidayparks.com.au",
}
EXCLUDED_HOSTS = {
    "data.qld.gov.au", "opendata.transport.nsw.gov.au",
    "spatial.infrastructure.gov.au", "bom.gov.au", "rfs.nsw.gov.au",
    "cfa.vic.gov.au", "data.gov.au",
}
RESTRICTED_DOMAINS = ("nt.gov.au", "dbca.wa.gov.au", "emergency.wa.gov.au")

TRAFFIC_EXCEPTIONS = {
    # Bing clicks: kept indexable.
    "/qld/camp/walkers-creek/",
    "/qld/camp/adder-rock-camping-ground/",
    "/qld/camp/sandy-creek-hotel/",
    "/qld/camp/atherton-showgrounds/",
    "/qld/camp/killarney-showgrounds/",
    "/qld/camp/first-settlers-park/",
    "/qld/camp/paronella-park/",
    "/qld/camp/kyabra-creek-rest-area/",
    "/qld/camp/stanage-bay-camping-area/",
    "/qld/camp/tallebudgera-creek-tourist-park/",
    "/qld/camp/lake-maroon-camping-ground/",
}
GEORGE_SLUGS = [
    "boodua-reserve",
    "connolly-dam-camping-ground",
    "dickabram-park-rv-stop-miva",
    "federation-park-maclagan",
    "garden-island-campground",
    "hervey-bay-information-centre-rv-stop",
    "home-hill-comfort-stop",
    "lake-clarendon-rest-area",
    "lake-dyer-caravan-camping-ground",
    "lake-wivenhoe-campgrounds-lumley-hill",
    "mulgowie-hall-camping",
    "narda-lagoon-lions-park",
    "norval-park-campground",
    "proserpine-rv-park",
    "rossendale-park-bauple",
    "sharp-park-witheren",
    "swinging-bridge-park-cooyar",
    "tipplers-campground-south-stradbroke-island"
]
GEORGE_EXCEPTIONS = {"/qld/camp/" + s + "/" for s in GEORGE_SLUGS}


EXCEPTION_OSM_IDS = set([
    "n14314162102",
    "n1811175147",
    "n1811196528",
    "n8269896212",
    "n8620468486",
    "new:boodua-reserve",
    "new:connolly-dam-camping-ground",
    "new:dickabram-park-rv-stop-miva",
    "new:federation-park-maclagan",
    "new:garden-island-campground",
    "new:hervey-bay-information-centre-rv-stop",
    "new:home-hill-comfort-stop",
    "new:lake-clarendon-rest-area",
    "new:lake-dyer-caravan-camping-ground",
    "new:lake-wivenhoe-campgrounds-lumley-hill",
    "new:mulgowie-hall-camping",
    "new:narda-lagoon-lions-park",
    "new:norval-park-campground",
    "new:proserpine-rv-park",
    "new:rossendale-park-bauple",
    "new:sharp-park-witheren",
    "new:swinging-bridge-park-cooyar",
    "new:tipplers-campground-south-stradbroke-island",
    "w130636828",
    "w190156085"
])

def is_exception_id(row):
    return (row or {}).get("osm_id") in EXCEPTION_OSM_IDS


def parse(u):
    if not isinstance(u, str):
        return None
    try:
        p = urllib.parse.urlparse(u)
        h = (p.hostname or "").lower()
    except ValueError:
        return None
    if p.scheme not in ("http", "https") or not h:
        return None
    return p, h


def within(h, d):
    return h == d or h.endswith("." + d)


def official(u, operator):
    parsed = parse(u)
    if not parsed:
        return False
    p, h = parsed
    if h in EXCLUDED_HOSTS or any(within(h, d) for d in RESTRICTED_DOMAINS):
        return False
    if h.startswith("data.") or "vicemergency" in h:
        return False
    if h.endswith(".gov.au"):
        return True
    if within(h, "seqwater.com.au"):
        return True
    return any(within(h, d) for d in COUNCIL_DOMAINS) and bool(
        re.search(r"\bcouncil\b|\bshire\b|\bseqwater\b|\bsunwater\b", str(operator or ""), re.I)
    )


def valid_date(v, today):
    if not isinstance(v, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", v):
        return False
    try:
        return datetime.date.fromisoformat(v) <= today
    except ValueError:
        return False


def qld_noindex(state, camp, row, today):
    """state: state config slug. camp: built camp after alerts are applied.
    row: raw OSM record after build_osm.apply_corrections.
    """
    if not QLD_THIN_NOINDEX or state != "qld":
        return False
    path = "/qld/camp/" + camp["slug"] + "/"
    if camp.get("source") == "qpws":
        return False
    if path in TRAFFIC_EXCEPTIONS or path in GEORGE_EXCEPTIONS or is_exception_id(row):
        return False

    row = row or {}
    if row.get("category") != "rest_area" and valid_date(row.get("checked_date"), today):
        for field in ("source_url", "source_url2"):
            if official(row.get(field), row.get("operator")):
                return False

    cl = camp.get("closure")
    if isinstance(cl, dict) and camp.get("status") == "closed":
        parsed = parse(cl.get("source_url"))
        if (parsed and parsed[1] == "parks.qld.gov.au"
                and parsed[0].path.startswith("/park-alerts/")
                and not cl.get("outdated") and not cl.get("manual")
                and "checked" not in cl):
            return False
    return True
