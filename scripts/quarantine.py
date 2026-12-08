"""Per-record quarantine for the site build.

One bad record (for example an OpenStreetMap camp whose category went missing in a
weekly refresh) must not stop every other page from updating. Instead:

- a published camp that lost a required value keeps the last value it had in git
  history (never a guessed one) and is logged;
- a camp with no earlier good value is left off the site (pending) and logged;
- the deploy is blocked only when the problem is wide: more than BLOCK_TOTAL camps,
  or more than BLOCK_STATE_SHARE of one state's camps (at least BLOCK_STATE_MIN).

The log is written to data/quarantine.json (not committed), added to status.json,
and listed in the GitHub Actions job summary by scripts/test.py.
"""
import json
import os
import subprocess
import sys

BLOCK_TOTAL = 25
BLOCK_STATE_SHARE = 0.05
BLOCK_STATE_MIN = 3
# How many earlier commits of a data file to search for the last good value.
HISTORY_DEPTH = 30

PUBLISHED = "published"
PENDING = "pending"


def _git(root, *args):
    try:
        out = subprocess.run(["git", "-C", root, *args], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return out.stdout


def _rows(doc):
    """Rows keyed by id from an OSM camps file (list or {sites}) or a corrections file ({id: fields})."""
    if isinstance(doc, dict) and isinstance(doc.get("sites") or doc.get("camps"), list):
        doc = doc.get("sites") or doc.get("camps")
    if isinstance(doc, list):
        return {str(r.get("osm_id")): r for r in doc if isinstance(r, dict) and r.get("osm_id")}
    if isinstance(doc, dict):
        return {str(k): v for k, v in doc.items() if isinstance(v, dict)}
    return {}


def _commits(root, rel):
    raw = _git(root, "log", "-n", str(HISTORY_DEPTH), "--format=%H %cI", "--", rel)
    if not raw:
        return []
    out = []
    for line in raw.decode("utf-8", "replace").splitlines():
        sha, _, when = line.partition(" ")
        if sha:
            out.append((sha, when))
    return out


_DOC_CACHE = {}


def _doc_at(root, sha, rel):
    key = (root, sha, rel)
    if key not in _DOC_CACHE:
        raw = _git(root, "show", f"{sha}:{rel}")
        try:
            _DOC_CACHE[key] = _rows(json.loads(raw)) if raw else {}
        except ValueError:
            _DOC_CACHE[key] = {}
    return _DOC_CACHE[key]


def last_good(root, rel_paths, record_id, field, valid):
    """Most recent committed value of `field` for `record_id` that passes `valid`.

    Searches the history of each file in rel_paths (newest commit first). Returns
    {"value", "commit", "committed", "first_seen"} or None. first_seen is the date of
    the newer commit in which the good value was no longer there (or None when the
    value went missing outside git, for example in the working tree).
    """
    best = None
    for rel in rel_paths:
        if not rel:
            continue
        newer = None
        for sha, when in _commits(root, rel):
            row = _doc_at(root, sha, rel).get(str(record_id))
            value = (row or {}).get(field)
            if isinstance(value, str):
                value = value.strip()
            if row is not None and valid(value):
                found = {"value": value, "commit": sha[:7], "committed": when,
                         "first_seen": newer[1][:10] if newer else None}
                if best is None or when > best["committed"]:
                    best = found
                break
            newer = (sha, when)
    return best


def entry(state, record_id, name, field, reason, status, carried=None, slug=None):
    """One quarantine log row."""
    row = {
        "id": str(record_id or ""),
        "slug": slug or "",
        "name": name or "",
        "state": state or "",
        "field": field,
        "reason": reason,
        "status": status,
        "value_carried_forward": (carried or {}).get("value"),
        "from_commit": (carried or {}).get("commit") or "",
        "first_seen": (carried or {}).get("first_seen") or "",
    }
    return row


def resolve_field(root, rel_paths, state, row, field, valid, today, slug=None):
    """Return (value or None, quarantine entry or None) for a record whose field may be bad.

    A good value is returned unchanged with no entry. A bad one is replaced with the last
    good committed value (status published), or left out (status pending) when there is none.
    """
    value = row.get(field)
    if isinstance(value, str):
        value = value.strip()
    if valid(value):
        return value, None
    shown = repr(value) if value not in (None, "") else "missing"
    carried = last_good(root, rel_paths, row.get("osm_id"), field, valid)
    if carried:
        reason = f"{field} {shown} in the current data; last good value kept"
        log = entry(state, row.get("osm_id"), row.get("name"), field, reason, PUBLISHED, carried, slug)
        return carried["value"], log
    reason = f"{field} {shown} and no earlier good value in git history; left off the site"
    log = entry(state, row.get("osm_id"), row.get("name"), field, reason, PENDING, None, slug)
    log["first_seen"] = today
    return None, log


def blocking(entries, state_totals, total=BLOCK_TOTAL, share=BLOCK_STATE_SHARE, minimum=BLOCK_STATE_MIN):
    """Reasons to block the deploy, or [] when quarantine is narrow enough to publish.

    entries: quarantine rows (each with a state and an id or slug).
    state_totals: {state: number of camps in that state} for the share test.
    """
    camps = {}
    for row in entries or []:
        key = (row.get("state") or "", row.get("id") or row.get("slug") or row.get("name") or "")
        camps[key] = row
    reasons = []
    if len(camps) > total:
        reasons.append(f"{len(camps)} camps quarantined (limit {total})")
    by_state = {}
    for state, _ in camps:
        by_state[state] = by_state.get(state, 0) + 1
    for state, count in sorted(by_state.items()):
        size = (state_totals or {}).get(state) or 0
        if count >= minimum and (size == 0 or count > share * size):
            reasons.append(f"{state or '?'}: {count} of {size} camps quarantined (over {share:.0%}, minimum {minimum})")
    return reasons


def write_log(path, entries, generated):
    doc = {
        "note": "Camps with a bad value in this build. Published ones keep their last good committed value; "
                "pending ones are left off the site until the data is fixed. Rebuilt on every build; not committed.",
        "generated": generated,
        "count": len(entries),
        "published": sum(1 for r in entries if r.get("status") == PUBLISHED),
        "pending": sum(1 for r in entries if r.get("status") == PENDING),
        "camps": entries,
    }
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(doc, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    os.replace(tmp, path)
    return doc


def feed_block(entries):
    """The quarantine section of status.json."""
    return {
        "count": len(entries),
        "camps": [{k: r.get(k) for k in ("id", "slug", "name", "state", "field", "reason", "status",
                                           "value_carried_forward", "first_seen")} for r in entries],
    }


def _cell(text):
    return str(text if text not in (None, "") else "-").replace("|", "\\|").replace("\n", " ")


def summary_markdown(entries, test_warnings=(), blocked=()):
    lines = ["## Data quarantine", ""]
    if blocked:
        lines.append("**Deploy blocked:** " + "; ".join(blocked))
        lines.append("")
    if not entries:
        lines.append("No camps quarantined in this build.")
    else:
        lines.append(f"{len(entries)} camp(s) quarantined. The rest of the site updated as normal.")
        lines.append("")
        lines.append("| State | Camp | Id | Field | Status | Value kept | First seen | Reason |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for r in entries:
            lines.append("| " + " | ".join(_cell(r.get(k)) for k in (
                "state", "name", "id", "field", "status", "value_carried_forward", "first_seen", "reason")) + " |")
    if test_warnings:
        lines += ["", f"### Per-camp test problems ({len(test_warnings)})", ""]
        for item in test_warnings[:100]:
            lines.append("- " + _cell(" ".join(str(x) for x in item)))
    return "\n".join(lines) + "\n"


def write_summary(markdown):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return False
    try:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(markdown)
        return True
    except OSError as exc:
        print("WARN job summary not written", exc, file=sys.stderr)
        return False
