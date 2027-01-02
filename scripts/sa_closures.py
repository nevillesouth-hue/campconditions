#!/usr/bin/env python3
"""Manual closure notices for South Australian camps.

Some camps close for months on the operator's own site, and the Parks SA closures
feed never covers them (Nutbush Retreat, closed until April 2027). One row in
data/sa/sa-closures.csv names the camp, the date it is closed until, the source
page and the day it was checked. The build turns an active row into the same
closure record the Parks SA closures use, so the camp page, list row, status
feed and weekend page already know how to show it.

Expiry happens in the build, with no clean-up commit:
- YYYY-MM-DD: closed until that day, Adelaide time. The row ends on that day.
- YYYY-MM: closed through that month. The row ends on the 1st of the next month.
- "until further notice": the row ends FURTHER_NOTICE_DAYS after checked_on.
An expired row is dropped. The camp then builds as "No current notice", never as open.
"""
import csv
import datetime as dt
import os
import re
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "data", "sa", "sa-closures.csv")
ADELAIDE = ZoneInfo("Australia/Adelaide")
FURTHER_NOTICE = "until further notice"
FURTHER_NOTICE_DAYS = 90
COLUMNS = ("camp_id", "camp_name", "closed_until", "source_name", "source_url", "checked_on")
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")


def _day(value, field, line):
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        raise ValueError("%s: %s must be YYYY-MM-DD, got %r" % (line, field, value))


def parse_until(value, line="row"):
    """(label, ends) for a closed_until value. ends is the first day the notice no longer applies, or None."""
    text = (value or "").strip()
    if text.lower() == FURTHER_NOTICE:
        return "further notice", None
    if re.fullmatch(r"\d{4}-\d{2}", text):
        year, month = int(text[:4]), int(text[5:])
        if not 1 <= month <= 12:
            raise ValueError("%s: closed_until month out of range: %r" % (line, value))
        ends = dt.date(year + (month == 12), month % 12 + 1, 1)
        return "%s %d" % (MONTHS[month - 1], year), ends
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        day = _day(text, "closed_until", line)
        return "%d %s %d" % (day.day, MONTHS[day.month - 1], day.year), day
    raise ValueError("%s: closed_until must be YYYY-MM-DD, YYYY-MM or %r, got %r" % (line, FURTHER_NOTICE, value))


def shown_day(day):
    """6 Dec 2026, the short form used for the checked date."""
    return "%d %s %d" % (day.day, MONTHS[day.month - 1][:3], day.year)


def load_rows(path=None):
    """Validated rows. Raises ValueError on a bad row so a typo fails the build loudly."""
    path = path or CSV_PATH
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != COLUMNS:
            raise ValueError("sa-closures.csv columns must be %s" % ", ".join(COLUMNS))
        raw = list(reader)
    rows, seen = [], set()
    for number, row in enumerate(raw, start=2):
        line = "sa-closures.csv line %d" % number
        row = {key: (row.get(key) or "").strip() for key in COLUMNS}
        for key in ("camp_id", "closed_until", "source_name", "source_url", "checked_on"):
            if not row[key]:
                raise ValueError("%s: %s is empty" % (line, key))
        if not row["source_url"].startswith("https://"):
            raise ValueError("%s: source_url must be https" % line)
        if row["camp_id"] in seen:
            raise ValueError("%s: camp_id repeated: %s" % (line, row["camp_id"]))
        seen.add(row["camp_id"])
        row["until_label"], row["ends"] = parse_until(row["closed_until"], line)
        row["checked"] = _day(row["checked_on"], "checked_on", line)
        if row["ends"] is None:
            row["ends"] = row["checked"] + dt.timedelta(days=FURTHER_NOTICE_DAYS)
        rows.append(row)
    return rows


def today_in_adelaide(moment=None):
    moment = moment or dt.datetime.now(ADELAIDE)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=ADELAIDE)
    return moment.astimezone(ADELAIDE).date()


def active_rows(rows, moment=None):
    today = today_in_adelaide(moment)
    return [row for row in rows if today < row["ends"] and row["checked"] <= today]


def wording(row):
    """The one sentence every surface shows."""
    return "Closed until %s (source: %s, checked %s)" % (row["until_label"], row["source_name"], shown_day(row["checked"]))


def _match(camps, camp_id):
    for camp in camps:
        if camp_id in (str(camp.get("id") or ""), str(camp.get("osm_id") or ""), str(camp.get("slug") or ""),
                       *[str(item) for item in camp.get("booking_ids") or []]):
            return camp
    return None


def apply(camps, moment=None, path=None):
    """Mark matching camps closed. Returns (applied, skipped, unmatched) lists of camp_ids.

    A camp that already has a current Parks SA closure keeps that official wording.
    """
    applied, skipped, unmatched = [], [], []
    for row in active_rows(load_rows(path), moment):
        camp = _match(camps, row["camp_id"])
        if camp is None:
            unmatched.append(row["camp_id"])
            continue
        if camp.get("notice_status") == "closed" and not camp.get("manual_closure"):
            skipped.append(row["camp_id"])
            continue
        text = wording(row)
        camp["status"] = "closed"
        camp["status_label"] = "Closed"
        camp["notice_status"] = "closed"
        camp["notice_summary"] = text
        camp["notice_url"] = row["source_url"]
        camp["open_inferred"] = False
        camp["manual_closure"] = True
        camp["upcoming_closure"] = None
        camp["closure"] = {
            "status": "Closed",
            "desc": text,
            "reason": "",
            "source_url": row["source_url"],
            "outdated": False,
            "manual": True,
            "until_label": row["until_label"],
            "source_name": row["source_name"],
            "checked": shown_day(row["checked"]),
        }
        # Only an exact day names a reopening date. A month is approximate, and
        # "until further notice" expires for review after 90 days without reopening.
        _, reopen = parse_until(row["closed_until"])
        if reopen is not None and re.fullmatch(r"\d{4}-\d{2}-\d{2}", row["closed_until"]):
            camp["closure"]["reopen"] = reopen.isoformat()
            camp["closure"]["reopen_instant"] = dt.datetime.combine(reopen, dt.time(0, 0), tzinfo=ADELAIDE).isoformat()
        applied.append(row["camp_id"])
    return applied, skipped, unmatched
