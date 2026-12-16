#!/usr/bin/env python3
"""Shared helpers for the Thursday per-state digest scripts.

The weekly build scripts (build_vnq.py, build_sat.py, build_wn.py in the week's
/workspace/cc/digest-MMDD/ folder) import this module so that the fixes from the
17 Dec 2026 review hold every week instead of living in hand-copied text:

- counts come from status.json, never a number copied from last week
- one quiet-week line instead of three "None" sections; a single empty section is left out
- the rest line counts against the closures the email lists ("N of the T ... on our list")
- camp links need the park as well as the name when a name is shared
- camp link text uses the camp page's own name
- passed "until" dates turn into "still closed, no new reopening date"
- generic news-page links are refused
- Extreme (or worse) fire danger goes into the subject
- park alerts always carry the hazard from the official notice
- Main Roads WA events are deduplicated (closures and incidents layers repeat them)
- public holidays come from data/digest/holidays-2026-27.json (official sources)
- footer Privacy and Unsubscribe links are 15px with tap padding

Stdlib only. Nothing here sends email or calls Resend.
"""
import datetime as dt
import html
import json
import math
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOLIDAYS_PATH = os.path.join(ROOT, "data", "digest", "holidays-2026-27.json")
SA_OFFICIAL_PATH = os.path.join(ROOT, "data", "act-sa", "inventory", "official-campgrounds.json")
SITE = "https://campconditions.au"

STATE_LABELS = {
    "vic": "Victorian", "nsw": "NSW", "qld": "Queensland", "sa": "South Australian",
    "tas": "Tasmanian", "wa": "Western Australian", "nt": "Northern Territory",
}

# ------------------------------------------------------------------ text helpers

def join_and(items):
    """'a', 'a and b', 'a, b and c'."""
    items = [str(i) for i in items if str(i or "").strip()]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def group_by_park(pairs):
    """[(name_html, park)] -> 'The Gums and The Pines (Ngarkat Conservation Park), and Chinaman Creek (Winninowie Conservation Park)'.

    Camps in the same park are joined with 'and' inside one group; groups are separated by
    commas, with ', and' before the last group whenever a group already contains 'and'."""
    order, groups = [], {}
    for name, park in pairs:
        key = park or ""
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(name)
    parts = []
    for key in order:
        names = join_and(groups[key])
        parts.append(f"{names} ({key})" if key else names)
    if len(parts) <= 1:
        return "".join(parts)
    sep = ", and " if any(len(groups[k]) > 1 for k in order) else " and "
    return ", ".join(parts[:-1]) + sep + parts[-1]


