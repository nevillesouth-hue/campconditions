"""Load per-state configuration. Only enabled states are built.

Victoria stays first so the shared map script and the top-level digest draft
remain Victorian. Australian Capital Territory, South Australia, Tasmania and
the Northern Territory can exist as config files before their release gates
pass. Those files are not a public build, digest or signup.
CAMPCONDITIONS_ENABLE cannot bypass a failed gate.
CAMPCONDITIONS_PREVIEW=tas with CAMPCONDITIONS_OUT outside dist writes
Tasmania pages for a local look, and does not enable the state. The same
preview switch writes Northern Territory pages when the value is nt.
"""
import html
import json
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_DIR = os.path.join(ROOT, "config", "states")


def _load(path):
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    if not isinstance(doc, dict) or not doc.get("slug"):
        raise ValueError(f"state config missing slug: {path}")
    return doc


def all_states():
    """Every state file, enabled or not, in slug order."""
    found = []
    if not os.path.isdir(CONFIG_DIR):
        return found
    for name in sorted(os.listdir(CONFIG_DIR)):
        if name.endswith(".json"):
            found.append(_load(os.path.join(CONFIG_DIR, name)))
    return found


def release_of(state):
    return (state or {}).get("release") or {}


def gates_pass(state):
    """Historical states have no release block and are not gated here.

    A foundation state passes only when it lists blocking gates and every
    blocking gate is ok. A gate with blocks_public false is a note and does
    not hide the state. An empty blocking list does not pass.
    """
    release = release_of(state)
    if not release:
        return True
    gates = release.get("gates") or []
    blocking = [gate for gate in gates if gate.get("blocks_public", True) is not False]
    return bool(blocking) and all(gate.get("ok") is True for gate in blocking)


def public_build_allowed(state):
    """Whether build.py may emit this state.

    Victoria, New South Wales and Queensland have no release block, so this
    stays true for them. A foundation stays false until release.public is true
    and every blocking gate is ok. Setting enabled, or CAMPCONDITIONS_ENABLE,
    is not enough. A gate marked blocks_public false does not hide the state.
    """
    release = release_of(state)
    if not release:
        return True
    if release.get("public") is not True:
        return False
    return gates_pass(state)


def digest_allowed(state):
    """Public digest drafts. Foundations also need release.digest true."""
    if not public_build_allowed(state):
        return False
    release = release_of(state)
    if not release:
        return True
    return release.get("digest") is True


def signup_allowed(state):
    """Public newsletter promise. Foundations also need release.signup true."""
    if not public_build_allowed(state):
        return False
    release = release_of(state)
    if not release:
        return True
    return release.get("signup") is True


SIGNUP_SLUGS = ("vic", "nsw", "nt", "qld", "sa", "tas", "wa")


def weekend_closures_line(region_name, state_name):
    """Sub-line for the region sign-up box.

    A region that is the whole state, such as South Australia or Tasmania,
    does not say "and the rest of" that same name.
    """
    region = str(region_name or "").strip()
    state = str(state_name or "").strip()
    if region and region.casefold() == state.casefold():
        return f"Get the weekend closures for {region} free each Thursday."
    return f"Get the weekend closures for {region} and the rest of {state} free each Thursday."


def signup_fieldset(offered, preselect=""):
    """Checkbox row used by the public form. Home passes an empty preselect."""
    boxes = []
    for state in offered:
        checked = " checked" if state.get("slug") == preselect else ""
        label = html.escape(str(state.get("abbrev") or state.get("name") or ""), quote=True)
        slug = html.escape(str(state.get("slug") or ""), quote=True)
        boxes.append(
            '<label style="display:inline-flex;align-items:center;gap:.35rem;font-weight:700;min-height:44px;margin:0">'
            f'<input type="checkbox" name="states" value="{slug}"{checked} style="width:1.15rem;height:1.15rem;margin:0"> {label}</label>'
        )
    return (
        '<fieldset style="border:0;margin:0 0 .45rem;padding:0;display:flex;flex-wrap:wrap;gap:.15rem .85rem;align-items:center">'
        '<legend style="font-weight:700;padding:0;margin:0 .35rem 0 0">States</legend>'
        + "".join(boxes)
        + '<input type="hidden" name="choose_states" value="1"></fieldset>'
    )


