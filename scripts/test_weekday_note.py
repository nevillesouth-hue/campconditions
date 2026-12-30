#!/usr/bin/env python3
"""Weekday mismatch notes on official closure quotes."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import weekday_note

failed = []


def expect(ok, label):
    if not ok:
        failed.append(label)
        print("FAIL", label)
    else:
        print("ok", label)


BAROKEE = (
    "Barokee Campground will be closed from 10am Monday 13 April "
    "to 10am Wednesday 30 June 2027 for maintenance."
)
BAROKEE_RECORD = {"start": "2027-04-13", "reopen": "2027-06-30"}
BAROKEE_NOTE = "(NPWS says Monday, but 13 April 2027 is a Tuesday.)"

note = weekday_note.mismatch_note(BAROKEE, "NPWS", BAROKEE_RECORD)
expect(note == BAROKEE_NOTE, "barokee monday vs tuesday")
shown = weekday_note.quote_with_note(BAROKEE, "NPWS", BAROKEE_RECORD)
expect(shown.startswith(BAROKEE), "barokee quote unchanged")
expect(shown == BAROKEE + " " + BAROKEE_NOTE, "barokee note after quote")
expect("Monday 13 April" in shown, "barokee keeps official weekday")

matching = "The campground will be closed from 10am Tuesday 13 April 2027 for maintenance."
expect(
    weekday_note.mismatch_note(matching, "NPWS", {"start": "2027-04-13"}) == "",
    "matching weekday has no note",
)
expect(
    weekday_note.quote_with_note(matching, "NPWS", {"start": "2027-04-13"}) == matching,
    "matching quote unchanged",
)

abbrev = "Closed from 10am Mon 13 Apr to 10am Wed 30 Jun 2027 for maintenance."
expect(
    weekday_note.mismatch_note(abbrev, "NPWS", BAROKEE_RECORD) == BAROKEE_NOTE,
    "abbreviated weekday mismatch",
)

no_weekday = "Barokee Campground will be closed from 10am 13 April to 10am 30 June 2027 for maintenance."
expect(
    weekday_note.mismatch_note(no_weekday, "NPWS", BAROKEE_RECORD) == "",
    "quote with no weekday has no note",
)

comma = "Closed from Monday, 13 April 2027 until Wednesday, 30 June 2027."
expect(
    weekday_note.mismatch_note(comma, "NPWS", BAROKEE_RECORD) == BAROKEE_NOTE,
    "comma after weekday",
)

expect(
    weekday_note.mismatch_note(BAROKEE, "QPWS", BAROKEE_RECORD)
    == "(QPWS says Monday, but 13 April 2027 is a Tuesday.)",
    "agency name in the note",
)

# A parsing problem must not raise.
expect(weekday_note.mismatch_note(None, "NPWS", None) == "", "none quote is empty")
expect(weekday_note.mismatch_note(BAROKEE, "NPWS", {"start": "not-a-date"}) == BAROKEE_NOTE, "bad record still uses quote year")
expect(weekday_note.quote_with_note("", "NPWS", {}) == "", "empty quote")

if failed:
    print(len(failed), "failed")
    sys.exit(1)
print("weekday note tests passed")