def norm_name(value):
    """Loose key for comparing camp names: case, accents, apostrophes and generic words removed."""
    s = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    s = s.lower().replace("&", " and ")
    s = re.sub(r"\((4wd|2wd|walk-in|hike-in)\)", " ", s)
    s = re.sub(r"['\u2019]", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    generic = {"campground", "campgrounds", "camping", "ground", "area", "areas", "camp", "campsite",
               "campsites", "site", "the", "rest", "reserve", "bush"}
    return " ".join(w for w in s.split() if w not in generic)


def norm_park(value):
    s = norm_name(value)
    for long, short in (("national park", "np"), ("conservation park", "cp"), ("state park", "sp"),
                        ("state forest", "sf"), ("regional reserve", "rr"), ("conservation area", "ca")):
        s = s.replace(long, short)
    return s

# ------------------------------------------------------------------ status.json

def load_status(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def state_of(camp):
    m = re.match(r"https?://[^/]+/([a-z]+)/", str(camp.get("url") or ""))
    return m.group(1) if m else ""


def state_camps(status, state):
    return [c for c in status.get("camps") or [] if state_of(c) == state]


def state_counts(status, state):
    """Counts for the 'out of N on our list' lines. WA splits camps and rest areas."""
    rows = state_camps(status, state)
    rest = sum(1 for c in rows if str(c.get("category") or "").lower() == "rest area")
    closed = sum(1 for c in rows if c.get("status") == "closed")
    return {"total": len(rows), "rest_areas": rest, "camps": len(rows) - rest, "closed": closed}


def km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


class AmbiguousCampName(ValueError):
    pass


def _park_from_name(name):
    m = re.search(r"\(([^)]*(national park|conservation park|state park|state forest|reserve|conservation area|forest park)[^)]*)\)", name, re.I)
    if m:
        return m.group(1)
    m = re.search(r" - ([^-]*(national park|conservation park|state park|state forest|reserve|conservation area))\s*$", name, re.I)
    return m.group(1) if m else ""


class CampIndex:
    """Finds a state's camp page by name AND park.

    A name shared by more than one place (on our site or in the official inventory) only
    matches when the park is given and confirmed for that camp. Otherwise find() returns None
    and the caller links the official notice instead of a camp page that might be the wrong place.
    """

    def __init__(self, status, state, official=None):
        self.state = state
        self.camps = state_camps(status, state)
        self.by_slug = {c["slug"]: c for c in self.camps}
        self.official = official if official is not None else (load_sa_official() if state == "sa" else [])

    def park_of(self, camp):
        park = _park_from_name(camp.get("name") or "")
        if park:
            return park
        if camp.get("park"):
            return camp["park"]
        lat, lon = camp.get("lat"), camp.get("lon")
        if lat is None or lon is None:
            return ""
        best = None
        for rec in self.official:
            if rec.get("lat") is None or rec.get("lon") is None:
                continue
            d = km(lat, lon, rec["lat"], rec["lon"])
            if d <= 0.5 and (best is None or d < best[0]):
                best = (d, rec.get("park_name") or "")
        return best[1] if best else ""

    def candidates(self, name):
        key = norm_name(name)
        return [c for c in self.camps if norm_name(re.sub(r"\([^)]*\)", "", c.get("name") or "")) == key
                or norm_name(c.get("name")) == key]

    def official_parks(self, name):
        key = norm_name(name)
        return sorted({rec.get("park_name") or "" for rec in self.official if norm_name(rec.get("official_name")) == key})

    def is_shared(self, name):
        cands = self.candidates(name)
        places = len(cands)
        parks = self.official_parks(name)
        return places > 1 or len(parks) > 1

    def find(self, name, park=None):
        cands = self.candidates(name)
        if park:
            want = norm_park(park)
            hits = [c for c in cands if norm_park(self.park_of(c)) == want]
            return hits[0] if len(hits) == 1 else None
        if self.is_shared(name):
            raise AmbiguousCampName(f"{self.state}: '{name}' is shared by more than one place; pass park=")
        return cands[0] if len(cands) == 1 else None

    def name(self, slug):
        """The camp page's own name (link text must match the page)."""
        camp = self.by_slug.get(slug)
        if not camp:
            raise KeyError(f"{self.state}: no camp page {slug}")
        return camp["name"]


def load_sa_official(path=SA_OFFICIAL_PATH):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle).get("campgrounds") or []
    except (OSError, ValueError):
        return []


def same_name_audit(status, states=("vic", "nsw", "qld", "sa", "tas", "wa", "nt"), min_km=2.0):
    """Names shared by places more than min_km apart within one state, plus SA official names in more than one park."""
    out = []
    for st in states:
        idx = CampIndex(status, st)
        groups = {}
        for c in idx.camps:
            key = norm_name(re.sub(r"\([^)]*\)", "", c.get("name") or ""))
            if key and not re.fullmatch(r"[0-9 .-]+", key):
                groups.setdefault(key, []).append(c)
        for key, rows in sorted(groups.items()):
            if len(rows) < 2:
                continue
            far = max(km(a["lat"], a["lon"], b["lat"], b["lon"]) for a in rows for b in rows)
            if far >= min_km:
                out.append({"state": st, "key": key, "far_km": round(far, 1),
                            "camps": [(c["name"], c["slug"], idx.park_of(c)) for c in rows]})
        if st == "sa":
            seen = {}
            for rec in idx.official:
                seen.setdefault(norm_name(rec.get("official_name")), set()).add(rec.get("park_name") or "")
            for key, parks in sorted(seen.items()):
                if len(parks) > 1:
                    on_site = [(c["name"], c["slug"], idx.park_of(c)) for c in idx.candidates(key)]
                    out.append({"state": "sa", "key": key, "official_parks": sorted(parks), "camps": on_site})
    return out

# ------------------------------------------------------------------ dates

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july",
                                       "august", "september", "october", "november", "december"], 1)}


