#!/usr/bin/env python3
"""Note when an official quote's weekday does not match the resolved date.

The official wording is never edited. A mismatch such as NPWS writing
"Monday 13 April" for 13 April 2027 (a Tuesday) gets a short note after
the quote. A parsing error returns no note and never raises.
"""
import datetime as dt
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WEEKDAY_NAMES = (
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday",
)
MONTH_NAMES = (
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)
_WEEKDAYS = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}
_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_WD = (
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"tues|thurs|thur|mon|tue|wed|thu|fri|sat|sun"
)
_MON = (
    r"january|february|march|april|may|june|july|august|september|"
    r"october|november|december|jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec"
)
# Weekday attached to a date: "Monday 13 April", "Mon 13 Apr",
# "Monday, 13 April 2027". A weekday with no date ("Monday to Thursday")
# does not match.
_WEEKDAY_DATE = re.compile(
    rf"\b(?P<wd>{_WD})\b\.?,?\s+(?:the\s+)?"
    rf"(?P<day>\d{{1,2}})(?:st|nd|rd|th)?"
    rf"\s+(?P<mon>{_MON})\b"
    rf"(?:\s+(?P<year>20\d{{2}}))?",
    re.I,
)
_ANY_DATE = re.compile(
    rf"(?:(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s+(?P<mon>{_MON})"
    rf"|(?P<mon2>{_MON})\s+(?P<day2>\d{{1,2}})(?:st|nd|rd|th)?)"
    rf"(?:\s+(?P<year>20\d{{2}}))?",
    re.I,
)
_AGENCY_FALLBACK = {
    "nsw": "NPWS",
    "qld": "QPWS",
    "vic": "Parks Victoria",
    "sa": "Parks SA",
    "tas": "Parks and Wildlife Service",
    "wa": "Main Roads WA",
    "nt": "NT Parks",
    "act": "Parks ACT",
}


def agency_for_state(slug):
    """Short source label already used for that state."""
    slug = str(slug or "").strip().lower()
    try:
        path = os.path.join(ROOT, "config", "states", slug + ".json")
        with open(path, encoding="utf-8") as handle:
            labels = (json.load(handle).get("labels") or {})
        if slug == "vic":
            return str(labels.get("agency") or _AGENCY_FALLBACK["vic"])
        short = str(labels.get("official_short") or labels.get("alerts_agency") or "").strip()
        if short:
            return short
    except (OSError, ValueError, TypeError):
        pass
    return _AGENCY_FALLBACK.get(slug) or "the agency"


def agency_for_camp(camp):
    camp = camp or {}
    slug = str(camp.get("state_slug") or "").strip().lower()
    source = str(camp.get("source") or "")
    url = str(((camp.get("closure") or camp.get("upcoming_closure") or {}).get("source_url")) or "")
    if source == "qpws" or "parks.qld.gov.au" in url:
        return "QPWS"
    if source == "npws" or "nationalparks.nsw.gov.au" in url:
        return "NPWS"
    if source == "tas":
        return agency_for_state("tas")
    if source in ("parks_sa", "sa_operator", "council", "tourism", "operator") or slug == "sa":
        return agency_for_state("sa")
    if source == "nt" or slug == "nt":
        return agency_for_state("nt")
    if source == "wa" or slug == "wa":
        return agency_for_state("wa")
    if "parks.vic.gov.au" in url or slug == "vic":
        return agency_for_state("vic")
    if slug:
        return agency_for_state(slug)
    return "the agency"


def _safe_date(year, month, day):
    try:
        return dt.date(int(year), int(month), int(day))
    except (TypeError, ValueError):
        return None


def _record_dates(record):
    found = []
    record = record or {}
    for key in ("start", "reopen", "end", "estimated_end"):
        raw = str(record.get(key) or "")[:10]
        try:
            found.append(dt.date.fromisoformat(raw))
        except ValueError:
            continue
    return found


def _quote_dates(text):
    found = []
    for match in _ANY_DATE.finditer(text or ""):
        day = match.group("day") or match.group("day2")
        mon = match.group("mon") or match.group("mon2")
        month = _MONTHS.get((mon or "").lower())
        if not day or not month:
            continue
        year = int(match.group("year")) if match.group("year") else None
        found.append({"day": int(day), "month": month, "year": year})
    return found


def _resolve_token(token, record, quote_dates):
    """The calendar date we parsed or resolved for this quoted day and month."""
    day, month = token["day"], token["month"]
    for when in _record_dates(record):
        if when.day == day and when.month == month:
            return when
    if token.get("year"):
        return _safe_date(token["year"], month, day)
    years = [row["year"] for row in quote_dates if row.get("year")]
    if not years:
        return None
    year = years[0]
    # A yearless start before a dated end in the next calendar year.
    dated = [row for row in quote_dates if row.get("year")]
    if dated:
        end = dated[-1]
        if (month, day) > (end["month"], end["day"]) and end["year"]:
            year = end["year"] - 1
        else:
            year = end["year"]
    return _safe_date(year, month, day)


def _tokens(text):
    found = []
    for match in _WEEKDAY_DATE.finditer(text or ""):
        weekday = _WEEKDAYS.get((match.group("wd") or "").lower())
        month = _MONTHS.get((match.group("mon") or "").lower())
        if weekday is None or not month:
            continue
        found.append({
            "weekday": weekday,
            "quoted": WEEKDAY_NAMES[weekday],
            "day": int(match.group("day")),
            "month": month,
            "year": int(match.group("year")) if match.group("year") else None,
        })
    return found


def mismatch_notes(quote, agency, record=None):
    """Zero or more notes. Never raises."""
    try:
        text = str(quote or "")
        if not text.strip():
            return []
        tokens = _tokens(text)
        if not tokens:
            return []
        quote_dates = _quote_dates(text)
        agency = str(agency or "the agency").strip() or "the agency"
        notes, seen = [], set()
        for token in tokens:
            when = _resolve_token(token, record, quote_dates)
            if when is None:
                continue
            actual = when.weekday()
            if actual == token["weekday"]:
                continue
            key = (token["quoted"], when.isoformat(), WEEKDAY_NAMES[actual])
            if key in seen:
                continue
            seen.add(key)
            spoken = f"{when.day} {MONTH_NAMES[when.month]} {when.year}"
            notes.append(
                f"({agency} says {token['quoted']}, but {spoken} is a {WEEKDAY_NAMES[actual]}.)"
            )
        return notes
    except Exception:
        return []


def mismatch_note(quote, agency, record=None):
    """One string, notes joined by a space. Empty when there is nothing to say."""
    try:
        return " ".join(mismatch_notes(quote, agency, record))
    except Exception:
        return ""


def quote_with_note(quote, agency, record=None):
    """Official quote unchanged, then the note when a weekday does not match."""
    text = str(quote or "")
    note = mismatch_note(text, agency, record)
    if note:
        return (text + " " + note).strip()
    return text
