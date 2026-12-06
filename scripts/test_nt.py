#!/usr/bin/env python3
"""Northern Territory checks. NT is public (Nev, 29 Nov 2026); rest areas stay off. Signup and the digest draft are on."""
import html
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import nt_digest
import nt_fire
import nt_inventory
import nt_launch_gate
import nt_signup
import states

FAILURES = []


def expect(cond, label):
    if cond:
        return
    FAILURES.append(label)
    print(" FAIL", label)


def test_flags():
    nt = states.by_slug("nt")
    expect(nt.get("enabled") is True, "nt enabled is true")
    expect(states.public_build_allowed(nt) is True, "public build is on")
    expect(states.signup_allowed(nt) is True, "signup is on")
    expect(states.digest_allowed(nt) is True, "digest draft is on")
    expect((nt.get("release") or {}).get("region_enabled") is False, "region flag is off")
    expect("nt" in [state["slug"] for state in states.enabled()], "enabled list has nt")
    expect("nt" in [state["slug"] for state in states.signup_states()], "signup list includes nt")


def test_inventory():
    camps = nt_inventory.load_camps()
    counted = nt_inventory.summary(camps)
    # Ranges and invariants, not pinned counts: the NT list changes when NT Parks or the amended names change.
    expect(counted["published"] >= 50 and counted["booking"] >= counted["published"], "published count is plausible (%d of %d booking rows)" % (counted["published"], counted["booking"]))
    expect(counted["excluded"] >= 0 and counted["held"] >= 0, "permit exclusions and held stops are counted")
    expect(sum(counted["held_by_reason"].values()) == counted["held"], "every held stop has a reason")
    expect(counted["held_by_reason"].get("licence_pending", 0) >= 1, "national rest areas are held for the licence")
    expect(counted["held_by_reason"].get("unmatched", 0) >= 1, "devils marbles stays unmatched")
    expect(counted["held_by_reason"].get("duplicate_park", 0) >= 1, "sullivan is not duplicated")
    expect(counted["by_type"]["NT Parks campground"] == counted["published"], "every published camp is type NT Parks")
    expect(counted["by_type"]["Rest area"] == 0, "no rest areas published")
    expect(counted["by_type"]["Council showground"] == 0, "showground without coordinates stays out")
    expect(counted["by_type"]["Free"] == 0 and counted["by_type"]["Donation"] == 0, "no free or donation camps in this list")
    expect(counted["osm_only"] == 0, "no openstreetmap records")
    expect(counted["amended_matched"] == nt_launch_gate.EXPECTED_MATCHES, "amended matches")
    expect(counted["amended_missed"] == nt_launch_gate.EXPECTED_MISSES == [], "no unmatched amended names")
    expect(counted["amended_excluded"] == nt_launch_gate.EXPECTED_EXCLUDED, "seven amended names are deliberately excluded")
    by_name = {camp["name"]: camp for camp in camps}
    surprise = by_name["Surprise Creek Campground"]
    expect(surprise["lat"] == -13.402855 and surprise["lon"] == 130.784153, "amended surprise creek coordinates")
    expect(surprise["coord_source"] == "amended", "surprise creek marked amended")
    gumil = by_name["Gumil Campground"]
    expect(gumil["lat"] == -15.473288018 and gumil["lon"] == 131.299241 and gumil["coord_source"] == "amended", "gumil takes the matt wilson amended coordinates")
    expect("Matt Wilson" in gumil["coord_note"] and "30 Nov 2026" in gumil["coord_note"] and "23 Nov 2026" in gumil["coord_note"], "gumil coordinate source noted")
    expect(not any(camp["coord_source"] == "amended" and camp["name"] in nt_launch_gate.EXPECTED_EXCLUDED for camp in camps), "excluded names are never applied")
    expect(len(camps) == counted["published"], "camps match the published count")
    expect(by_name["Ormiston Gorge campground"]["coord_source"] == "booking", "ormiston keeps the booking coordinate")
    expect("Bridge Creek" not in by_name and not any(camp.get("category") == "Rest area" for camp in camps), "national rest areas are not published")
    expect(all(camp.get("source") == "nt" and camp["id"].startswith("NT-BOOK-") for camp in camps), "only NT Parks booking camps")
    held_rest = [row for row in nt_inventory.load_camps.held if row.get("reason_code") == "licence_pending"]
    expect(len(held_rest) == counted["held_by_reason"].get("licence_pending", 0) and "Bridge Creek" in {row["name"] for row in held_rest}, "bridge creek is held for the licence")
    expect("Garig Gunak Barlu National Park" not in {camp["place"] for camp in camps}, "garig is not published")
    expect("Barranyi (North Island) National Park" not in {camp["place"] for camp in camps}, "barranyi is not published")
    expect(all(camp["status"] == "check" for camp in camps), "pages ask people to check")
    expect(nt_inventory.parks_without_keep(camps) == [], "no commercial park on the list")
    page = nt_inventory.html_block(surprise)
    expect(nt_inventory.ATTRIBUTION == "Parks and Wildlife Commission of the Northern Territory \u00a9 Northern Territory Government", "exact credit line")
    expect(nt_inventory.ATTRIBUTION in page and nt_inventory.LICENCE_URL in page and "CC BY 4.0" in page, "credit and licence on the camp block")
    expect(nt_inventory.CAUTION == "Locations to be used with caution; some are not yet verified in the field." and nt_inventory.CAUTION in page, "caution note on the camp block")
    expect(page.count("<img") == 1 and "cc-by-nt-parks.png" in page, "licence badge sits inside the credit line")
    expect("TODO" not in page, "todo stays out of the camp block")
    expect("<form" not in page, "camp block has no form")