def signup_states():
    """States offered on the public form and reopen alert.

    South Australia, Tasmania, Western Australia and the Northern Territory are in the list and are omitted while signup is not allowed.
    The order is the one the nav and the state links use: Victoria first, then by name.
    """
    offered = []
    for slug in SIGNUP_SLUGS:
        try:
            state = by_slug(slug)
        except KeyError:
            continue
        if signup_allowed(state):
            offered.append(state)
    return offered


def enabled():
    """States the public build should emit.

    A state with enabled true is included when its release gates allow a
    public build. States with no release block keep the previous behaviour.
    Production does not set CAMPCONDITIONS_ENABLE; that variable only adds
    extra slugs for a preview and does not change the flag stored in the
    config file. It cannot add a state whose gates fail. Victoria is ordered
    first. Later states follow by slug.
    """
    chosen = [state for state in all_states() if state.get("enabled") and public_build_allowed(state)]
    have = {state.get("slug") for state in chosen}
    extra = os.environ.get("CAMPCONDITIONS_ENABLE") or ""
    for slug in extra.split(","):
        slug = slug.strip()
        if not slug or slug in have:
            continue
        state = by_slug(slug)
        if not public_build_allowed(state):
            continue
        chosen.append(state)
        have.add(slug)
    chosen.sort(key=lambda state: (state.get("slug") != "vic", state.get("slug") or ""))
    return chosen


def page_states():
    """States whose pages this process may write.

    The public build is enabled() only. CAMPCONDITIONS_PREVIEW adds named
    foundation states when CAMPCONDITIONS_OUT is a directory outside dist/.
    That does not change enabled(), signup or the digest.
    """
    chosen = enabled()
    slugs = [slug.strip() for slug in (os.environ.get("CAMPCONDITIONS_PREVIEW") or "").split(",") if slug.strip()]
    out = (os.environ.get("CAMPCONDITIONS_OUT") or "").strip()
    if not slugs:
        return chosen
    if not out:
        raise SystemExit("CAMPCONDITIONS_PREVIEW needs CAMPCONDITIONS_OUT outside dist")
    dist = os.path.abspath(os.path.join(ROOT, "dist"))
    target = os.path.abspath(out if os.path.isabs(out) else os.path.join(ROOT, out))
    if target == dist or target.startswith(dist + os.sep):
        raise SystemExit("Refusing to write a preview state into dist")
    have = {state.get("slug") for state in chosen}
    for slug in slugs:
        if slug in have:
            continue
        chosen.append(by_slug(slug))
        have.add(slug)
    chosen.sort(key=lambda state: (state.get("slug") != "vic", state.get("slug") or ""))
    return chosen


def by_slug(slug):
    for state in all_states():
        if state.get("slug") == slug:
            return state
    raise KeyError(slug)


def path(state, key):
    rel = (state.get("files") or {}).get(key) or ""
    if not rel:
        return ""
    return rel if os.path.isabs(rel) else os.path.join(ROOT, rel)


def _ring_contains(lon, lat, ring):
    inside = False
    count = len(ring)
    j = count - 1
    for i in range(count):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > lat) != (yj > lat):
            denom = (yj - yi) or 1e-15
            if lon < (xj - xi) * (lat - yi) / denom + xi:
                inside = not inside
        j = i
    return inside


def _prepare_region(row):
    rings = []
    minx = miny = math.inf
    maxx = maxy = -math.inf
    for ring in row.get("rings") or []:
        if not ring or len(ring) < 3:
            continue
        rings.append(ring)
        for lon, lat in ring:
            minx, maxx = min(minx, lon), max(maxx, lon)
            miny, maxy = min(miny, lat), max(maxy, lat)
    if not rings or not row.get("id"):
        return None
    return {
        "id": row["id"],
        "rings": rings,
        "minx": minx,
        "miny": miny,
        "maxx": maxx,
        "maxy": maxy,
        "area": max(0.0, (maxx - minx) * (maxy - miny)),
    }


def _contains_region(prep, lon, lat):
    if lon < prep["minx"] or lon > prep["maxx"] or lat < prep["miny"] or lat > prep["maxy"]:
        return False
    hits = 0
    for ring in prep["rings"]:
        if _ring_contains(lon, lat, ring):
            hits += 1
    return hits % 2 == 1


_REGION_POLYGONS = {}


