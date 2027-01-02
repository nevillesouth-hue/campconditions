#!/usr/bin/env python3
"""Every place that lists the covered states must name every live state.

The places are listed in data/states-covered-places.json and explained in
docs/states-covered-checklist.md. "Live" comes from the site's own source of
truth, scripts/states.py (config/states/*.json with enabled true and passing
its release gates). ACT is off today and is not checked. If it is ever enabled
this test starts requiring it everywhere, with no edit here.

Run by scripts/test.py after the build. It can also be run alone:
    python3 scripts/test_states_covered.py
Places that read dist/ are skipped, with a note, when dist/ does not exist.
PDF places are skipped, with a note, when pdftotext is not installed.
"""
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import states  # noqa: E402

PLACES_FILE = os.path.join(ROOT, "data", "states-covered-places.json")
CHECKLIST_DOC = os.path.join(ROOT, "docs", "states-covered-checklist.md")
DIST = os.path.join(ROOT, "dist")

# KNOWN GAPS. Places that were already missing a live state when this checklist
# was added (7 Dec 2026). They are allowed ONLY so CI stays green. The copy is
# NOT changed here: each fix needs Nev's approval as a separate change.
# Key: (place id, state slug). Value: what is missing and where the fix is
# written up. When a gap is fixed, delete its line. A line for a gap that is
# already fixed only prints a note, so a copy fix never blocks a deploy.
KNOWN_GAPS = {
    # No known gaps. Add a commented (place id, slug) line only for a gap Nev has not approved a fix for.
}


def load_places(path=PLACES_FILE):
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    return doc["places"]


def _present(state, region, how):
    slug = state["slug"]
    if how == "names":
        return state["name"] in region
    if how == "abbrevs":
        return re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(state["abbrev"]), region) is not None
    if how == "slugs":
        return re.search(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(slug), region) is not None
    if how == "links":
        return "/%s/" % slug in region
    if how == "locs":
        return "<loc>https://campconditions.au/%s/</loc>" % slug in region
    if how == "form_values":
        return 'value="%s"' % slug in region
    if how == "filename_slugs":
        return slug in re.split(r"[-_.]", region)
    raise ValueError("unknown match type " + how)


def _read_text(place, notes):
    """Text to search, or None when this place cannot be read here."""
    kind = place["kind"]
    rel = place["file"]
    if kind == "dist":
        if not os.path.isdir(DIST):
            notes.append("%s: no dist/, skipped" % place["id"])
            return None
        path = os.path.join(DIST, rel)
    elif kind == "source":
        path = os.path.join(ROOT, rel)
    elif kind == "pdf":
        if not shutil.which("pdftotext"):
            notes.append("%s: pdftotext not installed, skipped" % place["id"])
            return None
        path = os.path.join(ROOT, rel)
        if not os.path.isfile(path):
            return ""
        out = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True)
        return re.sub(r"\s+", " ", out.stdout)
    else:
        raise ValueError("unknown kind " + kind)
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    # sitemap.xml is an index of per-state sitemaps; search those too.
    if kind == "dist" and rel == "sitemap.xml" and "<sitemapindex" in text:
        for child in re.findall(r"<loc>https://campconditions.au/(sitemap-[a-z]+\.xml)</loc>", text):
            child_path = os.path.join(DIST, child)
            if os.path.isfile(child_path):
                text += open(child_path, encoding="utf-8").read()
    return text


def _per_state(place, wanted, notes):
    """Places that are one file per state: the file must exist (and carry fields)."""
    problems = []
    for state in wanted:
        rel = place["file"].format(slug=state["slug"])
        if place["kind"] == "dist":
            if not os.path.isdir(DIST):
                notes.append("%s: no dist/, skipped" % place["id"])
                return []
            path = os.path.join(DIST, rel)
        else:
            path = os.path.join(ROOT, rel)
        if not os.path.isfile(path) or os.path.getsize(path) == 0:
            problems.append((state["slug"], "%s is missing or empty (%s)" % (rel, state["name"])))
            continue
        if place["match"] == "config_fields":
            with open(path, encoding="utf-8") as handle:
                doc = json.load(handle)
            for field in place.get("fields", []):
                if not doc.get(field):
                    problems.append((state["slug"], "%s has no %s" % (rel, field)))
    return problems


