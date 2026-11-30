#!/usr/bin/env python3
"""Northern Territory checks. NT is public (Nev, 29 Nov 2026); signup, digest and rest areas stay off."""
import json
import os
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
    expect(states.signup_allowed(nt) is False, "signup stays off")
    expect(states.digest_allowed(nt) is False, "digest stays off")
    expect((nt.get("release") or {}).get("region_enabled") is False, "region flag is off")
    expect("nt" in [state["slug"] for state in states.enabled()], "enabled list has nt")
    expect("nt" not in [state["slug"] for state in states.signup_states()], "signup list omits nt")


def test_inventory():
    camps = nt_inventory.load_camps()
    counted = nt_inventory.summary(camps)
    expect(counted["booking"] == 106, "booking count")
    expect(counted["published"] == 97, "published count")
    expect(counted["excluded"] == 5, "permit exclusions")
    expect(counted["held"] == 233, "held stops, all rest areas and the showground")
    expect(counted["held_by_reason"].get("licence_pending") == 25, "25 national rest areas held for the licence")
    expect(counted["held_by_reason"].get("unmatched") == 1, "devils marbles stays unmatched")
    expect(counted["held_by_reason"].get("duplicate_park") == 1, "sullivan is not duplicated")
    expect(counted["held_by_reason"].get("no_coordinates") == 5, "holds with no coordinates")
    expect(counted["by_type"]["NT Parks campground"] == 97, "type is NT Parks")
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
    expect(len(camps) == 97, "still 97 camps")
    expect(by_name["Ormiston Gorge campground"]["coord_source"] == "booking", "ormiston keeps the booking coordinate")
    expect("Bridge Creek" not in by_name and not any(camp.get("category") == "Rest area" for camp in camps), "national rest areas are not published")
    expect(all(camp.get("source") == "nt" and camp["id"].startswith("NT-BOOK-") for camp in camps), "only NT Parks booking camps")
    held_rest = [row for row in nt_inventory.load_camps.held if row.get("reason_code") == "licence_pending"]
    expect(len(held_rest) == 25 and "Bridge Creek" in {row["name"] for row in held_rest}, "bridge creek is held for the licence")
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
    expect(nt_signup.forms_allowed() is False, "form stays off")
    expect("NT weekly email coming soon." in soon and "<form" not in soon, "coming soon line")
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
        expect('href="/nt/"' in page and 'value="nt"' not in page, "built home links nt and offers no nt signup")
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
"""],
        cwd=ROOT, capture_output=True, text=True,
    )
    expect(node.returncode == 0, "token hold: " + (node.stderr or node.stdout)[-300:])


def main():
    test_flags()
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
