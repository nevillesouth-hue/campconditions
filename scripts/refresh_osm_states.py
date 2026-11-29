#!/usr/bin/env python3
"""Weekly refresh of the New South Wales and Queensland OpenStreetMap camps and town lists.

    python3 scripts/refresh_osm_states.py camps nsw|qld [extract.osm.pbf]
    python3 scripts/refresh_osm_states.py towns nsw|qld

camps: re-reads the Geofabrik extract for the state with the same extractor as
build_osm_nsw.py and build_osm_qld.py, then applies the same care rule as
Victoria (build_osm.vet_camps). A camp is published when it is already in the
published file, or already has a record in the state's manual corrections file.
Any other id is written to the state's pending file and left off the map until a
person adds a record. A published camp that the new pull no longer has (gone from
OpenStreetMap, or newly filtered out by a tag change) is kept with its last-known
record and listed in the state's pending-removals file with the date it was first
missed and the reason. Only an exclude record in the corrections file removes it.
The corrections overlay is not written into the published
file: the site build still applies it, as before. manual-corrections-*.json is
only read, never written.

towns: re-runs the existing town and place-point fetch for the state
(fetch_nsw_towns.py, or fetch_qld_reference.py places).

Both modes soft-fail like build_osm.py: any error, or a result that is much
smaller than the file already committed, leaves the committed files exactly as
they were, prints a WARN line and exits 0. One state failing never stops
another state's step or the Victorian refresh.
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_osm
import states

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "CampConditions.au/0.1 (+https://campconditions.au)"
NE_URL = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson"
NE_PATH = os.environ.get("NSW_ADMIN_GEOJSON") or "/tmp/nsw/ne_admin1.geojson"
# A refresh that would shrink a published list by more than this share is treated as a bad
# download or a broken extract, and the committed file is kept.
MIN_KEEP = build_osm.MIN_KEEP
SLUGS = ("nsw", "qld")


def _download(url, path, min_bytes):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.isfile(path) and os.path.getsize(path) > min_bytes:
        print(f"Using cached file {path}")
        return path
    print(f"Downloading {url}")
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    tmp = path + ".part"
    with urllib.request.urlopen(request, timeout=180) as response, open(tmp, "wb") as handle:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            handle.write(chunk)
    if os.path.getsize(tmp) <= min_bytes:
        os.remove(tmp)
        raise RuntimeError(f"download from {url} was too small")
    os.replace(tmp, path)
    return path


def _extractor(slug, pbf):
    import build_osm_nsw
    if slug == "nsw":
        _download(NE_URL, NE_PATH, 1_000_000)
        keep, drop = build_osm_nsw.load_outlines(NE_PATH)
        extractor = build_osm_nsw.Extractor(keep, drop)
        note = build_osm_nsw.BOUNDARY_NOTE
    else:
        import build_osm_qld
        extractor = build_osm_qld.Extractor(build_osm_qld.load_outline())
        note = build_osm_qld.BOUNDARY_NOTE
    extractor.keep_tags = True
    return extractor, note


def refresh_camps(slug, pbf_path=None):
    import build_osm_nsw
    state = states.by_slug(slug)
    published_path = states.path(state, "osm_camps")
    pending_path = states.path(state, "pending")
    removals_path = states.path(state, "pending_removals")
    corrections_path = states.path(state, "corrections")
    if not (published_path and pending_path and removals_path and corrections_path):
        raise RuntimeError(f"{slug} config is missing osm_camps, pending, pending_removals or corrections")
    osm = state.get("osm") or {}
    pbf = _download(osm["pbf_url"], pbf_path or os.environ.get(slug.upper() + "_OSM_PBF") or osm["default_pbf"], 1_000_000)
    extractor, note = _extractor(slug, pbf)
    previous = build_osm.load_published(published_path)
    extractor.set_watch(camp.get("osm_id") for camp in previous)
    camps = extractor.run(pbf)
    extracted_ids = {camp.get("osm_id") for camp in camps}
    print(f"Classified {slug.upper()} camps {len(camps)}")
    camps = build_osm.dedupe_internal(camps, {camp.get("osm_id") for camp in previous})
    camps = sorted(camps, key=lambda camp: (camp.get("name") or "").lower())
    corrections = build_osm.load_corrections(corrections_path)
    publish, pending = build_osm.vet_camps(camps, [], corrections, previous, apply=False)
    # A published camp that this pull no longer has is kept, with its last-known record, and
    # listed for review. Only an exclude record in the corrections file removes a camp.
    kept, removals = build_osm.track_removals(
        previous, extracted_ids, publish, corrections, extractor.watched,
        build_osm.load_removals(removals_path), datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    publish = publish + kept
    print(f"{slug.upper()} published camps missing from this pull and kept for review: {len(kept)}")
    build_osm.check_shrink(previous, publish, corrections, slug.upper())
    publish = sorted(publish, key=lambda camp: (camp.get("name") or "").lower())
    doc = {
        "attribution": build_osm_nsw.ATTRIBUTION,
        "boundary": note,
        "fee_note": build_osm_nsw.FEE_NOTE,
        "count": len(publish),
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sites": publish,
    }
    os.makedirs(os.path.dirname(published_path), exist_ok=True)
    with open(published_path, "w", encoding="utf-8") as handle:
        json.dump(doc, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    build_osm.write_pending(pending, pending_path, os.path.basename(corrections_path))
    build_osm.write_removals(removals, removals_path, os.path.basename(corrections_path))
    print(f"{slug.upper()} published {len(publish)} (was {len(previous)}), pending {len(pending)}")


def _count(path):
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    return len(doc) if isinstance(doc, list) else 0


def guarded(paths, run):
    """Run a fetch that rewrites `paths`. Keep the old bytes on any error or a big shrink."""
    old = {}
    for path in paths:
        with open(path, "rb") as handle:
            old[path] = handle.read()
    try:
        run()
        for path in paths:
            before = len(json.loads(old[path]))
            after = _count(path)
            if before and after < MIN_KEEP * before:
                raise RuntimeError(f"{os.path.basename(path)} would shrink from {before} to {after} rows")
    except BaseException as exc:
        for path, body in old.items():
            with open(path, "wb") as handle:
                handle.write(body)
        raise RuntimeError(str(exc) or exc.__class__.__name__)


def refresh_towns(slug):
    state = states.by_slug(slug)
    paths = [states.path(state, "towns"), states.path(state, "places")]
    if slug == "nsw":
        import fetch_nsw_towns
        guarded(paths, fetch_nsw_towns.main)
    else:
        import fetch_qld_reference
        guarded(paths, lambda: fetch_qld_reference.towns(fetch_qld_reference.places()))
    print(f"{slug.upper()} town lists refreshed: " + ", ".join(f"{os.path.basename(p)} {_count(p)}" for p in paths))


def main(argv):
    if len(argv) < 3 or argv[1] not in ("camps", "towns") or argv[2] not in SLUGS:
        print(__doc__)
        return 2
    mode, slug = argv[1], argv[2]
    try:
        if mode == "camps":
            refresh_camps(slug, argv[3] if len(argv) > 3 else None)
        else:
            refresh_towns(slug)
    except BaseException as exc:
        if isinstance(exc, KeyboardInterrupt):
            raise
        print(f"WARN {slug.upper()} OSM {mode} refresh left the committed files unchanged: {exc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
