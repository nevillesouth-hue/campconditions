#!/usr/bin/env python3
"""Tests for digest_kit and digest_lint (the 17 Dec 2026 digest review fixes). Stdlib only, offline."""
import datetime as dt, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import digest_kit as K
import digest_lint as L
import wa_inventory

FAILURES = []
CHECKS = 0


def expect(condition, label):
    global CHECKS
    CHECKS += 1
    if not condition:
        FAILURES.append(label)
        print("FAIL", label)


def camp(state, slug, name, lat=0.0, lon=0.0, status="check", region="r", category="Camp"):
    return {"slug": slug, "name": name, "lat": lat, "lon": lon, "status": status, "region": region,
            "category": category, "url": f"https://campconditions.au/{state}/camp/{slug}/"}


STATUS = {"camps": [
    camp("sa", "the-gums-campground", "The Gums campground", -37.1872219, 139.7672144),
    camp("sa", "googs-lake-campground", "Googs Lake campground", -31.0, 133.0),
    camp("vic", "o-tooles-flat", "O'Tooles Flat", -37.3, 145.9, "closed", "high-country"),
    camp("nsw", "youngville-camping-area", "Youngville camping area", -32.0, 151.0, "closed", "hunter"),
    camp("nsw", "lobs-hole-ravine-campground", "Lobs Hole Ravine campground", -35.8, 148.4, "closed", "snowy-mountains"),
] + [camp("wa", f"w{i}", f"WA {i}", category="Rest area" if i < 35 else "Council park") for i in range(121)]}
OFFICIAL = [
    {"official_name": "The Gums campground", "park_name": "Little Dip Conservation Park", "lat": -37.1872219, "lon": 139.7672144},
    {"official_name": "The Gums Campground (4WD)", "park_name": "Ngarkat Conservation Park", "lat": None, "lon": None},
]