def check_place(place, live, signup, notes):
    """Return a list of (slug, message) for states missing from this place."""
    wanted = signup if place.get("states_from") == "signup" else live
    if place.get("per_state"):
        return _per_state(place, wanted, notes)
    problems = []
    for rel in [place["file"]] + list(place.get("also_files", [])):
        one = dict(place, file=rel)
        text = _read_text(one, notes)
        if text is None:
            continue
        if text == "":
            problems.append(("*", "%s is missing or empty" % rel))
            continue
        if place.get("pattern"):
            regions = [m.group(1) for m in re.finditer(place["pattern"], text, re.S)]
        else:
            regions = [text]
        if place.get("join") and regions:
            regions = ["\n".join(regions)]
        if len(regions) < int(place.get("min_occurrences", 1)):
            problems.append(("*", "pattern not found in %s (the page or the pattern changed; update data/states-covered-places.json)" % rel))
            continue
        for region in regions:
            for state in wanted:
                if not _present(state, region, place["match"]):
                    problems.append((state["slug"], "%s is missing %s" % (rel, state["name"])))
    return problems


def evaluate(places, live, signup, known_gaps):
    """Return (errors, notes). errors is empty when everything is covered."""
    errors, notes = [], []
    allowed_used = set()
    for place in places:
        if place["kind"] == "manual":
            continue
        for slug, message in check_place(place, live, signup, notes):
            if slug != "*" and (place["id"], slug) in known_gaps:
                allowed_used.add((place["id"], slug))
                continue
            errors.append("%s (%s): %s" % (place["id"], place["what"], message))
    for key, why in sorted(known_gaps.items()):
        if key not in allowed_used and any(p["id"] == key[0] and p["kind"] != "manual" for p in places):
            notes.append("known gap %s/%s looks fixed (or was skipped); remove it from KNOWN_GAPS (%s)" % (key[0], key[1], why))
    return errors, notes


def check_file_shape(places):
    errors = []
    seen = set()
    for place in places:
        pid = place.get("id")
        if not pid or pid in seen:
            errors.append("places file: missing or duplicate id %r" % pid)
        seen.add(pid)
        for key in ("what", "how_to_check", "kind"):
            if not place.get(key):
                errors.append("places file: %s has no %s" % (pid, key))
        if place.get("kind") != "manual":
            for key in ("file", "match"):
                if not place.get(key):
                    errors.append("places file: %s has no %s" % (pid, key))
            if place.get("pattern"):
                try:
                    re.compile(place["pattern"])
                except re.error as exc:
                    errors.append("places file: %s bad pattern: %s" % (pid, exc))
    if os.path.isfile(CHECKLIST_DOC):
        doc = open(CHECKLIST_DOC, encoding="utf-8").read()
        for place in places:
            if "`%s`" % place.get("id") not in doc:
                errors.append("docs/states-covered-checklist.md does not mention `%s`" % place.get("id"))
    else:
        errors.append("docs/states-covered-checklist.md is missing")
    return errors


def self_test(places, live, signup):
    """The check must be able to fail: add a pretend live state nobody names."""
    fake = {"slug": "zz", "name": "Zedland", "abbrev": "ZZ"}
    errors, _ = evaluate(places, live + [fake], signup + [fake], {})
    automatic = [p for p in places if p["kind"] != "manual" and (p["kind"] == "source" or os.path.isdir(DIST))]
    auto_ids = {p["id"] for p in automatic if p["kind"] != "pdf" or shutil.which("pdftotext")}
    flagged = {e.split(" ", 1)[0] for e in errors}
    missed = sorted(auto_ids - flagged)
    return ["self-test: a pretend state was not caught by %s" % pid for pid in missed]


def trip_check_on():
    """Trip Check switch, config/trip-check.json. Missing or unreadable means shelved."""
    try:
        with open(os.path.join(ROOT, "config", "trip-check.json"), encoding="utf-8") as handle:
            return json.load(handle).get("enabled") is True
    except (OSError, ValueError):
        return False


def without_shelved_trip_check(places):
    """While Trip Check is shelved its page is not published, so its page checks are skipped."""
    if trip_check_on():
        return places
    out = []
    for place in places:
        if place.get("file") == "trip-check/index.html":
            continue
        if "trip-check/index.html" in place.get("also_files", []):
            place = dict(place, also_files=[f for f in place["also_files"] if f != "trip-check/index.html"])
        out.append(place)
    return out


def main():
    places = without_shelved_trip_check(load_places())
    live = states.enabled()
    signup = states.signup_states()
    slugs = [s["slug"] for s in live]
    errors = check_file_shape(places)
    if "vic" not in slugs or len(slugs) < 2:
        errors.append("live states look wrong: %s" % slugs)
    new_errors, notes = evaluate(places, live, signup, KNOWN_GAPS)
    errors += new_errors
    errors += self_test(places, live, signup)
    for note in notes:
        print("NOTE", note)
    checked = sum(1 for p in places if p["kind"] != "manual")
    manual = sum(1 for p in places if p["kind"] == "manual")
    print("states covered: live states %s; %d places checked, %d manual, %d known gaps allowed" % (",".join(slugs), checked, manual, len(KNOWN_GAPS)))
    if errors:
        for line in errors:
            print("FAIL", line)
        sys.exit(1)


if __name__ == "__main__":
    main()