def parse_until(phrase, year):
    """'mid-December' / 'about late January 2027' / '24 December' / 'Sunday 31 January 2027' -> date (or None)."""
    s = str(phrase or "").lower().replace("about", "").strip()
    m = re.search(r"(early|mid|late)[\s-]+([a-z]+)(?:\s+(\d{4}))?", s)
    if m and m.group(2) in MONTHS:
        y = int(m.group(3) or year)
        mo = MONTHS[m.group(2)]
        day = {"early": 10, "mid": 15}.get(m.group(1))
        if day is None:
            nxt = dt.date(y + (mo == 12), mo % 12 + 1, 1)
            return nxt - dt.timedelta(days=1)
        return dt.date(y, mo, day)
    m = re.search(r"(\d{1,2})\s+([a-z]+)(?:\s+(\d{4}))?", s)
    if m and m.group(2) in MONTHS:
        return dt.date(int(m.group(3) or year), MONTHS[m.group(2)], int(m.group(1)))
    return None


def until_text(phrase, weekend_start, approx=False):
    """Closure end wording. A stated end that has passed while the closure is still listed
    becomes 'still closed, with no new reopening date' (the old estimate is kept in brackets)."""
    when = parse_until(phrase, weekend_start.year)
    if when is not None and when < weekend_start:
        return f"still closed past the earlier estimate of {phrase}, with no new reopening date"
    return ("until about " if approx else "until ") + f"<strong>{phrase}</strong>"

# ------------------------------------------------------------------ links

NEWS_PAGE = re.compile(r"/(news|media-releases?|media-centre|blog|latest-news|stories)(/|$)", re.I)
NEWS_ALLOW = set()


def safe_link(url):
    """Refuse generic news-page links (they change topic; Parks Victoria's booking notice became a scam warning).
    Link the standing information page instead."""
    if NEWS_PAGE.search(re.sub(r"^https?://[^/]+", "", url)) and url not in NEWS_ALLOW:
        raise ValueError(f"news page link, use the standing information page instead: {url}")
    return url

# ------------------------------------------------------------------ fire danger

RATING_ORDER = ["no rating", "moderate", "high", "extreme", "catastrophic"]


def parse_cfa_ratings(xml_text, days):
    """CFA tfbfdrforecast RSS -> {date_iso: {district: rating}} for the given ISO dates."""
    out = {}
    for item in re.findall(r"<item>(.*?)</item>", xml_text, re.S):
        title = re.search(r"<title>(.*?)</title>", item, re.S).group(1)
        try:
            day = dt.datetime.strptime(title.strip(), "%A, %d %B %Y").date().isoformat()
        except ValueError:
            continue
        if day not in days:
            continue
        desc = html.unescape(re.search(r"<description>(.*?)</description>", item, re.S).group(1))
        part = desc.split("Fire Danger Ratings", 1)[-1]
        out[day] = {k.strip(): v.strip().lower() for k, v in re.findall(r"(?:<p>|<br>)([A-Za-z ]+):\s*([A-Z ]+?)(?=<br>|</p>)", part)
                    if v.strip().lower() in RATING_ORDER}
    return out


