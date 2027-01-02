"""Sitemap lastmod dates that follow real content changes, not the build time.

data/sitemap-lastmod.json (committed) maps each sitemap path to a hash of the
page's meaningful content and the date that hash last changed. A build compares
each page with the committed record:
  * same hash: the recorded date is kept;
  * new page, or a changed hash: the date becomes the later of the recorded date
    and the date of the latest commit, so it never moves backwards and never
    follows the clock of a scheduled rebuild.
Build-time stamps (the "Updated ..." line, the built meta tag, checked-at lines,
dateModified, map-points cache keys) are ignored, so a rebuild with the same
content gives the same hashes. The result depends only on the page content, the
committed record and the git history, so it is deterministic.
"""
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
from zoneinfo import ZoneInfo

LEDGER_NAME = os.path.join("data", "sitemap-lastmod.json")

_BUILD_STAMP_PATTERNS = [
    # <meta name="campconditions-built" content="...">
    (re.compile(r'(<meta name="campconditions-built" content=")[^"]*(")'), r"\1\2"),
    # Freshness bar and camp "Checked ..." line show the build time.
    (re.compile(r'(<span id="updated-line">)[^<]*(</span>)'), r"\1\2"),
    (re.compile(r'(<span class="muted" id="checked-line">)[^<]*(</span>)'), r"\1\2"),
    # data-checked is the build time on the alerts lines.
    (re.compile(r'(\sdata-checked=")[^"]*(")'), r"\1\2"),
    (re.compile(r'("dateModified":\s*")[^"]*(")'), r"\1\2"),
    # Map point files are cache-busted with the build minute.
    (re.compile(r'(/map-points/[A-Za-z0-9_.-]+\.json\?v=)[0-9]+'), r"\1"),
]
_BUILT_META = re.compile(r'<meta name="campconditions-built" content="([^"]*)"')


def _spoken_forms(built_iso):
    """The build time as the pages print it, e.g. '2 January 2027, 7:36 PM AEDT'."""
    try:
        when = dt.datetime.fromisoformat(built_iso).astimezone(ZoneInfo("Australia/Melbourne"))
    except ValueError:
        return []
    hour = when.hour % 12 or 12
    ampm = "AM" if when.hour < 12 else "PM"
    zone = when.tzname() or ""
    forms = set()
    for month in (when.strftime("%B"), when.strftime("%b")):
        forms.add(f"{when.day} {month} {when.year}, {hour}:{when.minute:02d} {ampm} {zone}".strip())
    return sorted(forms, key=len, reverse=True)


def normalise(text):
    """Drop build-time stamps so unchanged content hashes the same on every build."""
    built = _BUILT_META.search(text)
    if built:
        iso = built.group(1)
        if iso:
            text = text.replace(iso, "")
        for form in _spoken_forms(iso):
            text = text.replace(form, "")
    for pattern, repl in _BUILD_STAMP_PATTERNS:
        text = pattern.sub(repl, text)
    return text


def page_file(out, url):
    rel = url.lstrip("/")
    if url.endswith("/"):
        return os.path.join(out, rel, "index.html")
    candidate = os.path.join(out, rel)
    if os.path.isfile(candidate):
        return candidate
    return os.path.join(out, rel, "index.html")


def content_hash(out, url):
    path = page_file(out, url)
    if not os.path.isfile(path):
        return ""
    with open(path, "rb") as handle:
        raw = handle.read()
    if path.endswith((".html", ".txt", ".xml", ".json")):
        raw = normalise(raw.decode("utf-8", errors="replace")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def load_ledger(root):
    path = os.path.join(root, LEDGER_NAME)
    if not os.path.isfile(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return data.get("pages", data) if isinstance(data, dict) else {}


def head_commit_date(root, fallback):
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs"], cwd=root, text=True,
                             capture_output=True, timeout=30)
        value = out.stdout.strip()
        if out.returncode == 0 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return value
    except (OSError, subprocess.SubprocessError):
        pass
    return fallback


def lastmod_dates(root, out, urls, today):
    """Return {url: lastmod} for the sitemap urls."""
    ledger = load_ledger(root)
    changed_date = None
    result = {}
    for url in urls:
        digest = content_hash(out, url)
        record = ledger.get(url) if isinstance(ledger.get(url), dict) else None
        if record and digest and record.get("hash") == digest and record.get("date"):
            result[url] = record["date"]
            continue
        if changed_date is None:
            changed_date = head_commit_date(root, today)
        previous = (record or {}).get("date") or ""
        result[url] = max(previous, changed_date)
    return result


def snapshot(root, out, urls, date):
    """Ledger content for the given urls, for committing after an intentional change."""
    pages = {}
    for url in urls:
        pages[url] = {"hash": content_hash(out, url), "date": date}
    return {"pages": dict(sorted(pages.items()))}