def test_signup_and_fire():
    soon = nt_signup.coming_soon_html()
    expect(nt_signup.forms_allowed() is True, "form is on")
    expect("NT weekly email coming soon." in soon and "<form" not in soon, "coming soon line still has no form")
    line = nt_fire.html_line({})
    expect(nt_fire.FIRE_URL in line and "bom.gov.au" not in line.lower(), "fire link without bom")
    decision = nt_digest.perform_send()
    expect(decision["send"] is False and decision["called_resend"] is False, "digest does not send")
    forced = nt_digest.perform_send(region_enabled=True)
    expect(forced["send"] is False and forced["called_resend"] is False, "an on flag still does not send")


def test_gate():
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as handle:
            handle.write('<form><input name="states" value="vic"><input name="states" value="nsw"><input name="states" value="qld"></form>')
        gate = nt_launch_gate.evaluate(folder)
    by_name = {item["check"]: item for item in gate["checks"]}
    expect(gate["pass"] is False, "gate fails against a dist with no NT pages")
    expect(by_name["attribution_confirmed"]["pass"] is True, "attribution check passes")
    expect(by_name["amended_coordinates"]["pass"] is True, "amended coordinates check passes outright")
    expect(by_name["public_nt"]["pass"] is False, "public check fails when the folder has no NT pages")
    expect(by_name["inventory"]["pass"] and by_name["caravan_park_keep"]["pass"], "inventory and caravan checks pass")
    expect(by_name["extra_source_attribution"]["pass"], "new source attribution is recorded")
    expect(by_name["fire_source_resolved"]["pass"], "fire source check passes")
    expect(by_name["nt_signup"]["pass"], "signup check passes")
    home = os.path.join(ROOT, "dist", "index.html")
    if os.path.isfile(home):
        page = open(home, encoding="utf-8").read()
        expect('href="/nt/"' in page and 'value="nt"' in page, "built home links nt and offers nt signup")
        real = nt_launch_gate.evaluate(os.path.join(ROOT, "dist"), os.path.join(ROOT, "dist"))
        expect(real["pass"] is True, "gate passes on the built site: " + json.dumps([c for c in real["checks"] if not c["pass"]])[:300])


def test_token():
    token = open(os.path.join(ROOT, "functions", "_lib", "token.js"), encoding="utf-8").read()
    expect("nt: false" in token, "js region flag is off")
    node = subprocess.run(
        ["node", "--input-type=module", "-e", """
import { chosenStates, heldSignupStates, REGION_ENABLED } from "./functions/_lib/token.js";
if (REGION_ENABLED.nt !== false) process.exit(1);
if (chosenStates(["nt"], {}).length !== 0) process.exit(2);
if (heldSignupStates(["nt"], {}).join() !== "nt") process.exit(3);
if (chosenStates(["vic", "nt"], {}).join() !== "vic") process.exit(4);
// One lock is not enough: the flag alone and the topic alone both stay closed.
if (chosenStates(["nt"], { SIGNUP_OPEN_NT: "1" }).length !== 0) process.exit(5);
if (chosenStates(["nt"], { RESEND_TOPIC_NT_ID: "t" }).length !== 0) process.exit(6);
if (chosenStates(["vic", "nt", "wa"], { SIGNUP_OPEN_NT: "1", RESEND_TOPIC_NT_ID: "t" }).join() !== "vic,nt") process.exit(7);
"""],
        cwd=ROOT, capture_output=True, text=True,
    )
    expect(node.returncode == 0, "token hold: " + (node.stderr or node.stdout)[-300:])


def test_signup_ready_but_hidden():
    """The NT tickbox is built and tested, and stays hidden until release.signup is switched on."""
    nt = states.by_slug("nt")
    expect("nt" in states.SIGNUP_SLUGS, "nt is a signup slug")
    expect(list(states.SIGNUP_SLUGS) == ["vic", "nsw", "nt", "qld", "sa", "tas", "wa"], "tickbox order matches the nav order")
    saved = states.signup_allowed
    states.signup_allowed = lambda state: True
    try:
        offered = [state["slug"] for state in states.signup_states()]
        expect(offered == ["vic", "nsw", "nt", "qld", "sa", "tas", "wa"], "switch-on offers seven states in nav order")
        row = states.signup_fieldset(states.signup_states(), "")
        expect('value="nt"' in row and "> NT</label>" in row and 'value="nt" checked' not in row, "NT tickbox is labelled NT and unticked on home")
        expect(nt_signup.forms_allowed() is True, "NT form follows release.signup once on")
    finally:
        states.signup_allowed = saved
    expect(nt_signup.forms_allowed() is True and "nt" in [state["slug"] for state in states.signup_states()], "with release.signup on the tickbox is offered")