def top_rating(ratings_by_day):
    best = ""
    for day in (ratings_by_day or {}).values():
        for rating in day.values():
            r = rating.lower()
            if r in RATING_ORDER and (not best or RATING_ORDER.index(r) > RATING_ORDER.index(best)):
                best = r
    return best


def fire_subject(subject, ratings_by_day):
    """Put 'Extreme fire danger' (or 'Catastrophic fire danger') right after the 'XX weekend:' prefix."""
    level = top_rating(ratings_by_day)
    if level not in ("extreme", "catastrophic") or "fire danger" in subject.lower():
        return subject
    words = level.capitalize() + " fire danger"
    head, sep, rest = subject.partition(": ")
    return f"{head}: {words}, {rest}" if sep else f"{words}: {subject}"

# ------------------------------------------------------------------ park alerts (Tasmania PWS)

def parse_pws_alerts(text):
    """Plain-text dump of the PWS alerts page -> [{category, headline, applies, body}]."""
    lines = [ln.replace("\u200b", "").strip() for ln in text.splitlines()]
    out = []
    i = 0
    while i < len(lines) - 2:
        cat = lines[i]
        if cat.endswith(":") and lines[i + 2].startswith("Applies from"):
            body = []
            j = i + 3
            while j < len(lines) and not lines[j].startswith("Last reviewed"):
                if lines[j] and lines[j] != "Show more/less":
                    body.append(lines[j])
                j += 1
            out.append({"category": cat[:-1], "headline": lines[i + 1],
                        "applies": lines[i + 2].replace("Applies from", "").strip(), "body": " ".join(body)})
            i = j
        i += 1
    return out


def first_sentence(text):
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    m = re.match(r"(.+?[.!?])(\s|$)", s)
    return (m.group(1) if m else s).strip()


def alert_hazard(alert):
    """The hazard in the official alert's own words (first sentence of its text)."""
    sentence = first_sentence(alert.get("body"))
    if not sentence:
        raise ValueError(f"alert has no text to say what the hazard is: {alert.get('headline')}")
    return sentence

# ------------------------------------------------------------------ WA Main Roads

def _event_key(event):
    return (re.sub(r"\s+", " ", str(event.get("location") or "")).strip().lower(),
            str(event.get("road") or "").strip().lower())


def dedupe_road_events(events):
    """Main Roads publishes most closures in both the closures and the incidents layer. Keep one, closures first."""
    seen = {}
    order = []
    for event in sorted(events, key=lambda ev: 0 if ev.get("kind") == "closure" else 1):
        key = _event_key(event)
        if key in seen:
            kept = seen[key]
            for field in ("traffic", "impact", "type"):
                if not kept.get(field) and event.get(field):
                    kept[field] = event[field]
            continue
        seen[key] = dict(event)
        order.append(key)
    return [seen[k] for k in order]


def wa_road_items(events):
    """Email bullets for Main Roads items. Roads that are closed come first."""
    items = []
    for ev in sorted(dedupe_road_events(events), key=lambda ev: 0 if "closed" in str(ev.get("type", "")).lower() else 1):
        loc = re.sub(r"\s+", " ", ev.get("location") or "").strip()
        place, _, cause = loc.rpartition(" - ")
        if not place:
            place, cause = loc, ""
        status = str(ev.get("type") or "").strip().rstrip(".")
        status = status[:1].lower() + status[1:] if status else "check conditions"
        status = re.sub(r"^road ", "", status)
        text = f"<strong>{html.escape(place)}</strong>"
        if cause:
            text += f" ({html.escape(cause.lower())})"
        text += f": {html.escape(status)}."
        items.append(text)
    return items

# ------------------------------------------------------------------ holidays

def load_holidays(path=HOLIDAYS_PATH):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _day(date_iso):
    d = dt.date.fromisoformat(date_iso)
    return d.strftime("%A ") + str(d.day) + d.strftime(" %B")


