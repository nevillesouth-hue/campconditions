#!/usr/bin/env python3
"""Western Australia stays hidden. The preview layers keep to their sources."""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
os.chdir(ROOT)

import states
import wa_inventory as wa

FAILURES = []
CHECKS = 0


def expect(condition, label):
    global CHECKS
    CHECKS += 1
    if not condition:
        FAILURES.append(label)


def main():
    cfg = states.by_slug("wa")
    expect(cfg.get("enabled") is False, "wa enabled is false")
    expect(cfg["release"]["public"] is False and cfg["release"]["signup"] is False and cfg["release"]["digest"] is False, "wa release flags off")
    expect(states.public_build_allowed(cfg) is False, "wa public build blocked")
    expect("wa" not in [s["slug"] for s in states.enabled()], "wa not enabled")
    saved = os.environ.get("CAMPCONDITIONS_ENABLE")
    os.environ["CAMPCONDITIONS_ENABLE"] = "wa"
    try:
        expect("wa" not in [s["slug"] for s in states.enabled()], "CAMPCONDITIONS_ENABLE cannot add wa")
    finally:
        if saved is None:
            os.environ.pop("CAMPCONDITIONS_ENABLE", None)
        else:
            os.environ["CAMPCONDITIONS_ENABLE"] = saved
    token = open(os.path.join(ROOT, "functions", "_lib", "token.js"), encoding="utf-8").read()
    expect('"wa"' not in token, "wa not in signup code")

    text = json.dumps(cfg, ensure_ascii=False) + open(os.path.join(ROOT, "scripts", "wa_inventory.py"), encoding="utf-8").read().replace("fee_or_donation", "")
    expect(not re.search(r"donat", text, re.I), "no donate wording in WA copy")
    for banned in ("alerts.dbca.wa.gov.au/api", "arcgis.com/home/item", "atdw", "landgate", "ioverlander", "cmca"):
        expect(banned not in json.dumps(cfg.get("sources") or {}).lower(), "no %s source" % banned)

    camps = wa.load_camps()
    rows = wa._read_inventory()
    eligible = [r for r in rows if r.get("decision") == "eligible"]
    expect(len(eligible) == 14 and len(camps) == 13, "13 camps from 14 eligible rows")
    expect(all(c["wa_council_checked"] for c in camps), "every camp is council checked")
    ids = {r["campground_record_id"]: r["decision"] for r in rows}
    expect(all(ids.get(c["id"]) == "eligible" for c in camps), "held and excluded rows stay out")
    expect(sum(c["name"] == "Cosy Corner East" for c in camps) == 1, "Cosy Corner East collapsed")
    expect(sum(c["name"].startswith("Coolgardie Shire") for c in camps) == 2, "two Coolgardie camps kept apart")
    expect(all(c["status"] == "check" and c["status_label"] == wa.CAMP_STATUS for c in camps), "camps are check before you go")
    expect(all("No Rating" not in (c.get("status_label") or "") for c in camps), "never No Rating")

    rest = wa.load_rest_areas()
    expect(len(rest) == 35, "35 rest areas")
    expect(all(c["wa_rest"]["type"] != "Roadhouse" for c in rest), "no roadhouses")
    expect(all(c["region"] == wa.REST_REGION and c["category"] == "Rest area" for c in rest), "rest areas in their own layer")
    expect(all(c.get("ld_type") == "Place" for c in rest), "rest areas are not Campground in JSON-LD")
    for c in rest:
        block = wa.html_block(c) + wa.description(c) + wa.page_title(c) + wa.list_note(c)
        expect(wa.REST_LINE in wa.html_block(c), "rest line on %s" % c["slug"])
        expect(not re.search(r"camping (is )?(allowed|permitted|ok)|free camp|overnight camping", block, re.I), "no camping claim on %s" % c["slug"])
        expect("camping" not in wa.page_title(c).lower(), "no camping in rest title %s" % c["slug"])
    expect(wa.tidy_name("KOORARAWALYEE (BOORABBIN) 24 HR REST AREA") == "Koorarawalyee (Boorabbin) 24 Hr Rest Area", "tidy caps")
    expect(wa.tidy_lg("PORT HEDLAND (T)") == "Port Hedland", "tidy shire suffix")

    fixture = json.load(open(os.path.join(ROOT, "data", "wa", "fixtures", "mrwa-closures-2026-11-10.json"), encoding="utf-8"))
    events = wa.parse_events(fixture, "closure")
    expect(len(events) == 2, "two closures in the 10 Nov fixture")
    expect(all(-36 < lat < -13 and 112 < lon < 130 for ev in events for lon, lat in ev["points"]), "web mercator converted")
    incidents = {"spatialReference": {"wkid": 4326}, "features": [
        {"attributes": {"Location": "A Rd", "TrafficCon": "All Lanes Open", "TrafficImp": "Caution", "publishExt": "Yes"}, "geometry": {"x": 116, "y": -31}},
        {"attributes": {"Location": "B Rd", "TrafficCon": "Road Closed", "TrafficImp": "Detour", "publishExt": "Yes"}, "geometry": {"x": 116, "y": -31}},
        {"attributes": {"Location": "C Rd", "TrafficCon": "Road Closed", "publishExt": "No"}, "geometry": {"x": 116, "y": -31}}]}
    expect([ev["location"] for ev in wa.parse_events(incidents, "incident")] == ["B Rd"], "incidents only when a road is closed")
    sample = [dict(camps[0]), dict(rest[0])]
    near_event = {"location": "<b>X</b>", "type": "Road closed", "impact": "", "updated": "", "points": [(sample[0]["lon"], sample[0]["lat"])]}
    wa.apply_road_events(sample, [near_event])
    expect(sample[0]["status"] == "check" and len(sample[0]["wa_road_events"]) == 1, "road event never changes status")
    expect("<b>X</b>" not in wa.html_block(sample[0]), "road text escaped")
    hub = wa.road_events_html([], {"ok": True, "fixture": ""})
    expect("no road closures or restrictions right now" in hub and "CC BY 4.0" in hub, "empty hub box credits Main Roads")
    expect("could not be read" in wa.road_events_html([], {"ok": False}), "failed read says so")

    env = dict(os.environ, CAMPCONDITIONS_WA_ROAD_FIXTURE="x.json")
    env.pop("CAMPCONDITIONS_PREVIEW", None)
    probe = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'scripts'); import wa_inventory as w; w.load_road_events(lambda *a: None)"],
                           cwd=ROOT, env=env, capture_output=True, text=True)
    expect(probe.returncode != 0 and "local previews only" in (probe.stderr + probe.stdout), "road fixture refused outside a preview")

    dist = os.path.join(ROOT, "dist")
    if os.path.isdir(dist):
        expect(not os.path.isdir(os.path.join(dist, "wa")), "dist has no /wa/")
        for name in ("sitemap.xml", "index.html", "llms.txt"):
            path = os.path.join(dist, name)
            if os.path.isfile(path):
                body = open(path, encoding="utf-8").read()
                expect("/wa/" not in body and "Western Australia camps" not in body, "no WA in %s" % name)

    if FAILURES:
        print("WA checks failed: %d of %d" % (len(FAILURES), CHECKS))
        for item in FAILURES:
            print(" -", item)
        return 1
    print("WA checks passed: %d" % CHECKS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