def main():
    # 1 counts from status.json
    c = K.state_counts(STATUS, "wa")
    expect(c == {"total": 121, "rest_areas": 35, "camps": 86, "closed": 0}, "WA counts come from status.json (121 = 86 + 35)")

    # 3 Main Roads duplicates
    ev = {"location": "Laverton Bypass At Mount Weld Rd, Laverton - Truck Fire", "road": "Laverton Bypass", "type": "Road closed", "traffic": ""}
    rows = [dict(ev, kind="closure"), dict(ev, kind="incident", traffic="Road Closure")]
    d = wa_inventory.dedupe_events(rows)
    expect(len(d) == 1 and d[0]["kind"] == "closure" and d[0]["traffic"] == "Road Closure", "closure and incident rows for one road event become one")
    # 2 road items in the email
    items = K.wa_road_items(rows + [{"location": "Gibb River Rd between A and B - Water Over Road", "road": "Gibb", "type": "Road open with caution", "kind": "closure"}])
    expect(len(items) == 2 and "Laverton Bypass" in items[0] and "truck fire" in items[0] and "closed" in items[0], "closed roads listed first with cause")

    # 5 shared names need the park
    idx = K.CampIndex(STATUS, "sa", official=OFFICIAL)
    expect(idx.is_shared("The Gums"), "The Gums is a shared name in SA")
    expect(idx.find("The Gums", park="Ngarkat Conservation Park") is None, "Ngarkat's The Gums does not match the Little Dip page")
    expect((idx.find("The Gums", park="Little Dip Conservation Park") or {}).get("slug") == "the-gums-campground", "Little Dip's The Gums matches its page")
    try:
        idx.find("The Gums")
        expect(False, "shared name without a park raises")
    except K.AmbiguousCampName:
        expect(True, "shared name without a park raises")
    expect((idx.find("Googs Lake") or {}).get("slug") == "googs-lake-campground", "unshared name still matches")
    audit = K.same_name_audit(STATUS, states=("sa",))
    expect(any(a["key"] == "gums" for a in audit), "audit reports The Gums")

    # 6 wording
    g = K.group_by_park([("The Gums", "Ngarkat Conservation Park"), ("The Pines", "Ngarkat Conservation Park"), ("Chinaman Creek", "Winninowie Conservation Park")])
    expect(g == "The Gums and The Pines (Ngarkat Conservation Park), and Chinaman Creek (Winninowie Conservation Park)", "park groups get a comma")

    # 7 news links
    try:
        K.safe_link("https://www.parks.vic.gov.au/news/2026/11/11/00/56/suspicious-whatsapp-messages-linked-to-booking-system-issue")
        expect(False, "news page link refused")
    except ValueError:
        expect(True, "news page link refused")
    expect(K.safe_link("https://www.parks.vic.gov.au/where-to-stay/booking-information"), "booking information page allowed")

    # 8 names and passed dates
    expect(K.CampIndex(STATUS, "vic", official=[]).name("o-tooles-flat") == "O'Tooles Flat", "link text from the camp page")
    fri = dt.date(2026, 12, 18)
    expect("still closed" in K.until_text("mid-December", fri, approx=True), "passed 'about mid-December' says still closed")
    expect("still closed" not in K.until_text("24 December", fri), "future date kept")
    expect(K.parse_until("late 2026", 2026) is None and K.parse_until("late January 2027", 2026) == dt.date(2027, 1, 31), "approximate dates parse")

    # 9 subject
    r = {"2026-12-18": {"Mallee": "extreme", "Central": "moderate"}}
    expect(K.fire_subject("VIC weekend: mild coast, 16 closures", r) == "VIC weekend: Extreme fire danger, mild coast, 16 closures", "Extreme goes in the subject")
    expect(K.fire_subject("VIC weekend: mild coast", {"d": {"x": "high"}}) == "VIC weekend: mild coast", "High leaves the subject alone")

    # 10 alert hazard
    alerts = K.parse_pws_alerts("Fire:\nPalana - Flinders Island\nApplies from 19/11/2026\nShow more/less\n\u200bTasmania Parks and Wildlife Service (PWS) and Tasmania Fire Service (TFS) crews continue to respond to a bushfire burning near Palana at the northern end of Flinders Island.\nResidents are urged to review their plans.\nLast reviewed 15/12/2026 10:02 AM\n")
    expect(len(alerts) == 1 and "bushfire burning near Palana" in K.alert_hazard(alerts[0]), "alert hazard from the official text")

    # 12 holidays
    hol = K.load_holidays()
    nt = K.holiday_bullet("nt", lambda u, t: t, "2026-12-17", "2027-01-07", hol)
    expect("<strong>Thursday 24 December</strong> Christmas Eve (part-day, 7pm to midnight)" in nt and "Monday 28 December" in nt, "NT Christmas Eve part-day and Boxing Day Monday")
    qld = K.holiday_bullet("qld", lambda u, t: t, "2026-12-17", "2027-01-07", hol)
    expect("6pm to midnight" in qld, "QLD Christmas Eve part-day")
    expect(set(hol["states"]) == {"vic", "nsw", "qld", "sa", "tas", "wa", "nt"}, "holidays for all seven states")

    # 13 footer
    row = K.footer_links_row("https://campconditions.au/privacy/", "{{{RESEND_UNSUBSCRIBE_URL}}}")
    expect("font-size:15px" in row and "padding-top:6px" in row and ">Privacy<" in row and ">Unsubscribe from this digest<" in row, "footer links 15px with padding, wording unchanged")

    # 4 / 11 quiet week, (a) regions
    rows_ = K.closures_block(lambda t: "H:" + t, lambda t: "P:" + t, quiet_line="No closures.")
    expect(rows_ == ["H:Closures", "P:No closures."], "three empty sections collapse to one line")
    expect(K.closures_block(lambda t: t, lambda t: t) == [], "no closures section at all when there is no quiet line (NT)")
    expect(K.none_closed_regions(["Blue Mountains", "Hunter", "Snowy Mountains"], ["Hunter", "Snowy Mountains"]) == ["Blue Mountains"], "regions with long-term closures are not 'none closed'")

    # lint on a bad and a good draft
    bad_txt = "NEWLY CLOSED\n\nNone this week.\n\nREOPENED\n\nNone this week.\n\nCLOSED BY REGION\n\nNone closed in: Western Australia (0 of 73 camps). If no road closure is listed here, fine.\n\nCOMING UP\n- x\n"
    bad_html = '<a href="https://campconditions.au/privacy/" style="color:#666666;">Privacy</a>'
    probs = L.check_state("wa", bad_html, bad_txt, STATUS, "WA this weekend", dt.date(2026, 12, 17), hol)
    expect(any("73" in p for p in probs) and any("quiet-week" in p for p in probs) and any("14px" in p for p in probs)
           and any("road closure" in p for p in probs), "lint catches the WA problems")
    nsw_txt = "CLOSED BY REGION\n\nPlus 2 long-term closures: Youngville, Lobs Hole.\nNone closed in: Blue Mountains, Hunter, Snowy Mountains.\n"
    probs = L.check_state("nsw", "", nsw_txt, STATUS, None, dt.date(2026, 12, 17), {"states": {}})
    expect(any("Hunter" in p for p in probs) and any("Snowy" in p for p in probs), "lint catches regions with long-term closures")

    print(f"{CHECKS - len(FAILURES)}/{CHECKS} digest kit checks passed")
    return 1 if FAILURES else 0


if __name__ == "__main__":
    sys.exit(main())