def holiday_bullet(state, link, start, end, data=None):
    """'<strong>Christmas and New Year public holidays:</strong> ...' for holidays in [start, end]."""
    data = data or load_holidays()
    st = data["states"][state]
    rows = [h for h in st["holidays"] if start <= h["date"] <= end]
    if not rows:
        return ""
    bits = []
    for h in rows:
        text = f"<strong>{_day(h['date'])}</strong> {h['name']}"
        if h.get("part_day"):
            text += f" ({h['part_day']})"
        bits.append(text)
    return (f"<strong>Christmas and New Year public holidays:</strong> {'; '.join(bits)} "
            f"({link(st['source_url'], st['source_label'])}). Expect busy camps and roads.")

# ------------------------------------------------------------------ layout

FOOTER_LINK = ("color:#444444;text-decoration:underline;font-size:15px;line-height:24px;"
               "display:inline-block;padding-top:6px;padding-bottom:6px;padding-left:2px;padding-right:2px;")
FOOTER_LINKS_TD = "font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:24px;color:#666666;padding-top:10px;"


def footer_links_row(privacy_url, unsubscribe_url):
    """Privacy and Unsubscribe, 15px with tap padding. Wording unchanged."""
    return (f'<tr><td style="{FOOTER_LINKS_TD}"><a href="{privacy_url}" style="{FOOTER_LINK}">Privacy</a> · '
            f'<a href="{unsubscribe_url}" style="{FOOTER_LINK}">Unsubscribe from this digest</a></td></tr>')


def closures_block(h2, p, newly_html="", reopened_html="", closed_rows=None, quiet_line=""):
    """Rows for the closures part of a digest.

    Nothing newly closed, reopened or closed: one 'Closures' heading and one line (quiet_line).
    Otherwise only the Newly closed / Reopened / Closed by region sections that have content:
    a section that is empty on its own is left out, not printed as "None this week."."""
    closed_rows = closed_rows or []
    if not newly_html and not reopened_html and not closed_rows:
        if not quiet_line:
            return []
        return [h2("Closures"), p(quiet_line)]
    out = []
    if newly_html:
        out += [h2("Newly closed"), p(newly_html)]
    if reopened_html:
        out += [h2("Reopened"), p(reopened_html)]
    if closed_rows:
        out += [h2("Closed by region")] + list(closed_rows)
    return out


def region_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", html.unescape(name).lower().replace("&", " ")).strip("-")


def none_closed_regions(all_regions, regions_with_listed_closures, status=None, state=None):
    """Regions for the 'None closed in:' line. A region is left out when the digest lists any
    closure there (long-term ones included) or, given status.json, when the site shows a closed camp there."""
    have = {region_slug(r) for r in regions_with_listed_closures}
    if status is not None and state:
        have |= {str(c.get("region") or "") for c in state_camps(status, state) if c.get("status") == "closed"}
    def closed(name):
        slug = region_slug(name)
        return any(h == slug or h.startswith(slug + "-") or slug.startswith(h + "-") for h in have if h)
    return [r for r in all_regions if not closed(r)]


def rest_line(state, total, listed_closed, full_list_url, link):
    """'No closure notice for N of the T ...' where N = T minus the closures the email lists.

    total: places on our list for the state (from status.json via state_counts).
    listed_closed: how many camps the email itself lists as closed, not the site's closed count,
    so N reads correctly straight after the listed closures. Raises if listed_closed > total."""
    total, listed_closed = int(total), int(listed_closed)
    if listed_closed < 0 or listed_closed > total:
        raise ValueError(f"listed_closed {listed_closed} is not between 0 and total {total}")
    label = STATE_LABELS.get(state, state.upper())
    return (f"No closure notice for {total - listed_closed} of the {total} {label} campgrounds on our list. "
            f"{link(full_list_url, 'Full list on the site')}.")
