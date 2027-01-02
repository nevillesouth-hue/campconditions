#!/usr/bin/env python3
"""Western Australia is public (Nev, 1 Dec 2026); signup and digest are on (1 Dec follow-up). The preview layers keep to their sources."""
import html
import json
import os
import re
import subprocess
import tempfile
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
    expect(cfg.get("enabled") is True, "wa enabled is true")
    expect(cfg["release"]["public"] is True and cfg["release"]["signup"] is True and cfg["release"]["digest"] is True, "wa public, signup and digest on")
    expect(states.public_build_allowed(cfg) is True, "wa public build allowed")
    expect("wa" in [s["slug"] for s in states.enabled()], "wa enabled")
    saved = os.environ.get("CAMPCONDITIONS_ENABLE")
    os.environ["CAMPCONDITIONS_ENABLE"] = "wa"
    try:
        expect([s["slug"] for s in states.enabled()].count("wa") == 1, "enable flag does not add another wa")
    finally:
        if saved is None:
            os.environ.pop("CAMPCONDITIONS_ENABLE", None)
        else:
            os.environ["CAMPCONDITIONS_ENABLE"] = saved
    token = open(os.path.join(ROOT, "functions", "_lib", "token.js"), encoding="utf-8").read()
    expect('"wa"' in token and "RESEND_TOPIC_WA_ID" in token and "SIGNUP_OPEN_WA" in token, "wa is in signup code")
    expect("Western Australia" in token, "token labels Western Australia")
    expect(states.signup_allowed(cfg) is True and states.digest_allowed(cfg) is True, "wa signup and digest allowed")
    expect("wa" in [s["slug"] for s in states.signup_states()], "wa offered on the public form")
    expect("donat" not in (cfg["copy"]["digest_intro"] + cfg["copy"]["digest_warnings"] + cfg["copy"]["digest_footer"]).lower(), "digest copy has no donate wording")
    expect(all(word not in (cfg["copy"]["digest_intro"] + cfg["copy"]["digest_subject"]).lower() for word in ("always", "forever")), "digest subject and intro do not promise always or forever")
    expect("PREVIEW ONLY" not in cfg["copy"]["digest_subject"] and "must not be sent" not in cfg["copy"]["digest_intro"], "digest copy is not the preview placeholder")
    import wa_signup
    expect(wa_signup.forms_allowed() is True, "wa_signup follows release.signup")


    text = json.dumps(cfg, ensure_ascii=False) + open(os.path.join(ROOT, "scripts", "wa_inventory.py"), encoding="utf-8").read().replace("fee_or_donation", "")
    expect(not re.search(r"donat", text, re.I), "no donate wording in WA copy")
    for banned in ("alerts.dbca.wa.gov.au/api", "arcgis.com/home/item", "atdw", "landgate", "ioverlander", "cmca"):
        expect(banned not in json.dumps(cfg.get("sources") or {}).lower(), "no %s source" % banned)

    camps = wa.load_camps()
    rows = wa._read_inventory()
    eligible = [r for r in rows if r.get("decision") == "eligible"]
    # Ranges and invariants, not pinned counts: each shire batch adds camps (36, then 12 more in Dec 2026).
    expect(len(camps) >= 50 and len(eligible) >= len(camps) and len(eligible) - len(camps) <= 10, "camps come from eligible rows (%d camps, %d eligible)" % (len(camps), len(eligible)))
    expect(len({c["id"] for c in camps}) == len(camps) and len({c["slug"] for c in camps}) == len(camps), "camp ids and slugs are unique")
    station = [c for c in camps if c["wa_station_managed"]]
    expect(len(station) >= 1 and "Gladstone Campground" in {c["name"] for c in station}, "Gladstone is station-managed")
    expect(all(c["wa_council_checked"] != c["wa_station_managed"] for c in camps), "every camp is council checked or station-managed, never both")
    for c in station:
        text = html.unescape(wa.html_block(c) + wa.description(c) + wa.list_note(c)).lower()
        expect("check with operator" in text and "station-managed" in text, "station camp says station-managed, check with operator")
        expect("council camp" not in text and "council-checked" not in text and "council-run" not in text, "station camp is not called council-run")
    for c in camps:
        if c["wa_council_checked"]:
            expect("check with operator" not in html.unescape(wa.html_block(c)).lower(), "council camp not labelled station-managed")
    leased = [c for c in camps if c.get("wa_product") == wa.LEASED_PRODUCT]
    expect("Parry Beach Campground" in {c["name"] for c in leased}, "Parry Beach is council park (leased)")
    for c in leased:
        expect(c["category"] == "Council park (leased)" and c["wa_type_line"] == "Council park (leased)" and c["wa_council_checked"], "leased park uses the Council park (leased) label")
        expect("Type: Council park (leased)" in html.unescape(wa.html_block(c)), "leased park page shows Type: Council park (leased)")
    expect(all(c["category"] == "Council park" for c in camps if c["wa_council_checked"] and c.get("wa_product") != wa.LEASED_PRODUCT), "other council camps stay Council park")
    new = [r for r in eligible if r.get("booking_page_checked_at_melbourne")]
    expect(len(new) >= 50, "new rows carry an official check date (%d)" % len(new))
    expect(all(re.fullmatch(r"20\d\d-\d\d-\d\d", r["booking_page_checked_at_melbourne"]) and r["booking_page_checked_at_melbourne"] >= "2026-12-02" and r["official_url"].startswith("https://") for r in new), "new rows record evidence URL and check date")
    from math import radians, sin, cos, asin, sqrt
    def km(a, b):
        p1, p2 = radians(a["lat"]), radians(b["lat"])
        h = sin((p2 - p1) / 2) ** 2 + cos(p1) * cos(p2) * sin(radians(b["lon"] - a["lon"]) / 2) ** 2
        return 6371 * 2 * asin(sqrt(h))
    rest_all = wa.load_rest_areas()
    expect(all(km(c, r) > 0.5 for c in camps for r in rest_all), "no camp duplicates an MRWA rest area")
    ids = {r["campground_record_id"]: r["decision"] for r in rows}
    expect(all(ids.get(c["id"]) == "eligible" for c in camps), "held and excluded rows stay out")
    expect(sum(c["name"] == "Cosy Corner East" for c in camps) == 1, "Cosy Corner East collapsed")
    expect(sum(c["name"].startswith("Coolgardie Shire") for c in camps) == 2, "two Coolgardie camps kept apart")
    expect(all(c["status"] == "check" and c["status_label"] == wa.CAMP_STATUS for c in camps), "camps are check before you go")
    expect(all("No Rating" not in (c.get("status_label") or "") for c in camps), "never No Rating")

    rest = wa.load_rest_areas()
    expect(len(rest) >= 20 and len({c["slug"] for c in rest}) == len(rest), "rest areas are present and unique (%d)" % len(rest))
    expect(all(c["wa_rest"]["type"] != "Roadhouse" for c in rest), "no roadhouses")
    expect(all(c["region"] == wa.REST_REGION and c["category"] == "Rest area" for c in rest), "rest areas in their own layer")
    expect(all(c.get("ld_type") == "Place" for c in rest), "rest areas are not Campground in JSON-LD")
    for c in rest:
        block = wa.html_block(c) + wa.description(c) + wa.page_title(c) + wa.list_note(c)
        expect(wa.REST_LINE in html.unescape(wa.html_block(c)), "rest line on %s" % c["slug"])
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
    hub = wa.road_events_html([], {"ok": True, "fixture": ""}, built="x")
    expect("listed no road closures or restrictions" in hub and "CC BY 4.0" in hub, "empty hub box credits Main Roads")
    expect("could not be read" in wa.road_events_html([], {"ok": False}), "failed read says so")

    env = dict(os.environ, CAMPCONDITIONS_WA_ROAD_FIXTURE="x.json")
    env.pop("CAMPCONDITIONS_PREVIEW", None)
    probe = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0,'scripts'); import wa_inventory as w; w.load_road_events(lambda *a: None)"],
                           cwd=ROOT, env=env, capture_output=True, text=True)
    expect(probe.returncode != 0 and "local previews only" in (probe.stderr + probe.stdout), "road fixture refused outside a preview")

    # Lex's wording, 29 Nov 2026. Exact text, em dash and "Licenced" included.
    lex_rest = ("Main Roads lists this as a 24-hour rest area. Main Roads' public guidance is that 24-hour rest areas are not intended for camping, "
                "and stopping should not exceed 24 consecutive hours. Check the signs on arrival — the signs are what apply.")
    lex_blurb = ("Rest areas Main Roads WA lists as 24-hour stops. Main Roads says these are not intended for camping, "
                 "and stopping should not exceed 24 consecutive hours. Check signs on arrival.")
    lex_intro = ("We have no live camp status for Western Australia. If no road closure is listed here, that does not mean a camp or rest area is open. "
                 "A listed road closure is road-level information as at {built}; it does not by itself mean a camp or rest area is closed. "
                 "Check the Main Roads Travel Map, Explore Parks WA park alerts and EmergencyWA before you travel.")
    lex_footer = ("Western Australia: camp locations © OpenStreetMap contributors (ODbL). Rest areas: Road Stopping Places, and road closures: "
                  "WebEOC Road Closures and Road Incidents, Main Roads Western Australia, CC BY 4.0, with the Commissioner notice and change notes on About.")
    lex_about = [
        "Camp locations © OpenStreetMap contributors, available under the Open Database Licence (ODbL). https://www.openstreetmap.org/copyright",
        "Rest areas are from Road Stopping Places, Main Roads Western Australia, licensed under CC BY 4.0. CampConditions shows only the stops Main Roads flags as 24-hour stays, leaves roadhouses out, and tidies capital letters in names. Source: https://catalogue.data.wa.gov.au/dataset/mrwa-road-stopping-places Licence: https://creativecommons.org/licenses/by/4.0/",
        "Road closures are from WebEOC Road Closures and WebEOC Road Incidents, Main Roads Western Australia, licensed under CC BY 4.0. Only incidents whose traffic wording says a road is closed are shown. Closures: https://catalogue.data.wa.gov.au/dataset/mrwa-webeoc-road-closures Incidents: https://catalogue.data.wa.gov.au/dataset/mrwa-webeoc-road-incidents",
        "The Commissioner of Main Roads is the creator and owner of the data and Licenced Material, which is accessed pursuant to a Creative Commons (Attribution) Licence, which has a disclaimer of warranties and limitation of liability. The data is subject to change. The Main Roads Travel Map is the official and current source for road closures and incidents.",
    ]
    lex_report = ("Leave a short report for the next visitor: how busy it was, the road in, water and phone coverage. This prepares an email to campconditions@outlook.com. "
                  "You send that email yourself. After we check it, the report is shown on this page. Official signs and sources still decide how the rest area may be used.")
    lex_near = ("Other camps and rest areas listed in Western Australia within {radius} kilometres in a straight line, closest first. Distances are not by road. "
                "A nearby camp is not a suggestion that this rest area is for camping.")
    old_phrase = "Main Roads does not say camping is allowed"
    lex_source = "CampConditions shows only the stops Main Roads flags as 24-hour stays, leaves roadhouses out, and tidies capital letters in names."
    travel = "https://www.mainroads.wa.gov.au/travelmap/"

    def plain(fragment):
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()

    expect(wa.REST_LINE == lex_rest and wa.REST_BLURB == lex_blurb, "rest wording is Lex's")
    expect(cfg["regions"][wa.REST_REGION]["blurb"] == lex_blurb, "rest region blurb is Lex's")
    expect(cfg["copy"]["faq"][0]["a"] == lex_rest, "FAQ gives the same rest answer")
    expect(all(wa.description(c) == lex_rest for c in rest), "rest meta description is Lex's")
    expect(lex_intro in plain(cfg["safety_html"]) and lex_intro in plain(cfg["copy"]["state_intro"]), "WA intro is Lex's")
    expect(plain(cfg["copy"]["footer_short"]) == lex_footer, "WA footer is Lex's")
    about_items = [plain(item) for item in re.findall(r"<li>(.*?)</li>", cfg["copy"]["about_sources"], re.S)]
    expect(about_items == lex_about, "About credit block is Lex's")
    expect(old_phrase not in json.dumps(cfg, ensure_ascii=False) and old_phrase not in open(os.path.join(ROOT, "scripts", "wa_inventory.py"), encoding="utf-8").read(), "old rest phrase gone")
    expect(wa.TRAVEL_MAP_URL == travel and "travelmap.mainroads.wa.gov.au" not in json.dumps(cfg), "official Travel Map URL")
    for key, text in [("safety_html", cfg["safety_html"])] + list(cfg["copy"].items()):
        if isinstance(text, str) and "Main Roads Travel Map" in text and "<" in text:
            expect(f'href="{travel}">Main Roads Travel Map</a>' in text, "Travel Map linked in %s" % key)
    empty = plain(wa.road_events_html([], {"ok": True, "fixture": ""}, built="29 November 2026, 10:10 AM AEDT"))
    expect("Main Roads WA listed no road closures or restrictions in the feeds used for this update (as at 29 November 2026, 10:10 AM AEDT). "
           "Conditions can change. Check the Main Roads Travel Map before you travel." in empty, "no-closures hub text is Lex's")
    expect(lex_source in wa.REST_CREDIT and "without roadhouses" not in wa.REST_CREDIT, "rest source line uses About wording")
    expect(all(lex_source in html.unescape(wa.source_line(c)) and wa.REST_SOURCE_URL in wa.source_line(c) for c in rest), "source line helper")
    build_src = open(os.path.join(ROOT, "scripts", "build.py"), encoding="utf-8").read()
    for bit in ("Been to this rest area recently?", "Leave a short report for the next visitor: how busy it was, the road in, water and phone coverage.",
                "Official signs and sources still decide how the rest area may be used.", "For example, busy, or plenty of space",
                "Nearby camps and rest areas", "A nearby camp is not a suggestion that this rest area is for camping.",
                '<label for="vr-full">How busy</label>'):
        expect(bit in build_src, "build has rest-area text: %s" % bit)

    preview = (os.environ.get("WA_PREVIEW_DIR") or "").strip()
    if preview:
        about = plain(open(os.path.join(preview, "about", "index.html"), encoding="utf-8").read())
        expect(all(item in about for item in lex_about), "preview About has Lex's block")
        hub = plain(open(os.path.join(preview, "wa", "index.html"), encoding="utf-8").read())
        expect(re.search(re.escape(lex_intro).replace(re.escape("{built}"), r"\d{1,2} \w+ 2026, \d{1,2}:\d\d [AP]M AEDT"), hub), "preview hub intro with build time")
        expect(lex_footer in hub, "preview hub footer")
        for camp in rest:
            body = open(os.path.join(preview, "wa", "camp", camp["slug"], "index.html"), encoding="utf-8").read()
            text = plain(body)
            meta = re.search(r'<meta name="description" content="([^"]*)"', body)
            expect(lex_rest in text, "rest line rendered %s" % camp["slug"])
            expect(bool(meta) and html.unescape(meta.group(1)) == lex_rest, "rest meta %s" % camp["slug"])
            expect("Been here recently?" not in text and old_phrase not in text, "old wording absent %s" % camp["slug"])
            expect("Been to this rest area recently?" in text and lex_report in text, "rest report box %s" % camp["slug"])
            expect('placeholder="For example, busy, or plenty of space"' in body and "3 of 12 sites taken" not in body, "rest placeholder %s" % camp["slug"])
            if '<ul class="near-camps">' in body:
                expect("Nearby camps and rest areas" in text and lex_near.replace("{radius}", "30") in text, "rest nearby %s" % camp["slug"])
            expect('<label for="vr-full">How busy</label>' in body and ">How full<" not in body, "rest label How busy %s" % camp["slug"])
            expect(lex_source in text and re.search(r"snapshot \d{4}-\d\d-\d\d", text), "source line About wording and snapshot %s" % camp["slug"])
            expect(f'href="{wa.MRWA_LICENCE_URL}"' in body and f'href="{wa.REST_SOURCE_URL}"' in body, "source links %s" % camp["slug"])
            expect("without roadhouses" not in text, "old source wording gone %s" % camp["slug"])
        council = plain(open(os.path.join(preview, "wa", "camp", camps[0]["slug"], "index.html"), encoding="utf-8").read())
        expect("Been here recently?" in council and "Nearby camps and rest areas" not in council, "council camp pages unchanged")
        council_body = open(os.path.join(preview, "wa", "camp", camps[0]["slug"], "index.html"), encoding="utf-8").read()
        expect('<label for="vr-full">How full</label>' in council_body, "council camp keeps How full")

    dist = os.path.join(ROOT, "dist")
    if os.path.isdir(os.path.join(dist, "wa")):
        expect(os.path.isdir(os.path.join(dist, "wa")), "dist has /wa/")
        home = open(os.path.join(dist, "index.html"), encoding="utf-8").read()
        expect('href="/wa/"' in home, "built home links wa")
        expect('<input type="checkbox" name="states" value="wa"' in home and 'name="states" value="wa" checked' not in home, "built home offers wa signup unchecked")
        hub = open(os.path.join(dist, "wa", "index.html"), encoding="utf-8").read()
        expect('<input type="checkbox" name="states" value="wa" checked' in hub or 'name="states" value="wa"' in hub, "wa hub offers wa signup")
        sitemap = open(os.path.join(dist, "sitemap.xml"), encoding="utf-8").read()
        if "<sitemapindex" in sitemap and os.path.isfile(os.path.join(dist, "sitemap-wa.xml")):
            sitemap += open(os.path.join(dist, "sitemap-wa.xml"), encoding="utf-8").read()
        expect("https://campconditions.au/wa/" in sitemap, "sitemap lists /wa/")
        about = open(os.path.join(dist, "about", "index.html"), encoding="utf-8").read()
        expect('id="wa-sources"' in about and "Commissioner of Main Roads" in about, "About has WA credits")
        for camp in (camps[0], camps[1], rest[0], rest[1]):
            page = os.path.join(dist, "wa", "camp", camp["slug"], "index.html")
            expect(os.path.isfile(page), "public page %s" % camp["slug"])
            body = open(page, encoding="utf-8").read()
            if camp.get("wa_kind") == "rest" or camp.get("category") == "Rest area":
                expect("Road Stopping Places" in body and "CC BY 4.0" in body, "rest-area credit %s" % camp["slug"])
            expect('name="states" value="wa"' in body and 'action="/api/subscribe"' in body, "wa signup on %s" % camp["slug"])


    lex_intro_plain = (
        "We have no live camp status for Western Australia. If no road closure is listed here, that does not mean a camp or rest area is open. "
        "A listed road closure is road-level information as at 3 December 2026; it does not by itself mean a camp or rest area is closed. "
        "Check the Main Roads Travel Map, Explore Parks WA park alerts and EmergencyWA before you travel."
    )
    status = {"generated": "2026-12-03T08:00:00+11:00", "camps": []}
    work = tempfile.mkdtemp(prefix="wa-digest-")
    current = os.path.join(work, "status.json")
    out = os.path.join(work, "out")
    json.dump(status, open(current, "w", encoding="utf-8"))
    ran = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "digest.py"), "--current", current, "--out", out], cwd=ROOT, capture_output=True, text=True)
    expect(ran.returncode == 0, "digest.py builds with WA on: " + (ran.stderr or ran.stdout)[-240:])
    wa_html = os.path.join(out, "wa", "digest.html")
    wa_txt = os.path.join(out, "wa", "digest.txt")
    expect(os.path.isfile(wa_html) and os.path.isfile(wa_txt), "WA digest files are written")
    if os.path.isfile(wa_html) and os.path.isfile(wa_txt):
        html_doc = open(wa_html, encoding="utf-8").read()
        txt_doc = open(wa_txt, encoding="utf-8").read()
        expect("Before you go" in html_doc and "Before you go" in txt_doc, "WA digest has Before you go")
        expect(lex_intro_plain in re.sub(r"<[^>]+>", "", html_doc.replace("<br>", " ")) or lex_intro_plain in html.unescape(re.sub(r"<[^>]+>", "", html_doc)), "WA digest HTML keeps Lex intro")
        stripped = re.sub(r" \(https://[^)]+\)", "", txt_doc)
        expect(lex_intro_plain in stripped, "WA digest text keeps Lex intro")
        expect("Main Roads Western Australia, CC BY 4.0" in html_doc and "Commissioner notice" in html_doc, "WA digest has Lex official source note")
        expect("PREVIEW ONLY" not in html_doc and "do not send" not in html_doc.lower() and "must not be sent" not in html_doc, "WA digest is not a preview")
        expect("https://www.mainroads.wa.gov.au/travelmap/" in html_doc and "https://www.emergency.wa.gov.au/" in html_doc, "WA digest links official sources")

    if FAILURES:
        print("WA checks failed: %d of %d" % (len(FAILURES), CHECKS))
        for item in FAILURES:
            print(" -", item)
        return 1
    print("WA checks passed: %d" % CHECKS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