def test_places_in_dist():
    """NT (and WA) appear in the JS-built map lists and the FAQ source lists, and the WA road box sits below the map."""
    dist = os.path.join(ROOT, "dist")
    if not os.path.isdir(dist):
        return
    for name in ("map-home.js", "map.js", "map-nt.js", "map-wa.js", "map-nsw.js"):
        path = os.path.join(dist, name)
        if not os.path.isfile(path):
            continue
        js = open(path, encoding="utf-8").read()
        expect('u: "nt"' in js and 'u: "Northern Territory"' in js, "%s maps the NT state code" % name)
        expect('w: "wa"' in js and 'w: "Western Australia"' in js, "%s maps the WA state code" % name)
    faq = open(os.path.join(dist, "faq", "index.html"), encoding="utf-8").read()
    expect("Northern Territory: campground names and locations from the NT Parks booking system" in faq, "FAQ names the NT source")
    expect("NT Fire and Rescue in the Northern Territory" in faq, "FAQ names NT Fire and Rescue")
    wa = open(os.path.join(dist, "wa", "index.html"), encoding="utf-8").read()
    box = wa.find("Main Roads WA listed no road closures")
    if box < 0:
        box = wa.find("Main Roads WA road closures and restrictions")
    expect(box > wa.find('id="camp-map"') > 0, "WA road closure box sits below the map")
    expect("Road closures: WebEOC Road Closures and Road Incidents, Main Roads Western Australia" in wa, "WA keeps the Main Roads credit")
    for slug in ("vic", "nsw", "nt", "qld", "sa", "tas", "wa"):
        page = open(os.path.join(dist, slug, "index.html"), encoding="utf-8").read()
        hub = re.search(r'<p class="muted hub-links">(.*?)</p>', page)
        expect(hub is not None and (slug == "nt" or 'href="/nt/"' in hub.group(1)), "%s state page links NT in the top links" % slug)
        expect(hub is not None and "(max-width:429px){.hub-links{font-size:clamp" in page, "%s top links shrink on phones so none is cut off" % slug)
        before_map = page[: page.find('id="camp-map"')]
        expect(before_map.count('class="box"') == 0, "%s has no dashed box before the map" % slug)


def test_digest():
    nt = states.by_slug("nt")
    copy = nt["copy"]
    blob = copy["digest_intro"] + copy["digest_warnings"] + copy["digest_footer"] + copy["digest_subject"]
    expect("donat" not in blob.lower() and "always" not in blob.lower() and "forever" not in blob.lower(), "NT digest copy has no donate, always or forever wording")
    expect(nt["licence"]["attribution_form"] in copy["digest_footer"], "NT digest footer carries the confirmed NT Parks credit")
    expect("CC BY 4.0" in copy["digest_footer"] and "/about/#nt-sources" in copy["digest_footer"], "NT digest footer names the licence and links the About sources")
    status = {"generated": "2026-12-03T08:00:00+11:00", "camps": []}
    work = tempfile.mkdtemp(prefix="nt-digest-")
    current = os.path.join(work, "status.json")
    out = os.path.join(work, "out")
    json.dump(status, open(current, "w", encoding="utf-8"))
    ran = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "digest.py"), "--current", current, "--out", out], cwd=ROOT, capture_output=True, text=True)
    expect(ran.returncode == 0, "digest.py builds with NT on: " + (ran.stderr or ran.stdout)[-240:])
    path_html = os.path.join(out, "nt", "digest.html")
    path_txt = os.path.join(out, "nt", "digest.txt")
    expect(os.path.isfile(path_html) and os.path.isfile(path_txt), "NT digest files are written")
    if os.path.isfile(path_html) and os.path.isfile(path_txt):
        doc = open(path_html, encoding="utf-8").read()
        plain = html.unescape(re.sub(r"<[^>]+>", " ", doc))
        expect("Before you go" in doc and "We have no live camp status for the Northern Territory" in plain, "NT digest says there is no live camp status")
        expect(nt["licence"]["attribution_form"] in plain and "CC BY 4.0" in plain, "NT digest carries the NT Parks source credit and licence")
        expect("https://campconditions.au/about/#nt-sources" in doc, "NT digest links the About sources")
        expect("https://www.pfes.nt.gov.au/fire-and-rescue-service" in doc and "https://parkbookings.nt.gov.au/Web/" in doc, "NT digest links the official sources")
        expect("PREVIEW ONLY" not in doc and "Newly closed" in doc and "Closed, by region" in doc, "NT digest is a real digest with its sections")
        expect("Supporter Pack" in doc and "Been somewhere lately?" in doc, "NT digest has the shared tip and report blocks")
        expect("do not send" not in doc.lower(), "NT digest is not marked do-not-send")


def main():
    test_flags()
    test_signup_ready_but_hidden()
    test_digest()
    test_places_in_dist()
    test_inventory()
    test_signup_and_fire()
    test_gate()
    test_token()
    if FAILURES:
        print("%s failed" % len(FAILURES))
        return 1
    print("nt checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
