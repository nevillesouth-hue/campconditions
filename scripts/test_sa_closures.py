#!/usr/bin/env python3
"""SA manual closure field. Fixtures only: no network, no build."""
import csv
import datetime as dt
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
os.chdir(ROOT)

import sa_closures as sc

FAILURES = []
CHECKS = 0
ADL = sc.ADELAIDE


def expect(condition, label):
    global CHECKS
    CHECKS += 1
    if not condition:
        FAILURES.append(label)


def write(rows):
    handle = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8", newline="")
    writer = csv.writer(handle)
    writer.writerow(sc.COLUMNS)
    for row in rows:
        writer.writerow(row)
    handle.close()
    return handle.name


def at(y, m, d, h=12):
    return dt.datetime(y, m, d, h, tzinfo=ADL)


def camp(**extra):
    base = {"id": "node/1", "osm_id": "node/1", "slug": "test-camp", "name": "Test Camp", "booking_ids": [],
            "status": "check", "status_label": "No current notice", "notice_status": "no_current_notice",
            "notice_summary": "No current closure notice applies to this camp.", "closure": None, "upcoming_closure": None}
    base.update(extra)
    return base


def raises(path):
    try:
        sc.load_rows(path)
    except ValueError:
        return True
    return False


# The committed file: well-formed, https sources, Nuttbush Retreat present.
rows = sc.load_rows()
expect(len(rows) >= 1, "committed rows")
expect(all(row["source_url"].startswith("https://") for row in rows), "https sources")
nut = [row for row in rows if row["camp_name"] == "Nuttbush Retreat"]
expect(len(nut) == 1 and nut[0]["until_label"] == "April 2027" and nut[0]["ends"] == dt.date(2027, 5, 1), "nutbush row")
expect(sc.wording(nut[0]) == "Closed until April 2027 (source: Nuttbush Retreat website, checked 6 Dec 2026)", "wording " + sc.wording(nut[0]))

# Date shapes and expiry (Adelaide time).
expect(sc.parse_until("2027-04") == ("April 2027", dt.date(2027, 5, 1)), "month")
expect(sc.parse_until("2026-12") == ("December 2026", dt.date(2027, 1, 1)), "december rolls the year")
expect(sc.parse_until("2027-04-15") == ("15 April 2027", dt.date(2027, 4, 15)), "day")
expect(sc.parse_until("Until further notice") == ("further notice", None), "further notice case")
for bad in ("April 2027", "2027-13", "2027-02-30", "", "soon"):
    try:
        sc.parse_until(bad)
        expect(False, "accepted " + repr(bad))
    except ValueError:
        expect(True, "")

month = [r for r in sc.load_rows(write([["node/1", "A", "2027-04", "Op site", "https://example.com/", "2026-12-06"]]))]
expect(sc.active_rows(month, at(2027, 4, 30, 23)) == month, "month row active on 30 April")
expect(sc.active_rows(month, at(2027, 5, 1, 0)) == [], "month row gone on 1 May")
expect(sc.active_rows(month, at(2026, 12, 6)) == month, "month row active today")
day = sc.load_rows(write([["node/1", "A", "2027-04-15", "Op site", "https://example.com/", "2026-12-06"]]))
expect(sc.active_rows(day, at(2027, 4, 14, 23)) == day, "day row active the day before")
expect(sc.active_rows(day, at(2027, 4, 15, 0)) == [], "day row gone on its date")
nonday = sc.load_rows(write([["node/1", "A", "until further notice", "Op site", "https://example.com/", "2026-12-06"]]))
expect(sc.active_rows(nonday, at(2027, 3, 4)) == nonday, "further notice active within 90 days")
expect(sc.active_rows(nonday, at(2027, 3, 7)) == [], "further notice stops after 90 days")
future = sc.load_rows(write([["node/1", "A", "2027-04", "Op site", "https://example.com/", "2027-01-01"]]))
expect(sc.active_rows(future, at(2026, 12, 6)) == [], "row checked in the future is ignored")
# UTC midnight is already the next Adelaide day.
expect(sc.today_in_adelaide(dt.datetime(2027, 4, 14, 15, 0, tzinfo=dt.timezone.utc)) == dt.date(2027, 4, 15), "adelaide day")

