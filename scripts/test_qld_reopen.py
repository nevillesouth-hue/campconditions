#!/usr/bin/env python3
"""QLD anticipated and expected reopening dates. No network, no build."""
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qld_conditions as qldc
import weekday_note

failed = []


def expect(ok, label):
    if not ok:
        failed.append(label)
        print("FAIL", label)
    else:
        print("ok", label)


NOW = dt.datetime(2027, 1, 2, 9, 0, tzinfo=qldc.BRISBANE)

HALIFAX = (
    "Halifax Bay Wetlands National Park will close for the wet season on Tuesday 1 December 2026. "
    "It is anticipated to reopen on Thursday 1 April 2027."
)
NOAH = (
    "Noah Beach camping area will close for the wet season on Friday 18 December 2026. "
    "It is anticipated to reopen Friday 26 March 2027, subject to weather and road conditions."
)
EXPECTED = (
    "The camping area will close on Friday 8 January 2027. "
    "It is expected to reopen Thursday 1 April 2027, subject to access and weather conditions."
)
REOPENING = "The park is closed. Anticipated reopening on Tuesday 1 June 2027."
NO_DATE = (
    "Rinyirru (Lakefield) National Park (CYPAL) is closed for wet season. "
    "Predicting re-opening dates is a challenge and will depend on type of wet season."
)
FIRM = "The camping area will reopen at 11am on Thursday 17 December 2026."
MISMATCH = (
    "The camping area will close for the wet season on Tuesday 1 December 2026. "
    "It is anticipated to reopen on Wednesday 1 April 2027."
)

halifax = qldc.timing(HALIFAX, NOW)
expect(halifax.get("start") == "2026-12-01" and halifax.get("reopen") == "2027-04-01", "halifax dates")
expect(halifax.get("reopen_expected") is True, "halifax is expected")
expect(halifax.get("kind") == "current", "halifax still closed")

noah = qldc.timing(NOAH, NOW)
expect(noah.get("start") == "2026-12-18" and noah.get("reopen") == "2027-03-26", "noah dates")
expect(noah.get("reopen_expected") is True, "noah is expected")

expected = qldc.timing(EXPECTED, NOW)
expect(expected.get("reopen") == "2027-04-01" and expected.get("reopen_expected") is True, "expected to reopen")

reopening = qldc.timing(REOPENING, NOW)
expect(reopening.get("reopen") == "2027-06-01" and reopening.get("reopen_expected") is True, "anticipated reopening")

none = qldc.timing(NO_DATE, NOW)
expect(not none.get("reopen") and not none.get("reopen_expected"), "no date stays empty")
# A whole-park close sentence plus a later anticipated reopen still fills the date.
# An Applies-style range on the same alert must not become a reopening date.
riny_items = qldc.parse_rss(
    "<rss><channel><item>"
    "<title>Wet season closure: Rinyirru (Lakefield) National Park (CYPAL)</title>"
    "<link>https://parks.qld.gov.au/park-alerts/27200</link>"
    "<description>Rinyirru (Lakefield) National Park (CYPAL) is closed for wet season. "
    "Predicting re-opening dates is a challenge and will depend on type of wet season. "
    "Affected parks: Rinyirru (Lakefield) National Park (CYPAL)</description>"
    "</item></channel></rss>"
)
riny_items[0]["applies"] = "1 December 2026 to 31 May 2027"
riny_items[0]["page_body"] = (
    "Rinyirru (Lakefield) National Park (CYPAL) is closed for wet season. "
    "Predicting re-opening dates is a challenge. "
    "The following camping areas south of Lakefield ranger base are anticipated to reopen Tuesday 1 June 2027: "
    "Dingo Waterhole Kalpowar Crossing Due to the unpredictable nature of wet seasons, "
    "the following sites will be available to be booked from Thursday 15 July 2027: Five Mile Creek Midway Waterhole."
)
riny_items[0]["desc"] = riny_items[0]["page_body"]
riny_estates = qldc.estate_records({"estates": [
    {"name": "Rinyirru (Lakefield) National Park (CYPAL)", "type": "National Park",
     "rings": [[[144.0, -14.8], [144.1, -14.8], [144.1, -14.7], [144.0, -14.7], [144.0, -14.8]]]},
]})
riny = [
    {"name": "Kalpowar Crossing", "lat": -14.75, "lon": 144.05, "status": "check", "source": "osm"},
    {"name": "5 Mile Creek", "lat": -14.76, "lon": 144.06, "status": "check", "source": "osm"},
    {"name": "Midway Waterhole Camping Area", "lat": -14.77, "lon": 144.07, "status": "check", "source": "osm"},
]
qldc.apply_alert_items(riny, riny_estates, riny_items, NOW)
kal = riny[0].get("closure") or {}
expect(riny[0].get("status") == "closed" and kal.get("reopen") == "2027-06-01" and kal.get("reopen_expected") is True,
       "listed rinyirru camp gets the anticipated reopen")
expect(riny[1].get("status") == "closed" and not (riny[1].get("closure") or {}).get("reopen"),
       "unlisted rinyirru camp stays without a reopening date")
expect(riny[2].get("status") == "closed" and not (riny[2].get("closure") or {}).get("reopen"),
       "later booking date is not treated as the anticipated reopen")

firm = qldc.timing(FIRM, dt.datetime(2026, 12, 16, 9, 0, tzinfo=qldc.BRISBANE))
expect(firm.get("reopen") == "2026-12-17" and firm.get("reopen_time") == "11:00", "firm timed reopen")
expect(not firm.get("reopen_expected"), "firm reopen is not expected")

# Weekday mismatch stays a note on the quote; the resolved date is still kept.
mismatch = qldc.timing(MISMATCH, NOW)
expect(mismatch.get("reopen") == "2027-04-01" and mismatch.get("reopen_expected") is True, "mismatch still parses the date")
note = weekday_note.mismatch_note(MISMATCH, "QPWS", {"start": "2026-12-01", "reopen": "2027-04-01"})
expect("Wednesday" in note and "1 April 2027" in note, "weekday mismatch note")
match_note = weekday_note.mismatch_note(HALIFAX, "QPWS", {"start": "2026-12-01", "reopen": "2027-04-01"})
expect(match_note == "", "matching weekday has no note")

# Apply the Halifax wording to both camping areas.
items = qldc.parse_rss(
    "<rss><channel><item>"
    "<title>Wet season closure: Halifax Bay Wetlands National Park</title>"
    "<link>https://parks.qld.gov.au/park-alerts/27269</link>"
    "<description>%s Affected parks: Halifax Bay Wetlands National Park</description>"
    "</item></channel></rss>" % HALIFAX
)
estates = qldc.estate_records({"estates": [
    {"name": "Halifax Bay Wetlands National Park", "type": "National Park",
     "rings": [[[146.2, -18.8], [146.3, -18.8], [146.3, -18.7], [146.2, -18.7], [146.2, -18.8]]]},
]})
camps = [
    {"name": "Halifax Bay Wetland National Park camping area 1", "lat": -18.75, "lon": 146.25, "status": "check", "source": "osm"},
    {"name": "Halifax Bay Wetland National Park camping area 2", "lat": -18.78, "lon": 146.27, "status": "check", "source": "osm"},
]
qldc.apply_alert_items(camps, estates, items, NOW)
for camp in camps:
    closure = camp.get("closure") or {}
    expect(camp.get("status") == "closed" and closure.get("reopen") == "2027-04-01" and closure.get("reopen_expected") is True,
           camp["name"] + " closed with expected reopen")

if failed:
    print("%s failed" % len(failed))
    sys.exit(1)
print("all passed")