def _tourism_regions(state):
    """Official polygon regions, loaded once. None when this state has no file."""
    slug = state.get("slug") or ""
    if slug in _REGION_POLYGONS:
        return _REGION_POLYGONS[slug]
    rel = (state.get("files") or {}).get("tourism_regions") or ""
    if not rel:
        _REGION_POLYGONS[slug] = None
        return None
    path = rel if os.path.isabs(rel) else os.path.join(ROOT, rel)
    with open(path, encoding="utf-8") as handle:
        doc = json.load(handle)
    rows = []
    for row in doc.get("regions") or []:
        prep = _prepare_region(row)
        if prep:
            rows.append(prep)
    grid = {}
    for prep in rows:
        x0, y0 = int(math.floor(prep["minx"])), int(math.floor(prep["miny"]))
        x1, y1 = int(math.floor(prep["maxx"])), int(math.floor(prep["maxy"]))
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                grid.setdefault((x, y), []).append(prep)
    packed = {"rows": rows, "grid": grid}
    _REGION_POLYGONS[slug] = packed
    return packed


def _nearest_region(rows, lon, lat):
    best = None
    best_d = math.inf
    for prep in rows:
        dx = 0.0 if prep["minx"] <= lon <= prep["maxx"] else min(abs(lon - prep["minx"]), abs(lon - prep["maxx"]))
        dy = 0.0 if prep["miny"] <= lat <= prep["maxy"] else min(abs(lat - prep["miny"]), abs(lat - prep["maxy"]))
        dist = dx * dx + dy * dy
        if best is None or dist < best_d or (dist == best_d and prep["area"] < best["area"]):
            best, best_d = prep, dist
    return best["id"] if best else ""


def region_id(state, lon, lat):
    """Polygon region when this state has an official boundary file, else the first matching rule."""
    packed = _tourism_regions(state)
    if packed and packed["rows"]:
        hits = []
        for prep in packed["grid"].get((int(math.floor(lon)), int(math.floor(lat))), []):
            if _contains_region(prep, lon, lat):
                hits.append(prep)
        if hits:
            hits.sort(key=lambda prep: prep["area"])
            return hits[0]["id"]
        return _nearest_region(packed["rows"], lon, lat)
    for rule in state.get("region_rules") or []:
        if "lat_gt" in rule and not lat > rule["lat_gt"]:
            continue
        if "lat_lt" in rule and not lat < rule["lat_lt"]:
            continue
        if "lon_lt" in rule and not lon < rule["lon_lt"]:
            continue
        if "lon_gte" in rule and not lon >= rule["lon_gte"]:
            continue
        if "lat_gte" in rule and not lat >= rule["lat_gte"]:
            continue
        if "lon_gt" in rule and not lon > rule["lon_gt"]:
            continue
        return rule.get("id") or ""
    return ""


def regions(state):
    """Ordered (slug, name, blurb) rows for pages and the digest."""
    rows = []
    for key, value in (state.get("regions") or {}).items():
        rows.append((key, value.get("name") or key, value.get("blurb") or ""))
    return rows


def public_file(state, key):
    """Site path for a built file, such as /vic-towns.json."""
    rel = (state.get("files") or {}).get(key) or ""
    if not rel:
        return ""
    return "/" + os.path.basename(rel)


def _js_num(value):
    if isinstance(value, float) and value.is_integer():
        return f"{value:.1f}"
    return str(value)


_JS_OP = {
    "lat_gt": "lat > ",
    "lat_lt": "lat < ",
    "lon_lt": "lon < ",
    "lon_gte": "lon >= ",
    "lat_gte": "lat >= ",
    "lon_gt": "lon > ",
}


def js_region_function(state):
    """Town-search region names. Same cuts as region_id, in the map script's shape."""
    names = {key: (value.get("name") or key) for key, value in (state.get("regions") or {}).items()}
    rules = list(state.get("region_rules") or [])
    lines = ["  function regionName(lat, lon) {"]
    if not rules:
        lines.append('    return "";')
        lines.append("  }")
        return "\n".join(lines)
    body = rules[:-1] if len(rules) > 1 else []
    for rule in body:
        conds = []
        for key, value in rule.items():
            if key == "id" or key not in _JS_OP:
                continue
            conds.append(_JS_OP[key] + _js_num(value))
        lines.append(f'    if ({" && ".join(conds)}) return "{names.get(rule.get("id") or "", "")}";')
    if rules:
        lines.append(f'    return "{names.get(rules[-1].get("id") or "", "")}";')
    lines.append("  }")
    return "\n".join(lines)