# Bad files fail loudly.
expect(raises(write([["node/1", "A", "2027-04", "Op", "http://example.com/", "2026-12-06"]])), "http rejected")
expect(raises(write([["node/1", "A", "2027-04", "Op", "https://example.com/", "6 Dec 2026"]])), "bad checked date")
expect(raises(write([["", "A", "2027-04", "Op", "https://example.com/", "2026-12-06"]])), "empty id")
expect(raises(write([["node/1", "A", "2027-04", "", "https://example.com/", "2026-12-06"]])), "empty source name")
expect(raises(write([["node/1", "A", "2027-04", "Op", "https://example.com/", "2026-12-06"],
                     ["node/1", "B", "2027-04", "Op", "https://example.com/", "2026-12-06"]])), "repeated id")

# apply(): marks a camp closed in the shape the page, list, feed and digest read.
path = write([["node/1", "Test Camp", "2027-04", "Op site", "https://example.com/closed", "2026-12-06"]])
camps = [camp(), camp(id="node/2", osm_id="node/2", slug="other")]
applied, skipped, unmatched = sc.apply(camps, at(2026, 12, 6), path)
expect(applied == ["node/1"] and not skipped and not unmatched, "applied lists")
c = camps[0]
expect(c["status"] == "closed" and c["status_label"] == "Closed" and c["notice_status"] == "closed", "closed fields")
expect(c["closure"]["desc"] == "Closed until April 2027 (source: Op site, checked 6 Dec 2026)", "desc")
expect(c["notice_summary"] == c["closure"]["desc"] and c["notice_url"] == "https://example.com/closed", "summary and url")
expect(c["upcoming_closure"] is None and c["closure"]["manual"] is True and c["open_inferred"] is False, "record shape")
expect("reopen" not in c["closure"], "no invented reopen day for a month-only date")
expect(camps[1]["status"] == "check" and camps[1]["notice_status"] == "no_current_notice", "other camp untouched")

# Exact dated closures carry their reopening date into every surface.
for until, expected in (("2027-04-01", "2027-04-01"), ("2027-04", None), ("until further notice", None)):
    p = write([["node/1", "Test Camp", until, "Op site", "https://example.com/closed", "2026-12-06"]])
    camps = [camp(state_slug="sa")]
    sc.apply(camps, at(2027, 1, 2), p)
    record = camps[0]["closure"]
    expect(record.get("reopen") == expected, "reopening date for " + until)
    if expected:
        import notice_phase
        expect(record.get("reopen_instant") == "2027-04-01T00:00:00+10:30", "Adelaide reopening instant")
        window = notice_phase.notice_window(camps[0])
        expect(window is not None and window[1] == dt.datetime.fromisoformat(record["reopen_instant"]), "notice ends on reopening date")
    else:
        expect("reopen" not in record and "reopen_instant" not in record, "no invented reopening for " + until)

# Expired row changes nothing and never says open.
camps = [camp()]
applied, skipped, unmatched = sc.apply(camps, at(2027, 5, 1), path)
expect(applied == [] and camps[0]["status"] == "check" and camps[0]["notice_status"] == "no_current_notice", "expired row ignored")

# A current Parks SA closure keeps the official wording.
camps = [camp(notice_status="closed", status="closed", status_label="Closed", notice_summary="Parks SA wording.", closure={"desc": "Parks SA wording."})]
applied, skipped, unmatched = sc.apply(camps, at(2026, 12, 6), path)
expect(skipped == ["node/1"] and camps[0]["notice_summary"] == "Parks SA wording.", "parks sa closure wins")

# Matching by slug and booking id; unknown ids are reported, not fatal.
by_slug = write([["test-camp", "x", "2027-04", "Op", "https://example.com/", "2026-12-06"], ["nowhere", "y", "2027-04", "Op", "https://example.com/", "2026-12-06"]])
camps = [camp()]
applied, skipped, unmatched = sc.apply(camps, at(2026, 12, 6), by_slug)
expect(applied == ["test-camp"] and unmatched == ["nowhere"], "slug match and unmatched")
by_booking = write([["B123", "x", "2027-04", "Op", "https://example.com/", "2026-12-06"]])
camps = [camp(id="B123", osm_id="", booking_ids=["B123"])]
expect(sc.apply(camps, at(2026, 12, 6), by_booking)[0] == ["B123"], "booking id match")

# No label for an unmapped camp is ever "No Rating"; the notice carries no fee or donation words.
text = sc.wording(nut[0]).lower() + open(os.path.join(ROOT, "data", "sa", "sa-closures.csv"), encoding="utf-8").read().lower()
expect("no rating" not in text and "donat" not in text and "$" not in text, "no banned words in data")

if FAILURES:
    print("FAIL test_sa_closures: %d of %d checks" % (len(FAILURES), CHECKS))
    for label in FAILURES:
        print("  -", label)
    sys.exit(1)
print("OK test_sa_closures: %d checks" % CHECKS)
