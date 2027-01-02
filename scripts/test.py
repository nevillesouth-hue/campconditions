import gzip,os,re,json,sys,html,math,subprocess,tempfile,urllib.parse,hashlib,zlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
os.environ["CC_TEST_INLINE_SHARED"] = "1"
os.environ["PYTHONPATH"] = os.path.join(os.path.dirname(os.path.abspath(__file__))) + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
import inline_shared_for_tests
inline_shared_for_tests.install()

def _sitemap_all_text(dist):
    """sitemap.xml is an index of per-state sitemaps; return the index plus every child sitemap."""
    text = open(os.path.join(dist, "sitemap.xml"), encoding="utf-8").read()
    if "<sitemapindex" in text:
        for child in re.findall(r"<loc>https://campconditions.au/(sitemap-[a-z]+\.xml)</loc>", text):
            text += open(os.path.join(dist, child), encoding="utf-8").read()
    return text
def tip_presentation(label, html_blob, txt_blob, bad):
  """Approved digest tip presentation (HTML + plain text). Chip in appears once, in the tip block."""
  if '<strong>Been somewhere lately?</strong>' not in html_blob: bad.append((label, "bold report"))
  if '<strong>The digests stay free.</strong> If they’re useful' not in html_blob or html_blob.count("<strong>The digests stay free") != 1: bad.append((label, "bold tip opener"))
  if '<br><a href="https://campconditions.au/support/" style="color:#2f5d3a;">Chip in</a> $5, $10 or $20<br>As a thank-you, supporters get the Supporter Pack — an All-Year Trip-Prep Kit and a printable Camp Logbook. It\'s our way of saying thanks.<br>No pressure either way.' not in html_blob: bad.append((label, "chip in link"))
  if html_blob.lower().count("supporter pack") != 1: bad.append((label, "gift line once"))
  if html_blob.count("campconditions.au/support") != 1 or ">https://campconditions.au/support" in html_blob or "→ Chip in" in html_blob: bad.append((label, "support url visible"))
  if "Chip in</a> (optional)" in html_blob: bad.append((label, "chip in twice"))
  for bit in ("Free every Thursday.", "Tell a mate about CampConditions", "What matters this weekend", "Know someone heading bush this summer?", 'href="https://campconditions.au/"', ">campconditions.au</a> to get these free updates every Thursday.", "mailto:?subject="):
    if bit not in html_blob: bad.append((label, bit))
  if txt_blob:
    if "\nChip in $5, $10 or $20\nAs a thank-you, supporters get the Supporter Pack — an All-Year Trip-Prep Kit and a printable Camp Logbook. It's our way of saying thanks.\nNo pressure either way." not in txt_blob or "campconditions.au/support" in txt_blob: bad.append((label + " txt", "chip in"))
    if "mailto:" in txt_blob: bad.append((label + " txt", "mailto"))
    if "Chip in (optional)" in txt_blob: bad.append((label + " txt", "chip in twice"))
    for bit in ("Free every Thursday.", "Tell a mate about CampConditions", "What matters this weekend", "Know someone heading bush this summer?", "campconditions.au (https://campconditions.au/)"):
      if bit not in txt_blob: bad.append((label + " txt", bit))
  for blob, chip in ((html_blob, "Chip in</a> $5, $10 or $20"), (txt_blob, "Chip in $5, $10 or $20")):
    if not blob: continue
    order = ("Free every Thursday.", "Been somewhere lately?", "Know someone heading bush this summer?", "The digests stay free.", chip, "No pressure either way.", "Not an official warning service")
    at = [blob.find(bit) for bit in order]
    head = "Newly closed" if "Newly closed" in blob else "Closed, by region"
    if any(i < 0 for i in at) or any(at[i] >= at[i + 1] for i in range(len(at) - 1)) or not (0 <= at[0] < blob.find(head)): bad.append((label, "tip order"))
D=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"dist");bad=[];warnings=[];n=0;ldn=0;spoken_dates=0
# A camp name containing </script> must stay inside the JSON-LD block (no script breakout).
# ld() is read from source so this check does not import build.py, which would run a full site build.
_ld_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build.py"), encoding="utf-8").read()
_ld_match = re.search(r"^def ld\(obj\): return .+?$", _ld_src, re.M)
if not _ld_match:
    bad.append(("json-ld", "ld() missing"))
else:
    _ld_ns = {"json": json}
    exec(_ld_match.group(0), _ld_ns)
    _poison = "Willow </script><img src=x onerror=alert(1)> Camp"
    _ld_html = _ld_ns["ld"]({"@context": "https://schema.org", "@type": "Campground", "name": _poison})
    _ld_blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', _ld_html, re.S)
    if len(_ld_blocks) != 1:
        bad.append(("json-ld", "script breakout", len(_ld_blocks)))
    else:
        try:
            _ld_parsed = json.loads(_ld_blocks[0])
        except json.JSONDecodeError:
            bad.append(("json-ld", "invalid json after </script> name"))
        else:
            if _ld_parsed.get("name") != _poison:
                bad.append(("json-ld", "name not recovered"))
            if "<" in _ld_blocks[0]:
                bad.append(("json-ld", "raw < in json-ld"))
def draft_dir(path):
  return "digest" in path.replace("\\", "/").split("/")
_asset_hash = {}
def asset_hash(rel):
  if rel not in _asset_hash:
    path = os.path.join(D, rel.lstrip("/"))
    _asset_hash[rel] = hashlib.sha256(open(path, "rb").read()).hexdigest()[:8] if os.path.isfile(path) else ""
  return _asset_hash[rel]
_ASSET_TAG = re.compile(r"<(?:script|link)\b[^>]*>", re.I)
_ASSET_URL = re.compile(r"""\b(?:src|href)\s*=\s*(["'])([^"']+)\1""", re.I)
def check_asset_urls(page_path, text):
  """Site-local .js and .css use ?v=<sha256 prefix>. Leaflet CDN links stay bare."""
  for tag in _ASSET_TAG.findall(text):
    for _quote, url in _ASSET_URL.findall(tag):
      if url.startswith(("http://", "https://", "//")):
        if "leaflet" in url and "?v=" in url.split("#", 1)[0]:
          bad.append((page_path, "cdn query", url))
        continue
      bare, _, query = url.partition("?")
      bare = bare.split("#", 1)[0]
      if not bare.startswith("/") or not bare.lower().endswith((".js", ".css")):
        continue
      digest = asset_hash(bare)
      if not digest or query != "v=" + digest:
        bad.append((page_path, "asset version", url, digest))
        return
for r,_,fs in os.walk(D):
  if draft_dir(r): continue
  for f in fs:
    if not f.endswith(".html"): continue
    p=os.path.join(r,f);t=open(p).read();n+=1
    check_asset_urls(p[len(D):] or "/", t)
    for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>',t,re.S): json.loads(m);ldn+=1
    for h in re.findall(r'href="(/[^"#?]*)',t):
      tgt=os.path.join(D,h.lstrip("/"));
      if not (os.path.isfile(tgt) or os.path.isfile(os.path.join(tgt,"index.html"))): bad.append((p[len(D):],h))
    if "<title>" not in t or not re.search(r"lang=[\"']en-AU", t): bad.append((p,"meta"))
    if re.search(r"Campground data dated \d{4}-\d{2}-\d{2}\b", t) or re.search(r"point dated \d{4}-\d{2}-\d{2}\b", t):
      bad.append((p[len(D):], "raw data date"))
    if re.search(r"Campground data dated \d{1,2} [A-Z][a-z]+ \d{4}", t): spoken_dates += 1
    if "paid daily digest" in t or "about $5 a month" in t: bad.append((p[len(D):], "paid digest line"))
if spoken_dates < 1: bad.append(("footer", "campground date not spoken"))
for f in ["sitemap.xml","robots.txt","llms.txt","status.json"]: assert os.path.isfile(os.path.join(D,f)),f
json.load(open(os.path.join(D,"status.json")))
sm=re.findall(r"<loc>https://campconditions.au(.*?)</loc>",_sitemap_all_text(D))
sm=[u for u in sm if not re.fullmatch(r"/sitemap-[a-z]+\.xml", u)]
for u in sm:
  rel = u.lstrip("/")
  if not (os.path.isfile(os.path.join(D, rel, "index.html")) or os.path.isfile(os.path.join(D, rel))): bad.append(("sitemap",u))
feed=json.load(open(os.path.join(D,"status.json")))
vic_feed=[c for c in feed["camps"] if "/vic/camp/" in c.get("url","")]
_STATUS_FROM = {"o": "open", "k": "check", "x": "closed"}
_STATE_FROM = {"v": ("vic", "Victoria"), "n": ("nsw", "New South Wales"), "q": ("qld", "Queensland"), "s": ("sa", "South Australia"), "t": ("tas", "Tasmania"), "u": ("nt", "Northern Territory"), "w": ("wa", "Western Australia")}
def expand_map_point(pt):
  if isinstance(pt, dict):
    return pt
  if not isinstance(pt, list) or len(pt) < 6:
    return pt
  st = pt[5] or ""
  slug_state, state_name = _STATE_FROM.get(st, ("", ""))
  slug = pt[4] or ""
  out = {
    "name": pt[0], "lat": pt[1], "lon": pt[2],
    "status": _STATUS_FROM.get(pt[3], pt[3]),
    "slug": slug,
    "url": f"/{slug_state}/camp/{slug}/" if slug_state and slug else "",
    "cat": pt[6] if len(pt) > 6 and pt[6] else "",
    "type": pt[7] if len(pt) > 7 and pt[7] else "",
    "cost": pt[8] if len(pt) > 8 and pt[8] else "",
  }
  if state_name:
    out["stateName"] = state_name
  if len(pt) > 9 and pt[9] in (0, 1):
    out["dogs"] = pt[9]
  if len(pt) > 10 and pt[10] in (0, 1):
    out["caravans"] = pt[10]
  if len(pt) > 11 and pt[11] in (0, 1):
    out["motorhomes"] = pt[11]
  if len(pt) > 12 and pt[12]:
    out["reg"] = pt[12]
  if len(pt) > 13 and pt[13]:
    out["note"] = pt[13]
  if len(pt) > 14 and pt[14]:
    out["park"] = pt[14]
  return out
def map_data(where, html, vic_only=True):
  m=re.search(r'<script type="application/json" id="camp-map-data"([^>]*)>(.*?)</script>', html, re.S)
  if not m:
    bad.append((where, "missing camp-map-data")); return []
  url_m = re.search(r'data-url="([^"]+)"', m.group(1))
  try:
    if url_m:
      rel = url_m.group(1).split("?", 1)[0].lstrip("/")
      data = json.load(open(os.path.join(D, rel), encoding="utf-8"))
    else:
      data = json.loads(m.group(2))
  except Exception as ex:
    bad.append((where, f"map json {ex}")); return []
  if not isinstance(data, list):
    bad.append((where, "map data not a list")); return []
  data = [expand_map_point(pt) for pt in data]
  for i, pt in enumerate(data):
    if not all(k in pt for k in ("name","lat","lon","status","url")):
      bad.append((where, f"map point {i} fields")); break
    if pt["status"] not in ("open","check","closed") or not isinstance(pt["lat"], (int, float)) or not isinstance(pt["lon"], (int, float)):
      bad.append((where, f"map point {i} values")); break
    if not os.path.isfile(os.path.join(D, pt["url"].lstrip("/"), "index.html")) or (vic_only and not str(pt["url"]).startswith("/vic/camp/")):
      bad.append((where, pt.get("url"))); break
    if pt.get("note") and (pt["status"] != "closed" or "outdated" not in pt["note"].lower()):
      bad.append((where, "outdated marker note")); break
  return data
def expect_map(where, html, cluster):
  if 'id="camp-map"' not in html or 'src="/map.js?v=' not in html:
    bad.append((where, "missing map"))
  if "leaflet/1.9.4/leaflet.min.js" not in html or "integrity=" not in html or "crossorigin=" not in html:
    bad.append((where, "leaflet sri"))
  clustered="leaflet.markercluster" in html
  if clustered != cluster: bad.append((where, "cluster" if cluster else "unexpected cluster"))
  return map_data(where, html)
mj=open(os.path.join(D,"map.js"), encoding="utf-8").read()
if "tile.openstreetmap.org" not in mj or "openstreetmap.org/copyright" not in mj: bad.append(("map.js","osm"))
for colour in ("#2e7d32","#e08a00","#b71c1c"):
  if colour not in mj: bad.append(("map.js", colour))
home=open(os.path.join(D,"index.html"), encoding="utf-8").read()
if 'action="/api/subscribe"' not in home or "nothing was sent" in home or 'id="newsletter"' not in home:
  bad.append(("/", "newsletter form"))
vic=open(os.path.join(D,"vic","index.html"), encoding="utf-8").read()
national = os.path.isfile(os.path.join(D, "nsw", "index.html"))
overview = vic if national else home
if national:
  if 'id="state-jump"' in home: bad.append(("/", "state jump cards"))
  if 'src="/map.js"' in home or 'src="/map.js?v=' in home or 'src="/map-home.js?v=' not in home or 'id="camp-map"' not in home: bad.append(("/", "national map"))
  if "leaflet.markercluster" not in home: bad.append(("/", "national cluster"))
  home_pts = expect_map("/vic/", overview, True)
  vic_pts = home_pts
else:
  home_pts, vic_pts=expect_map("/", home, True), expect_map("/vic/", vic, True)
if len(home_pts)!=len(vic_feed) or len(vic_pts)!=len(vic_feed): bad.append(("overview", "map count"))
if not home_pts or not home_pts[0].get("slug"): bad.append(("overview", "map slug"))
home_urls={p["url"] for p in home_pts}
if home_urls!={c["url"].replace("https://campconditions.au","") for c in vic_feed}: bad.append(("overview","map urls"))
by_point = {p["url"]: p for p in home_pts}
for p in home_pts:
  if p.get("cost") not in ("", "free", "paid") or p.get("type") not in ("", "Showground", "Council", "Rest area", "Parks Victoria"):
    bad.append((p["url"], "filter fields")); break
  if p.get("cat") == "Pub stay" and p.get("type"): bad.append((p["url"], "pub stay filtered")); break
  if p.get("cat") in ("Council park", "Council park (leased)") and p.get("type") != "Council": bad.append((p["url"], "council merge")); break
  if p.get("cat") in ("Park campground", "Paid – Parks Victoria (book ahead)") and p.get("type") != "Parks Victoria": bad.append((p["url"], "parks merge")); break
ah = by_point.get("/vic/camp/ah-youngs/")
if not ah or ah.get("cost") != "free" or ah.get("type") != "Parks Victoria": bad.append(("ah-youngs", "datavic free cost"))
bull = by_point.get("/vic/camp/bull-creek/")
if not bull or bull.get("cost") != "paid" or bull.get("type") != "Parks Victoria": bad.append(("bull-creek", "datavic paid cost"))
if sum(1 for p in home_pts if p.get("cost") == "free" and p.get("type") == "Parks Victoria") < 100: bad.append(("filters", "datavic free missing"))
if "sha384-uIZNAcoEHVWMk8LrCSX95DJk6FQzH6zG00LQC9BykRY1UKKpkDzDhbDLYQ1Ho3mI" not in overview or "crossorigin=" not in overview: bad.append(("sri", "markercluster css"))
if "sha384-uIZNAcoEHVWMk8LrCSX95DJk6FQzH6zG00LQC9BykRY1UKKpkDzDhbDLYQ1HoRdVx8nYU4LQ5eGzI" in overview: bad.append(("sri", "old markercluster css hash"))
by={}
for c in vic_feed: by.setdefault(c["region"], []).append(c)
for name in os.listdir(os.path.join(D,"vic")):
  page=os.path.join(D,"vic",name,"index.html")
  if name=="camp" or not os.path.isfile(page): continue
  region_html=open(page, encoding="utf-8").read()
  pts=expect_map(f"/vic/{name}/", region_html, True)
  if len(pts)!=len(by.get(name, [])): bad.append((f"/vic/{name}/", "region map count"))
  if 'name="states" value="vic" checked' not in region_html or 'name="states" value="nsw" checked' in region_html:
    bad.append((f"/vic/{name}/", "signup states"))
page_titles=[]
for slug in os.listdir(os.path.join(D,"vic","camp")):
  page=os.path.join(D,"vic","camp",slug,"index.html")
  if not os.path.isfile(page): continue
  html_page=open(page, encoding="utf-8").read(); pts=expect_map(f"/vic/camp/{slug}/", html_page, False)
  if len(pts)!=1 or pts[0]["url"]!=f"/vic/camp/{slug}/": bad.append((slug, "camp map"))
  elif f"destination={pts[0]['lat']},{pts[0]['lon']}" not in html_page or "Directions in Google Maps" not in html_page or "map-sm" not in html_page:
    bad.append((slug, "directions"))
  elif "Find nearby toilets" not in html_page or 'href="https://toiletmap.gov.au/"' not in html_page or 'target="_blank"' not in html_page.split("Find nearby toilets", 1)[0][-80:]:
    bad.append((slug, "toilets"))
  else:
    lat, lon = pts[0]["lat"], pts[0]["lon"]; pad = 0.2
    bbox = f"https://emergency.vic.gov.au/respond/?bbox={lon-pad:.5f},{lat-pad:.5f},{lon+pad:.5f},{lat+pad:.5f}"
    if "Check VicEmergency for warnings near this camp" not in html_page or bbox not in html_page:
      bad.append((slug, "vicemergency link"))
    if "1800 226 226" not in html_page or ">000<" not in html_page:
      bad.append((slug, "emergency hotline"))
    if 'class="digest-cta" href="/#newsletter" aria-label="Free weekly newsletter"' not in html_page:
      bad.append((slug, "newsletter button"))
    if 'name="states" value="vic" checked' not in html_page or 'name="states" value="nsw" checked' in html_page:
      bad.append((slug, "signup states"))
    if 'href="https://traffic.transport.vic.gov.au/"' not in html_page or "Check road closures" not in html_page or html_page.find("Find nearby toilets") > html_page.find("Check road closures"):
      bad.append((slug, "road closures"))
    if "traffic.vicroads.vic.gov.au" in html_page or "https://traffic.transport.vic.gov.au/?" in html_page:
      bad.append((slug, "invented vicroads url"))
    if "Also check" not in html_page or "Parks Victoria alerts" not in html_page or "for park camps" not in html_page or 'href="https://www.parks.vic.gov.au/coc-listing"' not in html_page:
      bad.append((slug, "parks alerts"))
  title_m = re.search(r"<title>(.*?)</title>", html_page)
  h1_m = re.search(r"<h1>(.*?)</h1>", html_page)
  _title = html.unescape(title_m.group(1)) if title_m else ""
  _h1 = html.unescape(h1_m.group(1)) if h1_m else ""
  _name_part = _title
  if _name_part.endswith(" | CampConditions.au"):
    _name_part = _name_part[: -len(" | CampConditions.au")]
  _name_part = re.sub(r", near .+$", "", _name_part)
  _name_part = re.sub(r", [^,]+$", "", _name_part).strip()
  def _title_words(value):
    return re.findall(r"[A-Za-z0-9']+", value or "")
  if not title_m or not h1_m or _h1 not in _title: bad.append((slug, "title"))
  else: page_titles.append(_title)
dup_titles = [t for t in set(page_titles) if page_titles.count(t) > 1]
if dup_titles: bad.append(("duplicate titles", dup_titles[:3]))
def named(name): return [c for c in feed["camps"] if c.get("name") == name]
_cherry = named("1 Wild Cherry Camp")
if not _cherry or named("Wild Cherry Camp") or _cherry[0]["slug"] != "1-wild-cherry-camp":
    bad.append(("rename", "wild cherry"))
if not named("6 Mile Flat") or not any(c["name"].startswith("82 Bend Camping Area") for c in feed["camps"]):
    bad.append(("rename", "kept unit name"))
if not named("7 Oaks") or named("7 Oaks")[0]["slug"] != "7-oaks":
    bad.append(("rename", "7 oaks"))
if not named("3 Wishes Farm") or named("3 Wishes Farm")[0]["slug"] != "3-wishes-farm":
    bad.append(("rename", "3 wishes farm"))
# Recorded leading numbers stay in the H1, title, and (where present) the
# summary. The slug and URL stay on the original numbered path.
_recorded_names = (
    (os.path.join(D, "vic", "camp", "1-wild-cherry-camp", "index.html"), "1 Wild Cherry Camp"),
    (os.path.join(D, "vic", "camp", "10-breakfast-creek-camp", "index.html"), "10 Breakfast Creek Camp"),
    (os.path.join(D, "nsw", "camp", "7-oaks", "index.html"), "7 Oaks"),
    (os.path.join(D, "nsw", "camp", "3-wishes-farm", "index.html"), "3 Wishes Farm"),
    (os.path.join(D, "nsw", "camp", "150-meridian-rest-area", "index.html"), "150 Meridian Rest Area"),
    (os.path.join(D, "qld", "camp", "1770-eco-camp", "index.html"), "1770 Eco Camp"),
    (os.path.join(D, "qld", "camp", "1770-travellers-rest-camping", "index.html"), "1770 Travellers Rest Camping"),
)
for _path, _name in _recorded_names:
    if not os.path.isfile(_path):
        bad.append((_name, "missing page"))
        continue
    _html = open(_path, encoding="utf-8").read()
    if f"<h1>{_name}</h1>" not in _html or f"<title>{_name}" not in _html:
        bad.append((_name, "kept recorded name"))
    _ld_names = re.findall(r'"name": "([^"]+)"', _html)
    if not any(
        html.unescape(n) == _name
        or html.unescape(n).startswith(_name + ",")
        or html.unescape(n).startswith(_name + " ")
        for n in _ld_names
    ):
        bad.append((_name, "json-ld name"))
    _sum = re.search(r'<p class="fact-summary">(.*?)</p>', _html, re.S)
    if _sum:
        _plain = html.unescape(re.sub(r"<[^>]+>", " ", _sum.group(1)))
        if _name not in _plain:
            bad.append((_name, "summary name"))
for shore in named("Foreshore Reserve"):
  shore_html = open(os.path.join(D, "vic", "camp", shore["slug"], "index.html"), encoding="utf-8").read()
  if "<h1>Foreshore Reserve, near " not in shore_html: bad.append((shore["slug"], "near town"))
thin = open(os.path.join(D, "vic", "camp", "langfords-west-campground", "index.html"), encoding="utf-8").read()
if "Other facilities not yet confirmed. Know this spot?" not in thin or 'href="/report/?camp=langfords-west-campground&name=' not in thin or "Dogs: Unknown" in thin or "Showers: Unknown" in thin: bad.append(("langfords-west-campground", "thin facilities"))
kurra = open(os.path.join(D, "vic", "camp", "mount-lawson-state-park-the-kurrajongs", "index.html"), encoding="utf-8").read()
if ("Other facilities not yet confirmed. Know this spot?" not in kurra or 'href="/report/?camp=mount-lawson-state-park-the-kurrajongs&name=' not in kurra
    or "Dump point: Unknown" in kurra or "Motorhomes: Unknown" in kurra or "Dogs: No" not in kurra or "Tents: Yes" not in kurra):
  bad.append(("mount-lawson-state-park-the-kurrajongs", "known-only facilities"))
banned = ("emergency.vic.gov.au/public", "osom", "emv.vic.gov.au", "nearby_emergency", "fire_danger", "fire danger", "CC BY 3.0", "Emergency data last received", "Current VicEmergency warnings", "within 25 km")
for r, _, fs in os.walk(D):
  if draft_dir(r): continue
  for f in fs:
    if not f.endswith((".html", ".json", ".txt", ".js")): continue
    blob = open(os.path.join(r, f), encoding="utf-8").read().lower()
    for needle in banned:
      # "osom" is the VicEmergency feed name. A word match keeps camp names such as Possum.
      if needle == "osom":
        if re.search(r"\bosom\b", blob): bad.append((os.path.join(r, f)[len(D):], needle))
      elif needle.lower() in blob:
        # One official camping rule mentions fire-danger days. That is not a VicEmergency feed.
        rel = os.path.join(r, f)
        # Victoria camp rules may mention fire-danger days. NSW pages quote the RFS district rating; QLD pages quote the BoM one.
        shared_ok = national and (os.path.dirname(rel) == D and f in ("index.html", "status.json", "llms.txt", "404.html") or any(bit in rel for bit in (f"{os.sep}about{os.sep}", f"{os.sep}privacy{os.sep}", f"{os.sep}terms{os.sep}", f"{os.sep}report{os.sep}", f"{os.sep}unsubscribe{os.sep}", f"{os.sep}summer{os.sep}", f"{os.sep}fire-season{os.sep}")))
        # CFA district ratings are an official feed. The old ban was the VicEmergency warning text.
        cfa_ok = needle == "fire danger" and ("cfa.vic.gov.au" in blob or "country fire authority" in blob)
        # Shared cached JS files (SEO quick win) carry the attribution text of the pages that load them.
        shared_file_ok = needle == "fire danger" and os.path.dirname(rel) == D and f.startswith("shared-") and f.endswith(".js")
        if shared_file_ok:
          continue
        if needle == "fire danger" and (f"{os.sep}vic{os.sep}camp{os.sep}" in rel or f"{os.sep}nsw{os.sep}" in rel or f"{os.sep}qld{os.sep}" in rel or f"{os.sep}sa{os.sep}" in rel or f"{os.sep}tas{os.sep}" in rel or f"{os.sep}nt{os.sep}" in rel or f"{os.sep}wa{os.sep}" in rel or f == "parksvic-flags.json" or shared_ok or cfa_ok):
          continue
        # Parks SA and theLIST credits use CC BY 3.0 AU. That credit also appears on shared pages.
        if needle == "CC BY 3.0" and "cc by 3.0 au" in blob and ("parks.sa.gov.au" in blob or "state of tasmania" in blob):
          continue
        bad.append((os.path.join(r, f)[len(D):], needle))
for key in ("nearby_emergency", "fire_danger_ratings", "emergency_data_last_received"):
  if key in feed: bad.append(("status.json", key))
if any("nearby_emergency" in c for c in feed["camps"]): bad.append(("status.json", "camp nearby_emergency"))
if "emv.vic.gov.au" in json.dumps(feed).lower() or "osom" in json.dumps(feed).lower(): bad.append(("status.json", "vicemergency data"))
ext_a = re.compile(r'<a\b[^>]*\bhref="https?://[^"]*"[^>]*>')
for r, _, fs in os.walk(D):
  if draft_dir(r): continue
  for f in fs:
    if not f.endswith(".html"): continue
    p = os.path.join(r, f)
    for tag in ext_a.findall(open(p, encoding="utf-8").read()):
      if 'target="_blank"' not in tag or 'rel="noopener noreferrer"' not in tag:
        bad.append((p[len(D):], "external tab"))
        break
if 'rel="noopener noreferrer"' not in mj: bad.append(("map.js", "osm link"))
notice = "We'll only use your email to send the CampConditions digest. We never sell or share it."
if notice not in home or '<a href="/unsubscribe/">Unsubscribe any time</a>' not in home:
  bad.append(("/", "privacy notice"))
for bit in ('for="digest-email"', "Your email", 'id="digest-note"', 'class="notice"', "scrollIntoView", "note.focus()", "el.disabled = true", "min-height:48px", "notice.ok", "notice.err"):
  if bit not in home: bad.append(("/", "signup " + bit))
if '<a href="/privacy/">Unsubscribe any time</a>' in home: bad.append(("/", "unsubscribe still points at privacy"))
if "/privacy/" not in sm: bad.append(("sitemap", "privacy"))
# /unsubscribe/ and /llms.txt are utility URLs and stay out of the sitemap (SEO quick win).
if "/unsubscribe/" in sm or "/llms.txt" in sm: bad.append(("sitemap", "unsubscribe or llms.txt listed"))
unsub_path = os.path.join(D, "unsubscribe", "index.html")
if not os.path.isfile(unsub_path):
  bad.append(("/unsubscribe/", "missing"))
else:
  unsub = open(unsub_path, encoding="utf-8").read()
  for bit in ("one-click unsubscribe link", 'for="unsub-email"', "Your email", 'action="/api/unsubscribe-request"', "Email me an unsubscribe link", "scrollIntoView", "min-height:48px", 'href="/privacy/"'):
    if bit not in unsub: bad.append(("/unsubscribe/", bit))
  if '<meta name="robots" content="noindex,follow">' not in unsub: bad.append(("/unsubscribe/", "noindex"))
  if "color:#0000ee" in unsub.lower() or "color:blue" in unsub.lower(): bad.append(("/unsubscribe/", "default blue"))
# Trip Check switch (config/trip-check.json). Shelved: the page, its sitemap entry and its
# back-link name are gone, /trip-check/ redirects to /, and no page links to it.
try:
  TRIP_CHECK_ON = json.load(open(os.path.join(os.path.dirname(D), "config", "trip-check.json"), encoding="utf-8")).get("enabled") is True
except (OSError, ValueError):
  TRIP_CHECK_ON = False
if TRIP_CHECK_ON:
  trip_path = os.path.join(D, "trip-check", "index.html")
  if not os.path.isfile(trip_path):
    bad.append(("/trip-check/", "missing"))
  else:
    trip = open(trip_path, encoding="utf-8").read()
    trip_main = trip.split("<main>", 1)[-1].split("</main>", 1)[0]
    for bit in (
      "<h1>Trip Check waitlist</h1>",
      "Trip Check is a planned add-on for CampConditions.au. You would enter the camps or towns you plan to stay at, and the dates, and we would check each night against the same closure data we already publish. You would get a printable trip pack, and an email if a camp on your dates changes status before or during the trip. You can edit the trip with a private link if your dates or stops change.",
      "This page is a waitlist only. Nobody is charged, and joining does not create a booking or a subscription.",
      "The weekly digest stays free.",
      "Trip Check would cover camps in Victoria, New South Wales, Queensland, South Australia, Tasmania, Western Australia and the Northern Territory.",
      "Planned prices (these are planned, not a charge):",
      "Single trip: A$4.99 per trip",
      "Season pass: A$24.99 a year",
      "Founding offer for everyone on this waitlist and current digest subscribers: A$14.99 for the first year",
      "Which states are you interested in?",
      "(interest only, this does not sign you up to the digest)",
      "> VIC<", "> NSW<", "> QLD<", "> SA<", "> TAS<", "> WA<", "> NT<",
      "I understand this is a waitlist, not a purchase. CampConditions.au can email me at this address about Trip Check. I can ask to be removed at any time.",
      ">Join the waitlist<",
      'action="/api/trip-check-waitlist"',
      'name="email"', 'name="first_name"', 'name="company"', 'name="consent"', 'name="states"',
      'value="vic"', 'value="nsw"', 'value="qld"', 'value="sa"', 'value="tas"', 'value="wa"', 'value="nt"',
      'for="trip-email"', ">Email<", ">First name<",
    ):
      if bit not in trip:
        bad.append(("/trip-check/", bit))
    if "<title>Trip Check waitlist | CampConditions.au</title>" not in trip: bad.append(("/trip-check/", "title"))
    if '"@type": "WebPage"' not in trip or '"name": "Trip Check waitlist"' not in trip or '"url": "https://campconditions.au/trip-check/"' not in trip:
      bad.append(("/trip-check/", "webpage json-ld"))
    if 'action="/api/subscribe"' in trip_main or "stripe" in trip_main.lower() or 'name="card"' in trip_main: bad.append(("/trip-check/", "payment or digest form"))
    if 'href="/privacy/"' not in trip: bad.append(("/trip-check/", "privacy link"))
    for r, _, fs in os.walk(D):
      if draft_dir(r): continue
      for f in fs:
        if not f.endswith(".html"): continue
        p = os.path.join(r, f)
        if os.path.abspath(p) == os.path.abspath(trip_path): continue
        if "/trip-check" in open(p, encoding="utf-8").read():
          bad.append((p[len(D):] or "/", "links to trip-check"))
          break
    if "<loc>https://campconditions.au/trip-check/</loc>" not in _sitemap_all_text(D):
      bad.append(("sitemap.xml", "missing trip-check"))
    if "/trip-check" in open(os.path.join(D, "llms.txt"), encoding="utf-8").read():
      bad.append(("llms.txt", "trip-check"))
else:
  if os.path.exists(os.path.join(D, "trip-check")):
    bad.append(("/trip-check/", "published while Trip Check is shelved"))
  for r, _, fs in os.walk(D):
    if draft_dir(r): continue
    for f in fs:
      if not f.endswith((".html", ".txt", ".xml", ".json", ".js")): continue
      p = os.path.join(r, f)
      rel = p[len(D):] or "/"
      if rel == "/privacy/index.html": continue  # privacy wording about waitlist data stays
      t = open(p, encoding="utf-8", errors="replace").read()
      if re.search(r"trip[ -]?check", t, re.I):
        bad.append((rel, "mentions trip-check while shelved"))
  _redir = open(os.path.join(D, "_redirects"), encoding="utf-8").read().splitlines()
  for _rule in ("/trip-check / 302", "/trip-check/ / 302"):
    if _rule not in _redir: bad.append(("_redirects", "missing " + _rule))
  if "/trip-check/" in json.load(open(os.path.join(D, "back-names.json"), encoding="utf-8")):
    bad.append(("back-names.json", "trip-check while shelved"))

# The site no longer promises "the rest of Australia coming soon".
for r, _, fs in os.walk(D):
  if draft_dir(r): continue
  for f in fs:
    if not f.endswith((".html", ".txt", ".json", ".xml", ".js", ".css")): continue
    pth = os.path.join(r, f)
    if "with the rest of Australia coming soon" in open(pth, encoding="utf-8").read():
      bad.append((pth[len(D):] or "/", "coming soon phrase"))
_qld_priv = os.path.isdir(os.path.join(D, "qld"))
# Privacy names every state with an open digest. SA and TAS switch on together (release.signup in config/states).
_cfg_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "states")
def _signup_flag(slug):
  return json.load(open(os.path.join(_cfg_dir, slug + ".json"), encoding="utf-8")).get("release", {}).get("signup") is True
_five_priv = all(_signup_flag(_s) for _s in ("sa", "tas"))
_wa_priv = _signup_flag("wa")
_nt_priv = _signup_flag("nt")
if _five_priv and _wa_priv and _nt_priv:
  _priv_date = "Last updated 2 December 2026"
  _priv_states = "Victoria, New South Wales, Northern Territory, Queensland, South Australia, Tasmania and Western Australia"
elif _five_priv and _wa_priv:
  _priv_date = "Last updated 1 December 2026"
  _priv_states = "Victoria, New South Wales, Queensland, South Australia, Tasmania and Western Australia"
elif _five_priv:
  _priv_date = "Last updated 27 November 2026"
  _priv_states = "Victoria, New South Wales, Queensland, South Australia and Tasmania"
else:
  _priv_date = "Last updated 27 November 2026"
  _priv_states = "Victoria, New South Wales and Queensland" if _qld_priv else "Victoria and New South Wales"
priv_path = os.path.join(D, "privacy", "index.html")
if not os.path.isfile(priv_path):
  bad.append(("/privacy/", "missing"))
else:
  priv = open(priv_path, encoding="utf-8").read()
  for bit in (_priv_date, "campconditions@outlook.com", _priv_states, "Camp Conditions (ABN 35 589 319 392), a registered business name", "We publish a free weekly digest", "email address", "date and time", "tracking cookies", "Cloudflare", "IP address", "Resend", "outside Australia", "double opt-in", "unsubscribe link", "within 30 days", "OAIC", "don't sell, rent or swap", "Changes to this policy",
              "Trip Check waitlist", "first name", "camper report", "Stripe", "never your full card number", "last four digits", "don't track opens or clicks",
              "sent from Japan", "stored in the United States", "keyed hash", "6 years after the last email", "backup copies of the list",
              "date and time you confirmed", "12 months"):
    if bit not in priv: bad.append(("/privacy/", bit))
  for gone in ("date and time of your sign-up", "form you used", "version of the wording", "anonymous", "de-identified"):
    if gone in priv: bad.append(("/privacy/", "must not claim: " + gone))
for r, _, fs in os.walk(D):
  if draft_dir(r): continue
  for f in fs:
    if not f.endswith(".html"): continue
    p = os.path.join(r, f)
    blob = open(p, encoding="utf-8").read()
    if 'href="/privacy/"' not in blob and "href='/privacy/'" not in blob:
      bad.append((p[len(D):] or "/", "privacy link"))
root = os.path.dirname(D)
dsrc = open(os.path.join(root, "scripts", "digest.py"), encoding="utf-8").read()
for bit in ("api.resend.com", "smtplib", "sendmail", "urllib", "requests"):
  if bit in dsrc: bad.append(("digest.py", "must only write drafts, found " + bit))
wf = open(os.path.join(root, ".github", "workflows", "build-deploy.yml"), encoding="utf-8").read()
for bit in ("api.resend.com", "digest.py", "scripts/digest"):
  if bit in wf: bad.append(("build-deploy.yml", "scheduled deploy must not send the digest: " + bit))
draft = tempfile.mkdtemp(prefix="campconditions-digest-")
digest = subprocess.run([sys.executable, os.path.join(root, "scripts", "digest.py"), "--out", draft], cwd=root, capture_output=True, text=True)
if digest.returncode != 0:
  bad.append(("digest", (digest.stderr or digest.stdout)[-240:]))
else:
  for name in ("digest.html", "digest.txt"):
    blob = open(os.path.join(draft, name), encoding="utf-8").read()
    for bit in ("CampConditions.au", "https://campconditions.au/privacy/", "{{{RESEND_UNSUBSCRIBE_URL}}}", "Unsubscribe from this digest", "Sent by Camp Conditions (ABN 35 589 319 392), the registered business behind CampConditions.au."):
      if bit not in blob: bad.append((name, bit))
    if "https://campconditions.au/unsubscribe/" in blob or "https://campconditions.au/api/unsubscribe?e={{{EMAIL}}}" in blob:
      bad.append((name, "form unsubscribe link"))
  if 'src="https://campconditions.au/assets/brand/logo-160.png"' not in open(os.path.join(draft, "digest.html"), encoding="utf-8").read():
    bad.append(("digest.html", "logo"))
  meta = json.load(open(os.path.join(draft, "meta.json"), encoding="utf-8"))
  headers = meta.get("headers") or {}
  # Resend Broadcasts attach List-Unsubscribe itself. Do not put a form URL or merge tag in headers.
  if "campconditions.au/unsubscribe" in json.dumps(headers):
    bad.append(("digest meta", "form unsubscribe header"))
  tip_html = open(os.path.join(draft, "digest.html"), encoding="utf-8").read()
  tip_txt = open(os.path.join(draft, "digest.txt"), encoding="utf-8").read()
  tip_phrase = "If they’re useful and you want to chip in, a one-off tip helps with the running costs — coffee money is plenty."
  for label, blob in (("digest.html", tip_html), ("digest.txt", tip_txt)):
    if tip_phrase not in blob: bad.append((label, "tip block"))
    if "No pressure either way." not in blob: bad.append((label, "tip close"))
    if "As a thank-you, supporters get the Supporter Pack" not in blob: bad.append((label, "gift line"))
    if blob.count(tip_phrase) != 1: bad.append((label, "tip once"))
    report_at = blob.find("Been somewhere lately?")
    tip_at = blob.find(tip_phrase)
    foot_at = blob.find("Not an official warning service")
    if not (0 <= report_at < tip_at < foot_at): bad.append((label, "tip placement"))
  tip_presentation("digest", tip_html, tip_txt, bad)
  # "Tell a mate" share email names all seven states (Nev approved, 10 Dec 2026).
  _share_new = "across Victoria, NSW, Queensland, SA, Tasmania, WA and NT, plus an optional weekly email."
  _share_hrefs = re.findall(r'href="(mailto:\?subject=[^"]*)"', tip_html)
  if not _share_hrefs or any(_share_new not in urllib.parse.unquote(html.unescape(_h)) for _h in _share_hrefs):
    bad.append(("digest.html", "tell a mate share email missing seven-state wording"))
  if "coming soon" in urllib.parse.unquote(html.unescape(" ".join(_share_hrefs))).lower():
    bad.append(("digest.html", "tell a mate share email still says coming soon"))
  if _share_new not in tip_txt or "?subject=" in tip_txt or "%20" in tip_txt:
    bad.append(("digest.txt", "tell a mate plain-text share line not readable"))
confirm = subprocess.run(["node", os.path.join(root, "scripts", "test_confirm_email.mjs")], cwd=root, capture_output=True, text=True)
if confirm.returncode != 0:
  bad.append(("confirm email", (confirm.stderr or confirm.stdout)[-240:]))
subscribe_retry = subprocess.run(["node", "--input-type=module", "-e", """
import { onRequestPost, isDuplicateSend, confirmIdempotencyKey, confirmSendBucket, CONFIRM_RESEND_MS } from "./functions/api/subscribe.js";
if (CONFIRM_RESEND_MS !== 10 * 60 * 1000) { console.error("window"); process.exit(1); }
const t0 = confirmSendBucket(1700000000000) * CONFIRM_RESEND_MS;
const k1 = confirmIdempotencyKey("Reader@example.com", t0);
const k2 = confirmIdempotencyKey("reader@example.com", t0 + CONFIRM_RESEND_MS - 1);
const k3 = confirmIdempotencyKey("reader@example.com", t0 + CONFIRM_RESEND_MS);
if (k1 !== "confirm/reader@example.com/" + confirmSendBucket(t0)) { console.error("key shape"); process.exit(1); }
if (k1 !== k2) { console.error("same bucket must share a key"); process.exit(1); }
if (k1 === k3) { console.error("next bucket must get a new key"); process.exit(1); }
const env = { RESEND_API_KEY: "test", CONFIRM_SECRET: "secret-secret-secret", FROM_EMAIL: "CampConditions.au <digest@mail.campconditions.au>", SITE_URL: "https://campconditions.au", RESEND_SEGMENT_ID: "seg", SIGNUP_OPEN_WA: "1", RESEND_TOPIC_WA_ID: "wa-topic" };
const post = () => onRequestPost({ request: new Request("https://campconditions.au/api/subscribe", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ email: "reader@example.com", states: ["wa"], choose_states: "1" }) }), env });
const keys = [];
const reply = (status, body) => { globalThis.fetch = async (_url, init) => { keys.push(init.headers["idempotency-key"]); return new Response(JSON.stringify(body), { status }); }; };
reply(200, { id: "e1" });
let r = await post();
if (r.status !== 200 || !(await r.text()).includes("Check your email")) { console.error("first send"); process.exit(1); }
if (keys[0] !== confirmIdempotencyKey("reader@example.com")) { console.error("handler key"); process.exit(1); }
reply(409, { name: "invalid_idempotent_request" });
r = await post();
if (r.status !== 200 || !(await r.text()).includes("Check your email")) { console.error("repeat send must not be an error"); process.exit(1); }
reply(409, { name: "concurrent_idempotent_requests" });
r = await post();
if (r.status !== 200) { console.error("concurrent send"); process.exit(1); }
reply(500, { name: "application_error" });
r = await post();
if (r.status !== 502) { console.error("real failure must stay 502"); process.exit(1); }
reply(409, { name: "something_else" });
r = await post();
if (r.status !== 502) { console.error("other 409 must stay 502"); process.exit(1); }
if (isDuplicateSend(500, { name: "invalid_idempotent_request" })) process.exit(1);
"""], cwd=root, capture_output=True, text=True)
if subscribe_retry.returncode != 0:
  bad.append(("subscribe repeat send", (subscribe_retry.stderr or subscribe_retry.stdout)[-240:]))
confirm_api = subprocess.run(["node", "--input-type=module", "-e", """
import { readFileSync } from "node:fs";
import { confirmSubscription, failureMessage, segmentPath } from "./functions/api/confirm.js";
const segment = "b9096e2d-485b-487e-90db-467e44eaf6cc";
const email = "reader@example.com";
const env = { RESEND_API_KEY: "test", RESEND_SEGMENT_ID: segment };
if (segmentPath(email, segment) !== "/contacts/reader%40example.com/segments/" + segment) {
  console.error("segment path"); process.exit(1);
}
const calls = [];
const mock = async (url, init) => {
  calls.push({ url, method: init.method, body: init.body });
  if (url.endsWith("/contacts")) return new Response(JSON.stringify({ id: "c1" }), { status: 201 });
  if (url.endsWith("/segments/" + segment)) return new Response(JSON.stringify({ id: segment }), { status: 200 });
  if (url.endsWith("/topics") && init.method === "PATCH") return new Response(JSON.stringify({ id: "c1" }), { status: 200 });
  return new Response("no", { status: 500 });
};
const ok = await confirmSubscription(env, email, mock);
if (!ok.ok || calls.length !== 3 || calls[0].method !== "POST" || !calls[0].body.includes('"unsubscribed":false')) process.exit(1);
const segCall = calls.find((call) => String(call.url).endsWith(segmentPath(email, segment)));
if (!segCall || segCall.method !== "POST" || segCall.body !== undefined) process.exit(1);
const topicCall = calls.find((call) => String(call.url).endsWith("/contacts/reader%40example.com/topics"));
if (!topicCall || topicCall.method !== "PATCH" || topicCall.body !== JSON.stringify([{ id: "7911f74b-59eb-4c9c-ba63-e6c8f344d6f7", subscription: "opt_in" }])) { console.error("confirm must opt in to the vic topic (bare array)"); process.exit(1); }
calls.length = 0;
const again = async (url) => {
  calls.push(url);
  return new Response(JSON.stringify({ name: "already_exists" }), { status: 409 });
};
const dup = await confirmSubscription(env, email, again);
if (!dup.ok || calls.length !== 3) process.exit(1);
const restricted = { ok: false, status: 401, data: { name: "restricted_api_key", message: "This API key is restricted to only send emails." } };
const msg = failureMessage(restricted);
if (!msg.includes("can send mail but cannot save contacts") || msg.includes("502")) process.exit(1);
const src = readFileSync("./functions/api/confirm.js", "utf8");
if (src.includes(", 502)") || src.includes("status: 502")) { console.error("still returns 502"); process.exit(1); }
const envWithSecret = { ...env, CONFIRM_SECRET: "test-secret", FROM_EMAIL: "CampConditions.au <digest@mail.campconditions.au>", SITE_URL: "https://campconditions.au" };
const calls2 = [];
const mock2 = async (url, init) => {
  calls2.push({ url, method: init.method, body: init.body });
  if (url.endsWith("/contacts") && init.method === "POST") return new Response(JSON.stringify({ id: "c1" }), { status: 201 });
  if (url.endsWith("/segments/" + segment)) return new Response(JSON.stringify({ id: segment }), { status: 200 });
  if (url.endsWith("/topics") && init.method === "PATCH") return new Response(JSON.stringify({ id: "c1" }), { status: 200 });
  return new Response("no", { status: 500 });
};
const created = await confirmSubscription(envWithSecret, email, mock2);
const createBody = String((calls2.find((c) => c.method === "POST" && String(c.url).endsWith("/contacts")) || {}).body || "");
if (!created.ok || createBody.includes("unsubscribe_token") || createBody.includes('"properties"')) process.exit(1);
import { makeToken, readToken } from "./functions/_lib/token.js";
const oldToken = await makeToken(email, "test-secret");
const oldRead = await readToken(oldToken, "test-secret");
if (!oldRead || oldRead.email !== email || oldRead.explicit || oldRead.states.join(",") !== "vic") process.exit(1);
const nswToken = await makeToken(email, "test-secret", 60 * 60 * 48, ["nsw"]);
const nswRead = await readToken(nswToken, "test-secret");
if (!nswRead || !nswRead.explicit || nswRead.states.join(",") !== "nsw") process.exit(1);
const callsNsw = [];
const mockNsw = async (url, init) => {
  callsNsw.push({ url, method: init.method, body: init.body });
  return new Response(JSON.stringify({ id: "c1" }), { status: 201 });
};
const nswOnly = await confirmSubscription({ ...envWithSecret, RESEND_SEGMENT_NSW_ID: "nsw-segment" }, email, mockNsw, ["nsw"], true);
if (!nswOnly.ok) process.exit(1);
if (callsNsw.some((call) => String(call.url).includes(segment))) process.exit(1);
if (!callsNsw.some((call) => String(call.url).endsWith("/segments/nsw-segment") && call.method === "POST" && call.body === undefined)) process.exit(1);
if (!callsNsw.some((call) => call.method === "PATCH" && call.body && call.body.includes('"states":"nsw"'))) process.exit(1);
if (!callsNsw.some((call) => call.method === "PATCH" && String(call.url).endsWith("/topics") && call.body === JSON.stringify([{ id: "166c5fbd-9691-4dbc-9b62-b6c600b0e076", subscription: "opt_in" }]))) { console.error("nsw confirm must opt in to the nsw topic only"); process.exit(1); }
const callsLost = [];
const mockLost = async (url, init) => {
  callsLost.push({ url, method: init.method, body: init.body });
  if (url.endsWith("/contacts") && init.method === "POST") return new Response(JSON.stringify({ id: "c1" }), { status: 201 });
  if (init.method === "PATCH" && url.endsWith("/topics")) return new Response(JSON.stringify({ id: "c1" }), { status: 200 });
  if (init.method === "PATCH") return new Response(JSON.stringify({ name: "validation_error" }), { status: 422 });
  if (url.endsWith("/segments/" + segment)) return new Response(JSON.stringify({ id: segment }), { status: 200 });
  return new Response("no", { status: 500 });
};
const kept = await confirmSubscription(envWithSecret, email, mockLost, ["vic"], true);
if (!kept.ok || !callsLost.some((call) => String(call.url).endsWith("/segments/" + segment))) process.exit(1);
import { QLD_SEGMENT_ID, ALL_SEGMENT_FALLBACK } from "./functions/api/confirm.js";
import { chosenStates, statePhrase } from "./functions/_lib/token.js";
if (chosenStates(["qld", "vic", "bogus"]).join(",") !== "vic,qld" || statePhrase(["vic", "nsw", "qld"]) !== "Victoria, New South Wales and Queensland") process.exit(1);
const qldRead = await readToken(await makeToken(email, "test-secret", 60 * 60 * 48, ["qld"]), "test-secret");
if (!qldRead || qldRead.states.join(",") !== "qld") process.exit(1);
const callsQld = [];
const mockQld = async (url, init) => { callsQld.push({ url, method: init.method, body: init.body }); return new Response(JSON.stringify({ id: "c1" }), { status: 201 }); };
const qldOnly = await confirmSubscription({ ...envWithSecret, RESEND_SEGMENT_NSW_ID: "nsw-segment" }, email, mockQld, ["qld"], true);
if (!qldOnly.ok || callsQld.some((call) => String(call.url).includes(segment) || String(call.url).includes("nsw-segment"))) process.exit(2);
if (callsQld.some((call) => String(call.url).includes(QLD_SEGMENT_ID))) process.exit(3);
if (!callsQld.some((call) => String(call.url).endsWith("/segments/" + ALL_SEGMENT_FALLBACK) && call.method === "POST" && call.body === undefined)) process.exit(3);
const qldTopic = callsQld.find((call) => call.method === "PATCH" && String(call.url).endsWith("/topics"));
if (!qldTopic || qldTopic.body !== JSON.stringify([{ id: "268e2f38-88e7-4d84-8e35-b6a05823100c", subscription: "opt_in" }])) process.exit(3);
const callsQldEnv = [];
await confirmSubscription({ ...envWithSecret, RESEND_SEGMENT_QLD_ID: "qld-override" }, email, async (url, init) => { callsQldEnv.push(url); return new Response("{}", { status: 201 }); }, ["vic", "qld"], true);
if (!callsQldEnv.some((u) => u.endsWith("/segments/qld-override")) || !callsQldEnv.some((u) => u.endsWith("/segments/" + segment))) process.exit(4);
const callsMerge = [];
const mockMerge = async (url, init) => {
  callsMerge.push({ url, method: init.method, body: init.body });
  if (url.endsWith("/contacts") && init.method === "POST") return new Response(JSON.stringify({ name: "already_exists" }), { status: 409 });
  if (init.method === "GET") return new Response(JSON.stringify({ email, properties: { states: "vic,nsw" } }), { status: 200 });
  return new Response("{}", { status: 200 });
};
const merged = await confirmSubscription(envWithSecret, email, mockMerge, ["qld"], true);
if (!merged.ok || !callsMerge.some((c) => c.method === "PATCH" && c.body && c.body.includes('"states":"vic,nsw,qld"'))) process.exit(5);
if (callsMerge.some((c) => String(c.url).endsWith("/segments/" + segment))) process.exit(6);
const callsNew = [];
await confirmSubscription(envWithSecret, email, async (url, init) => { callsNew.push({ url, method: init.method, body: init.body }); return new Response(JSON.stringify({ id: "c1" }), { status: 201 }); }, ["qld"], true);
// POST /contacts is an upsert, so even a new contact is read before states is written. No create body carries states.
if (!callsNew.some((c) => c.method === "PATCH" && c.body && c.body.includes('"states":"qld"')) || callsNew.some((c) => c.method === "POST" && String(c.url).endsWith("/contacts") && String(c.body || "").includes("states"))) process.exit(7);
const callsLookupFail = [];
const lookupFail = await confirmSubscription(envWithSecret, email, async (url, init) => { callsLookupFail.push({ url, method: init.method, body: init.body }); if (url.endsWith("/contacts") && init.method === "POST") return new Response("{}", { status: 409 }); if (init.method === "GET") return new Response("no", { status: 500 }); return new Response("{}", { status: 200 }); }, ["qld"], true);
// A failed lookup must not overwrite the stored states with only the new choice (6 Dec 2026 fix).
// The signup still confirms and the contact is still opted in to the new topic.
if (!lookupFail.ok || callsLookupFail.some((c) => c.method === "PATCH" && c.body && c.body.includes('"states"'))) process.exit(8);
if (!callsLookupFail.some((c) => c.method === "PATCH" && String(c.url).endsWith("/topics"))) process.exit(9);
"""], cwd=root, capture_output=True, text=True)
if confirm_api.returncode != 0:
  bad.append(("confirm api", (confirm_api.stderr or confirm_api.stdout)[-400:]))
confirm_share = subprocess.run(["node", "--input-type=module", "-e", """
import { readFileSync } from "node:fs";
import { onRequestGet, onRequestPost } from "./functions/api/confirm.js";
import { makeToken } from "./functions/_lib/token.js";
import { SHARE_CLICK_SOURCE, SHARE_TEXT } from "./functions/_lib/share-click.js";
const secret = "test-secret";
const email = "reader@example.com";
const env = {
  RESEND_API_KEY: "test",
  CONFIRM_SECRET: secret,
  FROM_EMAIL: "CampConditions.au <digest@mail.campconditions.au>",
  SITE_URL: "https://campconditions.au",
  RESEND_SEGMENT_ID: "b9096e2d-485b-487e-90db-467e44eaf6cc",
};
if ("ONE_LIST_MODE" in env) process.exit(1);
const token = await makeToken(email, secret);
const encoded = encodeURIComponent(SHARE_TEXT);
const facebook = "https://www.facebook.com/sharer/sharer.php?u=https%3A%2F%2Fcampconditions.au%2F";
const whatsapp = "https://wa.me/?text=" + encoded;
const sms = "sms:?&body=" + encoded;
let confirmCalls = 0;
globalThis.fetch = async () => { confirmCalls += 1; return new Response(JSON.stringify({ id: "c1" }), { status: 201 }); };
// Opening the link (GET) only shows a button; a mail scanner's prefetch confirms nothing.
const shown = await onRequestGet({ request: new Request("https://campconditions.au/api/confirm?token=" + encodeURIComponent(token)), env });
const shownHtml = await shown.text();
if (shown.status !== 200 || confirmCalls !== 0 || !shownHtml.includes('method="post" action="/api/confirm?token=' + encodeURIComponent(token) + '"') || !shownHtml.includes("Confirm my subscription") || shownHtml.includes("You&#39;re confirmed")) {
  console.error("confirm GET must show a button and change nothing", shown.status, confirmCalls);
  process.exit(1);
}
const res = await onRequestPost({
  request: new Request("https://campconditions.au/api/confirm?token=" + encodeURIComponent(token), { method: "POST" }),
  env,
});
if (confirmCalls === 0) { console.error("confirm POST must call Resend"); process.exit(1); }
const html = await res.text();
if (res.status !== 200 || !html.includes("You&#39;re confirmed") || !html.includes("you're confirmed for the free weekly CampConditions.au digest for Victoria.") || !html.includes("The first one goes out on Thursday.")) {
  console.error("success page", res.status);
  process.exit(1);
}
if (!html.includes('href="/summer/"') || !html.includes("Your free Summer Camp Check Kit: one page of official links for VIC, NSW, NT, QLD, SA, TAS and WA.")) {
  console.error("summer kit line");
  process.exit(1);
}
if (!(html.indexOf("The first one goes out on Thursday.") < html.indexOf("Your free Summer Camp Check Kit") && html.indexOf("Your free Summer Camp Check Kit") < html.indexOf("Share CampConditions"))) {
  console.error("kit line should sit under the confirmation and before the share step");
  process.exit(1);
}
const links = [
  'href="' + facebook + '"',
  'href="' + whatsapp + '"',
  'href="' + sms.replace(/&/g, "&amp;") + '"',
];
for (const bit of links) {
  if (!html.includes(bit)) { console.error("missing " + bit); process.exit(1); }
}
if (!html.includes(">Facebook</a>") || !html.includes(">WhatsApp</a>") || !html.includes(">SMS</a>")) {
  console.error("share labels");
  process.exit(1);
}
if (!html.includes('class="share-btn"') || !html.includes('class="share-label">Copy link</span>') || !html.includes('id="share-copy"')) {
  console.error("copy button");
  process.exit(1);
}
if ((html.split('class="share-btn"').length - 1) !== 1) {
  console.error("copy is the only share-btn so the handler does not swallow the other links");
  process.exit(1);
}
if (!html.includes(SHARE_CLICK_SOURCE) || !html.includes('closest(".share-btn")') || !html.includes("navigator.share(payload)")) {
  console.error("shared handler not inlined");
  process.exit(1);
}
const handlerAt = html.indexOf('closest(".share-btn")');
const handler = html.slice(handlerAt);
if (handler.indexOf("navigator.share(payload)") > handler.indexOf("copyLink(url, btn);") || handler.split("navigator.share")[0].includes("await")) {
  console.error("navigator.share must be called first");
  process.exit(1);
}
if (!html.includes('<link rel="canonical" href="https://campconditions.au/">')) {
  console.error("canonical");
  process.exit(1);
}
if (html.includes(token) || html.includes("facebook.net") || html.includes("fbevents") || /<script[^>]+src=/i.test(html)) {
  console.error("token, tracker, or third-party script");
  process.exit(1);
}
if (html.includes('class="banner-row"')) {
  console.error("confirm page must not grow the site header");
  process.exit(1);
}
const confirmSrc = readFileSync("./functions/api/confirm.js", "utf8");
if (confirmSrc.includes("addEventListener") || confirmSrc.includes("function copyLink")) {
  console.error("confirm.js duplicated the handler");
  process.exit(1);
}
if (!confirmSrc.includes("if (oneListMode(env)) return confirmOneList(env, email, doFetch, states, recordStates);")) {
  console.error("confirm signup path changed");
  process.exit(1);
}
if (readFileSync("./functions/_lib/share-click.js", "utf8").includes("ONE_LIST_MODE")) {
  console.error("share step must not read the one-list flag");
  process.exit(1);
}
const badRes = await onRequestGet({ request: new Request("https://campconditions.au/api/confirm?token=nope"), env });
const badHtml = await badRes.text();
if (badRes.status !== 400 || !badHtml.includes("Link not valid") || badHtml.includes("Summer Camp Check Kit") || badHtml.includes('href="/summer/"')) {
  console.error("invalid token", badRes.status);
  process.exit(1);
}
if (badRes.status === 200 || badHtml.includes(facebook) || badHtml.includes("Copy link") || badHtml.includes("navigator.share")) {
  console.error("share step on the failure page");
  process.exit(1);
}
"""], cwd=root, capture_output=True, text=True)
if confirm_share.returncode != 0:
  bad.append(("confirm share", (confirm_share.stderr or confirm_share.stdout)[-400:]))
unsub_api = subprocess.run(["node", "--input-type=module", "-e", """
import { makeUnsubscribeToken, unsubscribeTokenMatches, listUnsubscribeHeaders } from "./functions/_lib/token.js";
import { onRequestGet, onRequestPost, unsubscribeContact } from "./functions/api/unsubscribe.js";
const segment = "b9096e2d-485b-487e-90db-467e44eaf6cc";
const secret = "test-secret";
const email = "reader@example.com";
const token = await makeUnsubscribeToken(email, secret);
if (token.length !== 64 || !(await unsubscribeTokenMatches(email, token, secret))) process.exit(1);
if (await unsubscribeTokenMatches("other@example.com", token, secret)) process.exit(1);
if (await unsubscribeTokenMatches(email, "0".repeat(64), secret)) process.exit(1);
const env = {
  RESEND_API_KEY: "test", CONFIRM_SECRET: secret, FROM_EMAIL: "CampConditions.au <digest@mail.campconditions.au>",
  SITE_URL: "https://campconditions.au", RESEND_SEGMENT_ID: segment,
};
const calls = [];
globalThis.fetch = async (url, init) => {
  calls.push({ url, method: init.method, body: init.body });
  return new Response("{}", { status: 200 });
};
const url = "https://campconditions.au/api/unsubscribe?e=" + encodeURIComponent(email) + "&t=" + token;
// Opening the link (GET) shows a button and changes nothing.
const shown = await onRequestGet({ request: new Request(url), env });
const shownHtml = await shown.text();
if (shown.status !== 200 || calls.length !== 0 || shownHtml.includes("You're unsubscribed") || !shownHtml.includes("Unsubscribe me") || !shownHtml.includes('method="post" action="/api/unsubscribe?e=reader%40example.com&amp;t=' + token + '"')) { console.error("unsubscribe GET must only show a button"); process.exit(1); }
// The button posts back to the same signed URL with an empty body.
const got = await onRequestPost({ request: new Request(url, { method: "POST" }), env });
const html = await got.text();
if (got.status !== 200 || !html.includes("You're unsubscribed") || !html.includes("/privacy/")) process.exit(1);
if (calls.length !== 3 || calls[0].method !== "PATCH" || !calls[0].body.includes('"unsubscribed":true')) process.exit(1);
if (calls[1].method !== "DELETE" || !calls[1].url.endsWith("/contacts/reader%40example.com/segments/" + segment)) process.exit(1);
if (calls[2].method !== "DELETE" || !calls[2].url.endsWith("/segments/2488900b-f026-44e8-9d74-098d38ef3468")) process.exit(1);
calls.length = 0;
const posted = await onRequestPost({ request: new Request(url, { method: "POST", body: "List-Unsubscribe=One-Click" }), env });
if (posted.status !== 200 || !(await posted.text()).includes("You're unsubscribed") || calls.length !== 3) process.exit(1);
calls.length = 0;
const badToken = await onRequestGet({ request: new Request(url + "nope"), env });
if (badToken.status !== 400 || calls.length !== 0) process.exit(1);
const badPost = await onRequestPost({ request: new Request(url + "nope", { method: "POST", body: "List-Unsubscribe=One-Click" }), env });
if (badPost.status !== 400 || calls.length !== 0) process.exit(1);
const headers = listUnsubscribeHeaders(url);
if (!headers["List-Unsubscribe"].startsWith("<https://") || headers["List-Unsubscribe-Post"] !== "List-Unsubscribe=One-Click") process.exit(1);
const gone = await unsubscribeContact(env, email, async () => new Response("{}", { status: 404 }));
if (!gone.ok) process.exit(1);
"""], cwd=root, capture_output=True, text=True)
if unsub_api.returncode != 0:
  bad.append(("unsubscribe api", (unsub_api.stderr or unsub_api.stdout)[-400:]))

CREDIT = "Campground and town data © OpenStreetMap contributors (ODbL); Campground details from DataVic and Explore Outdoors © State of Victoria (DEECA), CC BY 4.0, and Parks Victoria."
sys.path.insert(0, os.path.join(root, "scripts"))
import states
import seo
import facts as _stay_facts
def _visible_text(fragment):
  return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))).strip()
def _warning_kept(page_html, safety_html):
  """A .warn box still has this disclaimer text and every original link."""
  want = _visible_text(safety_html)
  if not want:
    return False
  hrefs = re.findall(r'href="([^"]+)"', safety_html or "")
  main = page_html.split("<main>", 1)[-1].split("</main>", 1)[0]
  for box in re.findall(r'<div class="warn"[^>]*>.*?</div>', main, re.S):
    if _visible_text(box) == want and all(('href="%s"' % href) in box for href in hrefs):
      return True
  return False
for _raw, _want in (("3 (72 hours)", "3 nights (72 hours)"), ("1 (24 hours)", "1 night (24 hours)"), ("2", "2 nights"), ("72 hours", "72 hours")):
  if _stay_facts.stay_label(_raw) != _want: bad.append(("stay label", _raw, _stay_facts.stay_label(_raw)))
if re.search(r"Max stay: \d+ \(\d+ hours\)", open(os.path.join(D, "nsw", "camp", "lions-park-bulahdelah", "index.html"), encoding="utf-8").read()): bad.append(("lions-park-bulahdelah", "stay nights"))
# Moira Shire sits on the Murray, not in the Yarra Ranges.
for _slug in ("lions-park-numurkah", "numurkah-showgrounds", "lions-rv-park-tungamah", "katamatite-lions-memorial-park"):
  _row = next((c for c in feed["camps"] if c.get("slug") == _slug), None)
  if not _row or _row.get("region") != "murray-mallee": bad.append((_slug, "region", _row and _row.get("region")))
if states.by_slug("vic").get("credit") != CREDIT: bad.append(("states", "credit"))
if [state["slug"] for state in states.enabled()] != ["vic", "nsw", "nt", "qld", "sa", "tas", "wa"]: bad.append(("states", "enabled"))
if not all(states.by_slug(_s).get("enabled") for _s in ("vic", "nsw", "qld")): bad.append(("states", "flags"))
if states.by_slug("act").get("enabled"): bad.append(("states", "act enabled"))
if not states.by_slug("nt").get("enabled"): bad.append(("states", "nt enabled"))
os.environ["CAMPCONDITIONS_ENABLE"] = "nsw"
try:
  if [state["slug"] for state in states.enabled()] != ["vic", "nsw", "nt", "qld", "sa", "tas", "wa"]: bad.append(("states", "preview enable"))
finally:
  os.environ.pop("CAMPCONDITIONS_ENABLE", None)
if [state["slug"] for state in states.enabled()] != ["vic", "nsw", "nt", "qld", "sa", "tas", "wa"]: bad.append(("states", "enable reset"))
act_sa = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_act_sa.py")], cwd=root)
if act_sa.returncode != 0: bad.append(("act-sa foundations", "test_act_sa.py failed"))
weekday_note_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_weekday_note.py")], cwd=root)
if weekday_note_check.returncode != 0: bad.append(("weekday note", "test_weekday_note.py failed"))
qld_reopen_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_qld_reopen.py")], cwd=root)
if qld_reopen_check.returncode != 0: bad.append(("qld reopen", "test_qld_reopen.py failed"))
tas_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_tas.py")], cwd=root)
digest_kit_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_digest_kit.py")], cwd=root)
if digest_kit_check.returncode != 0: bad.append(("digest kit", "test_digest_kit.py failed"))
if tas_check.returncode != 0: bad.append(("tas foundations", "test_tas.py failed"))
parks_sa_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_parks_sa.py")], cwd=root)
if parks_sa_check.returncode != 0: bad.append(("parks sa closures", "test_parks_sa.py failed"))
sa_closures_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_sa_closures.py")], cwd=root)
if sa_closures_check.returncode != 0: bad.append(("sa manual closures", "test_sa_closures.py failed"))
parks_sa_warning_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_parks_sa_warning.py")], cwd=root)
if parks_sa_warning_check.returncode != 0: bad.append(("parks sa warning", "test_parks_sa_warning.py failed"))
qld_thin_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_qld_thin_noindex.py")], cwd=root)
if qld_thin_check.returncode != 0: bad.append(("qld thin noindex", "test_qld_thin_noindex.py failed"))
sitemap_lastmod_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_sitemap_lastmod.py")], cwd=root)
if sitemap_lastmod_check.returncode != 0: bad.append(("sitemap lastmod", "test_sitemap_lastmod.py failed"))
indexnow_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_indexnow.py")], cwd=root)
if indexnow_check.returncode != 0: bad.append(("indexnow", "test_indexnow.py failed"))
redirect_check = subprocess.run(["node", os.path.join(root, "scripts", "test_camp_redirects.mjs")], cwd=root, capture_output=True, text=True)
if redirect_check.returncode != 0: bad.append(("camp redirects", (redirect_check.stdout + redirect_check.stderr)[-400:]))
nt_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_nt.py")], cwd=root)
if nt_check.returncode != 0: bad.append(("nt foundations", "test_nt.py failed"))
wa_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_wa.py")], cwd=root)
if wa_check.returncode != 0: bad.append(("wa foundations", "test_wa.py failed"))
states_covered = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_states_covered.py")], cwd=root)
if states_covered.returncode != 0: bad.append(("states covered", "test_states_covered.py failed"))
quarantine_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_quarantine.py")], cwd=root)
if quarantine_check.returncode != 0: bad.append(("quarantine", "test_quarantine.py failed"))
source_fetch_check = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_source_fetch.py")], cwd=root)
if source_fetch_check.returncode != 0: bad.append(("source fetch", "test_source_fetch.py failed"))
one_list = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_one_list.py")], cwd=root)
if one_list.returncode != 0: bad.append(("one-list", "test_one_list.py failed"))
consent_ret = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_consent_retention.py")], cwd=root)
if consent_ret.returncode != 0: bad.append(("consent retention", "test_consent_retention.py failed"))
sa_tas = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_sa_tas_signup.py")], cwd=root)
if sa_tas.returncode != 0: bad.append(("sa-tas signup", "test_sa_tas_signup.py failed"))
trip_check = subprocess.run(["node", os.path.join(root, "scripts", "test_trip_check.mjs")], cwd=root, capture_output=True, text=True)
if trip_check.returncode != 0: bad.append(("trip-check", (trip_check.stderr or trip_check.stdout)[-400:]))
town_v2 = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_town_pages_v2.py")], cwd=root, capture_output=True, text=True)
if town_v2.returncode != 0: bad.append(("town pages v2", (town_v2.stderr or town_v2.stdout)[-500:]))
seo_unit = subprocess.run([sys.executable, os.path.join(root, "scripts", "test_seo.py")], cwd=root, capture_output=True, text=True)
if seo_unit.returncode != 0: bad.append(("seo unit", (seo_unit.stderr or seo_unit.stdout)[-500:]))
pages_robots = subprocess.run(["node", os.path.join(root, "scripts", "test_pages_robots.mjs")], cwd=root, capture_output=True, text=True)
if pages_robots.returncode != 0: bad.append(("pages robots", (pages_robots.stderr or pages_robots.stdout)[-500:]))
back_js = subprocess.run(["node", os.path.join(root, "scripts", "test_back.mjs")], cwd=root, capture_output=True, text=True)
if back_js.returncode != 0: bad.append(("back link", (back_js.stderr or back_js.stdout)[-500:]))
turnstile_js = subprocess.run(["node", os.path.join(root, "scripts", "test_turnstile.mjs")], cwd=root, capture_output=True, text=True)
if turnstile_js.returncode != 0: bad.append(("turnstile", (turnstile_js.stderr or turnstile_js.stdout)[-500:]))
states_merge_js = subprocess.run(["node", os.path.join(root, "scripts", "test_states_merge.mjs")], cwd=root, capture_output=True, text=True)
if states_merge_js.returncode != 0: bad.append(("states merge", (states_merge_js.stderr or states_merge_js.stdout)[-500:]))
# Every built page with an email-sending form also carries the Turnstile loader.
_ts_forms = ('action="/api/subscribe"', 'action="/api/unsubscribe-request"', 'action="/api/trip-check-waitlist"')
_ts_pages = _ts_missing = 0
for _r, _, _fs in os.walk(D):
  if draft_dir(_r): continue
  for _f in _fs:
    if not _f.endswith(".html"): continue
    _t = open(os.path.join(_r, _f), encoding="utf-8").read()
    if any(_x in _t for _x in _ts_forms):
      _ts_pages += 1
      if "window.ccBotCheck" not in _t or "challenges.cloudflare.com/turnstile/v0/api.js" not in _t:
        _ts_missing += 1
        if _ts_missing <= 3: bad.append(("turnstile loader missing", os.path.join(_r, _f)[len(D):]))
if _ts_pages < 3: bad.append(("turnstile", "too few form pages", _ts_pages))
_BACK_MARK = '<p class="camp-back" id="camp-back" hidden><a class="back-map" href=""></a></p>'
_back_names_path = os.path.join(D, "back-names.json")
_back_script_path = os.path.join(D, "back.js")
if not os.path.isfile(_back_names_path) or not os.path.isfile(_back_script_path):
  bad.append(("back link", "missing script or names"))
else:
  _back_names = json.load(open(_back_names_path, encoding="utf-8"))
  _back_script = open(_back_script_path, encoding="utf-8").read()
  _names_v = hashlib.sha256(open(_back_names_path, "rb").read()).hexdigest()[:8]
  _script_v = asset_hash("/back.js")
  if _back_names.get("/") != "the map" or _back_names.get("/vic/") != "Victoria" or _back_names.get("/nsw/") != "New South Wales" or _back_names.get("/qld/") != "Queensland" or _back_names.get("/sa/") != "South Australia" or _back_names.get("/tas/") != "Tasmania" or _back_names.get("/nt/") != "Northern Territory" or _back_names.get("/wa/") != "Western Australia":
    bad.append(("back link", "state names"))
  if _back_names.get("/vic/grampians-south-west/") != "Grampians & South West":
    bad.append(("back link", "region name"))
  _trip_back_ok = _back_names.get("/trip-check/") == "Trip Check" if TRIP_CHECK_ON else "/trip-check/" not in _back_names
  if _back_names.get("/closures-this-weekend/") != "Closures this weekend" or not _trip_back_ok:
    bad.append(("back link", "named pages"))
  if f'/back-names.json?v={_names_v}' not in _back_script or "__BACK_NAMES_URL__" in _back_script:
    bad.append(("back link", "names url"))
  if f"/back.js\n  Cache-Control: public, max-age=31536000, immutable" not in open(os.path.join(D, "_headers"), encoding="utf-8").read():
    bad.append(("back link", "script cache"))
  _camp_pages = 0
  _town_pages = 0
  for _dir, _sub, _files in os.walk(D):
    if draft_dir(_dir) or "index.html" not in _files: continue
    _rel = os.path.relpath(_dir, D).replace(os.sep, "/")
    _html = open(os.path.join(_dir, "index.html"), encoding="utf-8").read()
    _is_camp = bool(re.fullmatch(r"[a-z]{2,3}/camp/[^/]+", _rel))
    if _is_camp:
      _camp_pages += 1
      if _BACK_MARK not in _html or _html.find(_BACK_MARK) > _html.find("<h1>") or f'src="/back.js?v={_script_v}"' not in _html or "p.camp-back[hidden]{display:none !important}" not in _html:
        bad.append(("/" + _rel + "/", "back link markup")); break
      if '<p class="muted"><a href="/">Home</a>' in _html or "All camps in " in _html:
        bad.append(("/" + _rel + "/", "breadcrumb changed")); break
      _h1 = re.search(r"<h1>(.*?)</h1>", _html)
      _key = "/" + _rel + "/"
      if not _h1 or html.unescape(_h1.group(1)) != _back_names.get(_key):
        bad.append((_key, "back name", None if not _h1 else html.unescape(_h1.group(1)), _back_names.get(_key))); break
      _crumb = re.search(r'<p class="muted"><a href="/[a-z]{2,3}/">', _html)
      if not _crumb or _html.find(_crumb.group(0)) < _html.find(_BACK_MARK):
        bad.append((_key, "crumb")); break
    else:
      if 'id="camp-back"' in _html or 'src="/back.js' in _html or "p.camp-back" in _html:
        bad.append(("/" + _rel + "/", "back link on non-camp")); break
      if re.fullmatch(r"[a-z]{2,3}/near/[^/]+", _rel):
        _town_pages += 1
        _h1 = re.search(r"<h1>(.*?)</h1>", _html)
        _want = "Camps near " + html.unescape(_h1.group(1)).replace("Camping near ", "", 1) if _h1 else ""
        if _back_names.get("/" + _rel + "/") != _want:
          bad.append(("/" + _rel + "/", "town back name", _want, _back_names.get("/" + _rel + "/"))); break
  if _camp_pages < 1000: bad.append(("back link", f"only {_camp_pages} camp pages"))
  if _town_pages < 1: bad.append(("back link", "no town names"))
  for _slug in ("act",):
    if os.path.isdir(os.path.join(D, _slug)): bad.append(("back link", _slug + " built"))
  if 'class="back-map" href="/">← Back to map' not in open(os.path.join(D, "report", "index.html"), encoding="utf-8").read():
    bad.append(("back link", "report page"))
if "Queensland and Queensland" in open(os.path.join(D, "index.html"), encoding="utf-8").read(): bad.append(("home", "state names repeated"))
about = open(os.path.join(D, "about", "index.html"), encoding="utf-8").read()
if CREDIT not in about: bad.append(("credit", "footer or about"))
if "Department of Energy, Environment and Climate Action" not in about or "Explore Outdoors" not in about or "Recreation Assets" not in about: bad.append(("credit", "explore outdoors"))
if "font-size:1.7rem" not in home or "font-weight:700" not in home or 'class="brand"' not in home or 'class="logo"' not in home or "font-size:2.4rem" not in home:
  bad.append(("/", "banner"))
if national:
  if 'class="soon"' in home or 'class="soon"' in overview or "Covering Victoria now" in home or "Covering Victoria now" in overview or "Other states coming soon" in home:
    bad.append(("/", "soon bar"))
elif "Covering Victoria now" not in overview or "Other states coming soon" not in overview or 'class="soon"' not in overview:
  bad.append(("/", "banner"))
if 'class="digest-cta" href="#newsletter" aria-label="Free weekly newsletter"' not in home or "Free weekly newsletter" not in home or "Free newsletter" not in home or 'class="digest-icon"' not in home or 'aria-hidden="true"' not in home:
  bad.append(("/", "newsletter button"))
if ".digest-cta:focus-visible" not in home or ".digest-cta-short{display:none}" not in home or ".digest-cta-short{display:inline}" not in home:
  bad.append(("/", "newsletter button style"))
if 'querySelectorAll("a.digest-cta")' not in home or "email.focus({ preventScroll: true })" not in home or 'getAttribute("href") !== "#newsletter"' not in home:
  bad.append(("/", "newsletter button focus"))
if 'class="digest-cta" href="/#newsletter" aria-label="Free weekly newsletter"' not in about:
  bad.append(("about", "newsletter button"))
if 'id="a2hs"' not in home or "campconditions-a2hs" not in home or "localStorage.getItem" not in home or "Add to Home Screen." not in home or "Add to Home screen or Install app." not in home or "iPad|iPhone|iPod" not in home or "/Android/i" not in home or "display-mode: standalone" not in home:
  bad.append(("/", "home screen tip"))
if "in Safari, tap Share, then Add to Home Screen." not in home or "in Chrome, tap the menu" not in home:
  bad.append(("/", "home screen steps"))
if 'id="share-page"' not in home or "navigator.share" not in home or "clipboard.writeText" not in home or "Copy this link" not in home:
  bad.append(("/", "share"))
if 'id="share-page-m"' not in home or 'id="share-page"' not in home or home.count('class="share-label"') < 2:
  bad.append(("/", "both share buttons and labels"))
if 'document.addEventListener("click"' not in home or 'closest(".share-btn")' not in home or 'querySelectorAll(".share-btn")' in home:
  bad.append(("/", "share must use one delegated click handler"))
_sh = home[home.index('closest(".share-btn")'):]
if "await" in _sh.split("navigator.share")[0] or _sh.index("navigator.share(payload)") > _sh.index("copyLink(url, btn);"):
  bad.append(("/", "navigator.share must be called first, with no await before it"))
if home.count('class="share-btn') != 2:
  bad.append(("/", "expected exactly two share buttons"))
if 'id="updated-line"' not in home or 'id="refresh-data"' not in home or "Updated " not in home or 'id="count-closed"' not in overview:
  bad.append(("/", "updated line"))
if 'cache: "no-store"' not in home or "/status.json?v=" not in home or "visibilitychange" not in home or "pageshow" not in home or 'name="campconditions-built"' not in home:
  bad.append(("/", "fresh status"))
if "campApplyStatus" not in mj or "applyLiveStatus" not in mj:
  bad.append(("map.js", "live status"))
if 'name="apple-mobile-web-app-capable"' not in home or 'name="apple-mobile-web-app-title"' not in home or 'name="mobile-web-app-capable"' not in home or 'name="apple-mobile-web-app-status-bar-style"' not in home:
  bad.append(("/", "apple web app"))
headers = open(os.path.join(D, "_headers"), encoding="utf-8").read()
if "/status.json" not in headers or "/vic/*" not in headers or headers.count("Cache-Control: no-cache") < 8 or "/assets/" in headers:
  bad.append(("_headers", "no-cache"))
_long = "Cache-Control: public, max-age=31536000, immutable"
for _dir, _sub, _files in os.walk(D):
  _sub[:] = [name for name in _sub if name != "assets"]
  for _name in _files:
    if not _name.endswith((".js", ".css")): continue
    _rel = "/" + os.path.relpath(os.path.join(_dir, _name), D).replace(os.sep, "/")
    if f"{_rel}\n  {_long}" not in headers:
      bad.append(("_headers", "long cache", _rel))
    if f"{_rel}\n  Cache-Control: no-cache" in headers:
      bad.append(("_headers", "versioned no-cache", _rel))
_rep = home.find('href="/report/">Report<span class="nav-x"> conditions</span></a>')
if _rep < 0 or home.find('<a href="/faq/">FAQ</a><a href="/about/">About</a><a href="/support/">Chip in</a></nav>') < _rep or ".nav-x{display:none}" not in home:
  bad.append(("/", "about nav"))
if '<a href="/support/">Chip in</a></nav>' not in home:
  bad.append(("/", "chip in nav"))
if '<strong>The digests stay free. If they’re useful, you can <a href="/support/">chip in</a>.</strong>' not in home:
  bad.append(("/", "chip in signup line"))
if '· <a href="/support/">Chip in</a> ·' not in home.split("<footer>", 1)[-1].split("</footer>", 1)[0]:
  bad.append(("/", "chip in footer"))
if "flex:1 0 100%;flex-wrap:nowrap" not in home:
  bad.append(("/", "nav collapse"))
if 'class="filter-status"' not in overview or 'class="filter-status-rule"' not in overview or overview.find('class="hide-closed"') > overview.find('id="filter-count"'):
  bad.append(("/", "filter separation"))
if ".filter-status{display:flex;flex-direction:column" not in home:
  bad.append(("/", "phone filter count"))
if "Add to Home Screen." not in about or "Add to Home screen or Install app." not in about:
  bad.append(("about", "home screen"))
contact = 'Feedback, corrections or questions? Email us at <a href="mailto:campconditions@outlook.com">campconditions@outlook.com</a>'
if about.find(contact) < 0 or about.find(contact) < about.find("Optimum Quest for Big Things") or about.find("Not an official warning service") < about.find(contact):
  bad.append(("about", "contact line"))
if "Find nearby toilets" not in about or "https://toiletmap.gov.au/" not in about or "Australian Government" not in about or "National Public Toilet Map" not in about:
  bad.append(("about", "toilet map"))
if "Check road closures" not in about or 'href="https://traffic.transport.vic.gov.au/"' not in about or "VicTraffic" not in about or "Victorian Government" not in about or "official live map of road closures and incidents" not in about or "Check it before you head out." not in about:
  bad.append(("about", "victraffic"))
report = open(os.path.join(D, "report", "index.html"), encoding="utf-8").read()
if 'class="back-map" href="/">← Back to map' not in report or 'id="report-mail"' not in report or "mailto:campconditions@outlook.com" not in report or "nothing was sent" in report or "<form" in report:
  bad.append(("report", "mailto"))
# Camp-page form fills the same email. /report/ still has no form and stores nothing.
for _field in ('params.get("visited")', 'params.get("full")', 'params.get("access")', 'params.get("notes")', 'params.get("by")', 'params.get("state")', 'params.get("page")'):
  if _field not in report: bad.append(("report", "visitor field", _field))
if 'class="visitor-report"' in report or 'class="visitor-report"' in home or 'id="visitor-report"' in home:
  bad.append(("report", "form on the wrong page"))
def _sample_camp(state_slug):
  for camp in feed["camps"]:
    if f"/{state_slug}/camp/" in (camp.get("url") or ""):
      return camp
  return None
for _state in ("vic", "nsw", "qld", "sa", "tas"):
  _sample = _sample_camp(_state)
  if not _sample:
    if os.path.isdir(os.path.join(D, _state)): bad.append((_state, "no camp for visitor report"))
    continue
  _rel = _sample["url"].split("campconditions.au/", 1)[-1]
  _html = open(os.path.join(D, _rel, "index.html"), encoding="utf-8").read()
  _need = (
    'id="visitor-report"', 'class="visitor-report"', 'method="get"', 'action="/report/"',
    'name="visited"', 'name="full"', 'name="access"', 'name="notes"', 'name="by"',
    'name="camp"', 'name="state"', 'name="page"', "Email this report",
    "mailto:campconditions@outlook.com", "After we check it, the report is shown on this page.", "This prepares an email",
    f'name="camp" value="{_sample["slug"]}"', f'name="state" value="{_state}"',
    'class="banner-row"', "flex:1 0 100%;flex-wrap:nowrap",
  )
  if any(bit not in _html for bit in _need) or _html.count('class="banner-row') != 2 or _html.find("</header>") > _html.find('id="visitor-report"'):
    bad.append((_sample["slug"], "visitor report form"))
  if not _warning_kept(_html, states.by_slug(_state).get("safety_html") or ""):
    bad.append((_sample["slug"], "state disclaimer"))
_reports = json.load(open(os.path.join(root, "data", "camper-reports.json"), encoding="utf-8"))
for _state, _camps in _reports.items():
  if str(_state).startswith("_") or not isinstance(_camps, dict): continue
  for _slug, _rows in _camps.items():
    _path = os.path.join(D, _state, "camp", _slug, "index.html")
    if not os.path.isfile(_path):
      bad.append((_slug, "camper report page missing")); continue
    _page = open(_path, encoding="utf-8").read()
    if "<h2>Camper reports</h2>" not in _page or "not checked by the land manager" not in _page:
      bad.append((_slug, "camper reports box"))
    for _row in _rows:
      if html.escape(_row.get("text") or "", quote=True) not in _page or html.escape(_row.get("by") or "a camper", quote=True) not in _page:
        bad.append((_slug, "camper report text"))
if 'alt="CampConditions.au logo"' not in home or 'src="/assets/brand/logo-160.png"' not in home or 'width="160" height="160"' not in home or ".logo{width:4.8rem;height:4.8rem" not in home or "15.9vw" not in home:
  bad.append(("/", "logo"))
if "optimum-quest" in home or "⛺" in home.split("<main>", 1)[0]: bad.append(("/", "old tent logo"))
sys.path.insert(0, os.path.join(os.path.dirname(D), "scripts"))
import seo as _seo_mod
seo_drop_brand = _seo_mod.drop_brand_when_long
_codes = "VIC, NSW, NT, QLD, SA, TAS and WA" if os.path.isdir(os.path.join(D, "wa")) else "VIC, NSW, NT, QLD, SA and TAS" if os.path.isdir(os.path.join(D, "nt")) else "VIC, NSW, QLD, SA and TAS" if os.path.isdir(os.path.join(D, "tas")) else ("VIC, NSW, QLD and SA" if os.path.isdir(os.path.join(D, "sa")) else ("VIC, NSW and QLD" if os.path.isdir(os.path.join(D, "qld")) else "VIC and NSW"))
for icon in ("/assets/brand/favicon.ico", "/assets/brand/favicon-32.png", "/assets/brand/apple-touch-icon.png", "/site.webmanifest", 'content="https://campconditions.au/assets/brand/og-image-vic-nsw-nt-qld-sa-tas-wa.png?v=20270102"', 'content="1200"', 'content="630"', 'content="summary_large_image"',
             'property="og:image:alt" content="CampConditions.au: 5,300+ campgrounds across VIC, NSW, NT, QLD, SA, TAS and WA"', 'name="twitter:image:alt" content="CampConditions.au: 5,300+ campgrounds across VIC, NSW, NT, QLD, SA, TAS and WA"',
             f'property="og:title" content="{seo_drop_brand(f"Camp conditions and closures for {_codes} | CampConditions.au")}"', f'name="twitter:title" content="{seo_drop_brand(f"Camp conditions and closures for {_codes} | CampConditions.au")}"'):
  if icon not in home: bad.append(("/", "icon " + icon))
# Link-preview description: rounded count (row 56), never above the live total, same for Twitter.
_og_desc = re.search(r'property="og:description" content="([^"]*)"', home)
_tw_desc = re.search(r'name="twitter:description" content="([^"]*)"', home)
_og_n = re.search(r"for ([\d,]+)\+ campgrounds across " + re.escape(_codes) + r"\.$", _og_desc.group(1)) if _og_desc else None
if not _og_n or not _tw_desc or _tw_desc.group(1) != _og_desc.group(1): bad.append(("/", "og description", _og_desc and _og_desc.group(1)))
elif not (len(feed["camps"]) - 100 < int(_og_n.group(1).replace(",", "")) <= len(feed["camps"])): bad.append(("/", "og rounded count", _og_n.group(1), len(feed["camps"])))
if "VIC and NSW" in home.split("</head>", 1)[0] and os.path.isdir(os.path.join(D, "qld")): bad.append(("/", "VIC and NSW share text"))
if "Victorian camp conditions and closures" in home: bad.append(("/", "old share text"))
not_found = open(os.path.join(D, "404.html"), encoding="utf-8").read()
if "/site.webmanifest" not in not_found or "og-image-vic-nsw-nt-qld-sa-tas-wa.png?v=20270102" not in not_found: bad.append(("404", "icons"))
if 'class="digest-cta" href="/#newsletter"' not in not_found: bad.append(("404", "newsletter button"))
if "© 2026 Camp Conditions · ABN 35 589 319 392 · CampConditions.au" not in home: bad.append(("/", "business-name footer"))
if "© 2026 Camp Conditions · ABN 35 589 319 392 · CampConditions.au" not in not_found: bad.append(("404", "business-name footer"))
if "© CampConditions.au ·" in home or "© CampConditions.au ·" in not_found: bad.append(("/", "old copyright footer"))
if "CampConditions.au is run by Camp Conditions, a registered Australian business name." not in about: bad.append(("about", "business-name sentence"))
# Chip-in strip (Nev, 27 Nov 2026): Lex's gift wording in the header's top row on every page, linking to /support/.
_strip_long = 'Free for everyone. <strong>Chip in</strong> and get a thank-you gift ›'
_strip_short = 'Free for everyone · <strong>Chip in</strong>, get a thank-you gift ›'
for _name, _html in (("/", home), ("404", not_found), ("about", about), ("support", open(os.path.join(D, "support", "index.html"), encoding="utf-8").read()), ("thanks", open(os.path.join(D, "support", "thanks", "index.html"), encoding="utf-8").read() if os.path.isfile(os.path.join(D, "support", "thanks", "index.html")) else "")):
  _m = re.search(r'<div class="banner-row brand-row"><a class="brand" href="/">.*?</a>(<a class="chip-strip" href="/support/"[^>]*>.*?</a>)<a class="digest-cta"', _html, re.S)
  if not _m: bad.append((_name, "chip-in strip in the brand row")); continue
  if _strip_long not in _m.group(1) or _strip_short not in _m.group(1): bad.append((_name, "chip-in strip wording"))
  if re.search(r"\bdonat", _m.group(1), re.I): bad.append((_name, "chip-in strip must not mention donating"))
  if "thank-you gift" not in _m.group(1): bad.append((_name, "chip-in strip gift wording"))
  if _html.count('class="chip-strip"') != 1: bad.append((_name, "one chip-in strip"))
# ABN and Lex's small print (gift-free part) on About and Privacy; ABN in the footer.
_small = "Camp Conditions is a small Australian business, not a charity. Tips are voluntary and are not tax-deductible. The site and the digest stay free whether or not you chip in.<br>Camp Conditions · ABN 35 589 319 392"
_privacy_html = open(os.path.join(D, "privacy", "index.html"), encoding="utf-8").read()
for _name, _html in (("about", about), ("privacy", _privacy_html)):
  if _small not in _html: bad.append((_name, "business small print with ABN"))
  if "© 2026 Camp Conditions · ABN 35 589 319 392 · CampConditions.au" not in _html: bad.append((_name, "ABN footer"))
  _body = "".join(_html.split("<main>")[1:]) if "<main>" in _html else _html
  if re.search(r"supporter pack|thank-you gift", _body, re.I): bad.append((_name, "gift wording in the page body"))
if "Camp Conditions (ABN 35 589 319 392), a registered business name" not in _privacy_html: bad.append(("privacy", "ABN in who we are"))
logo = os.path.join(D, "assets", "brand", "logo-160.png")
if not os.path.isfile(logo) or os.path.getsize(logo) < 1000: bad.append(("logo-160.png", os.path.getsize(logo) if os.path.isfile(logo) else "missing"))
manifest = json.load(open(os.path.join(D, "site.webmanifest"), encoding="utf-8"))
if manifest.get("name") != "CampConditions.au" or manifest.get("theme_color") != "#113521" or manifest.get("background_color") != "#F5ECD6" or manifest.get("display") != "standalone":
  bad.append(("site.webmanifest", "brand"))
icons = manifest.get("icons") or []
if not any("icon-192.png" in (i.get("src") or "") for i in icons) or not any("icon-512.png" in (i.get("src") or "") for i in icons):
  bad.append(("site.webmanifest", "icons"))
if 'rel="apple-touch-icon" href="/assets/brand/apple-touch-icon.png"' not in home:
  bad.append(("/", "apple touch icon"))
for icon_name in ("favicon.ico", "favicon-32.png", "apple-touch-icon.png", "icon-192.png", "icon-512.png", "og-image-vic-nsw-nt-qld-sa-tas-wa.png"):
  if not os.path.isfile(os.path.join(D, "assets", "brand", icon_name)): bad.append((icon_name, "missing"))
# Site-wide social preview names all seven live states. Pin the alt on the NT hub too.
_og_alt = "CampConditions.au: 5,300+ campgrounds across VIC, NSW, NT, QLD, SA, TAS and WA"
_og_img = "og-image-vic-nsw-nt-qld-sa-tas-wa.png?v=20270102"
_nt_hub = os.path.join(D, "nt", "index.html")
if os.path.isfile(_nt_hub):
  _nt_html = open(_nt_hub, encoding="utf-8").read()
  if f'property="og:image:alt" content="{_og_alt}"' not in _nt_html or _og_img not in _nt_html:
    bad.append(("/nt/", "og image alt"))
if os.path.exists(os.path.join(D, "optimum-quest-logo.webp")) or os.path.exists(os.path.join(root, "assets", "optimum-quest-logo.webp")):
  bad.append(("optimum-quest-logo.webp", "still present"))
if ((not national) and overview.find("<nav>") > overview.find('class="soon"')) or home.find("<nav>") < 0 or "justify-content:flex-start" not in home or "justify-content:flex-end" in home or ".digest-cta{order:2;margin-left:auto" not in home:
  bad.append(("/", "nav alignment"))
if "download" in about.lower() and "osm-camps" in about.lower(): bad.append(("about", "combined download"))
page_js = open(os.path.join(root, "functions", "_lib", "page.js"), encoding="utf-8").read()
if "⛺" in page_js or 'src="/assets/brand/logo-160.png"' not in page_js: bad.append(("page.js", "logo"))
for fn in ("functions/api/confirm.js", "functions/api/subscribe.js"):
  src = open(os.path.join(root, fn), encoding="utf-8").read()
  if "sitePage" not in src: bad.append((fn, "confirmation page logo"))
for bit in ("Search by town or camp name", 'id="town-search"', 'role="combobox"', 'aria-haspopup="listbox"', 'aria-live="polite"', 'id="camp-filters"', "Known to be free", 'name="cost" value="free"', "Known to be paid", 'name="cost" value="paid"', "Showground", 'value="Council"', 'value="Rest area"', 'value="Parks Victoria"', "Dogs OK", "Known to suit caravans", "Known to suit motorhomes", "These filters only show sites where the detail is confirmed.", "Hide closed", 'data-flag="hide-closed"', 'id="filter-count"', "Showing ", " of ", " camps", "No camps match these filters", 'id="filter-clear"', "Clear filters", 'class="page-head"', 'class="head-counts"', 'id="filters-all"', 'id="filter-btn-cost"', 'id="filter-panel-facilities"', 'aria-expanded="false"', "font-size:16px", 'id="filter-done"', 'id="filter-sheet-close"', 'id="filter-backdrop"', "Show "):
  if bit not in overview: bad.append(("/", "missing " + bit))
if "Known to be free/donation" in overview: bad.append(("/", "old cost filter label"))
for _slug in ("nsw", "qld", "sa", "tas", "nt", "wa"):
  _hub = os.path.join(D, _slug, "index.html")
  if not os.path.isfile(_hub):
    continue
  _html = open(_hub, encoding="utf-8").read()
  if "Known to be free" not in _html: bad.append((f"/{_slug}/", "missing Known to be free"))
  if "Known to be free/donation" in _html: bad.append((f"/{_slug}/", "old cost filter label"))
if "Right now" in overview: bad.append(("/", "counts still in the intro"))
fac = overview.find('id="filter-panel-facilities"')
note = overview.find("These filters only show sites where the detail is confirmed.")
count_at = overview.find('id="filter-count"')
if not (0 <= fac < note < count_at): bad.append(("/", "facility note not in the popover"))
if overview.find('class="head-counts"') > overview.find("campgrounds across Victoria"): bad.append(("/", "counts below the intro"))
for bit in ('value="Free"', 'value="Donation"', 'value="Camping area"', 'value="Pub stay"', 'value="Council park"', 'value="Council park (leased)"', 'value="Park campground"', 'value="Paid – Parks Victoria (book ahead)"', 'data-flag="self"', 'data-flag="dump"', 'data-flag="tents"', 'data-flag="showers"', "Self-contained only", "Dump point", "Suits tents", "Suits caravans", "Suits motorhomes", "> Showers<", "> Free/Donation<", "> Paid<"):
  if bit in overview: bad.append(("/", "old filter " + bit))
if 'placeholder="Search by town"' in overview: bad.append(("/", "old town placeholder"))
if "vic-towns.json" in home: bad.append(("/", "towns JSON should be lazy-loaded, not inlined"))
towns_path = os.path.join(D, "vic-towns.json")
if not os.path.isfile(towns_path): bad.append(("vic-towns.json", "missing"))
else:
  towns = json.load(open(towns_path, encoding="utf-8"))
  if not towns or any(k not in towns[0] for k in ("name", "lat", "lon", "place", "rank")): bad.append(("vic-towns.json", "shape"))
  if not any(t.get("rank") == 0 for t in towns) or not any(t.get("rank") == 1 for t in towns): bad.append(("vic-towns.json", "ranks"))
  sample = json.dumps(towns[:2], ensure_ascii=False)
  if sample and sample in home: bad.append(("/", "towns inlined"))
if 'fetch("/vic-towns.json")' not in mj or "setView" not in mj or ", 10)" not in mj: bad.append(("map.js", "town search"))
if "slice(0, 15)" not in mj: bad.append(("map.js", "nearest camps"))
for bit in ("slice(0, 12)", "ArrowDown", "aria-activedescendant", "hit-tag", 'kind === "camp"', 'replace(/[^a-z0-9]+/g, " ")', "regionName", 'window.location.assign(hit.camp.url)', 'document.createElement("a")', '[role="option"]'):
  if bit not in mj: bad.append(("map.js", "camp search " + bit))
if "openPopup" in mj or "zoomToShowLayer" in mj: bad.append(("map.js", "camp search still opens a popup"))
for flag in ("dogs", "caravans", "motorhomes", "hide-closed"):
  if f'data-flag="{flag}"' not in overview: bad.append(("/", "toggle " + flag))
if 'input[name="cat"]' in mj or 'andFlags = ["self"' in mj: bad.append(("map.js", "old filters"))
for bit in ('selected("type")', 'selected("cost")', 'data-flag="hide-closed"', 'obj.status === "closed"', '["dogs", "caravans", "motorhomes"]', "updateFilterStatus", "formatCount", "filter-count", "filter-empty", "filter-clear", "No camps match these filters", "refreshFilterButtons", "filters-open", "max-width: 640px", "aria-expanded", "invalidateSize", "filter-backdrop", "touchend"):
  if bit not in mj: bad.append(("map.js", "filter " + bit))
osm = [c for c in vic_feed if c.get("source") == "osm"]
dv = [c for c in vic_feed if c.get("source") == "datavic"]
if not osm or not dv: bad.append(("status.json", "both sources"))
pmr = next((c for c in feed["camps"] if c.get("slug") == "princess-margaret-rose-caves-lower-glenelg-np"), None)
if not pmr or pmr.get("status") != "closed" or pmr.get("source") != "osm":
  bad.append(("princess-margaret-rose-caves-lower-glenelg-np", "closed override"))
else:
  pmr_html = open(os.path.join(D, "vic", "camp", "princess-margaret-rose-caves-lower-glenelg-np", "index.html"), encoding="utf-8").read()
  note = "Please note: Princess Margaret Rose Cave Campground remains closed for assessments and upgrade works."
  src = "https://www.parks.vic.gov.au/places-to-see/parks/lower-glenelg-national-park/where-to-stay/princess-margaret-rose-cave-campground"
  if note not in pmr_html or src not in pmr_html or 'id="camp-closure"' not in pmr_html or 'class="badge closed"' not in pmr_html:
    bad.append(("princess-margaret-rose-caves-lower-glenelg-np", "closure box"))
  if (pmr.get("closure") or {}).get("desc") != note or (pmr.get("closure") or {}).get("source_url") != src:
    bad.append(("princess-margaret-rose-caves-lower-glenelg-np", "closure feed"))
closed_notes = {
  "princess-margaret-rose-caves-lower-glenelg-np": "Please note: Princess Margaret Rose Cave Campground remains closed for assessments and upgrade works.",
  "lake-catani-campground-mt-buffalo-np": "Lake Catani Campground is CLOSED for all camping from August 31st until October 30th 2026.",
  "notley-picnic-and-camping-area": "Notley Camping & Picnic Area - closed for upgrades",
  "paddys-range-state-park": "Closed For Upgrades - Paddy's Ranges Campground: closed from Wednesday 09/09/2026 until Monday 30/11/2026 while works are undertaken for campground improvements",
}
# Dated overrides drop out on their reopen day; after that the camp builds as "check" like any other.
from datetime import datetime as _dt
from zoneinfo import ZoneInfo as _Zi
MEL_TODAY = _dt.now(_Zi("Australia/Melbourne")).date().isoformat()
DATED_REOPEN = {"lake-catani-campground-mt-buffalo-np": "2026-10-31", "notley-picnic-and-camping-area": "2026-10-31", "paddys-range-state-park": "2026-11-30"}
for _slug, _reopen in DATED_REOPEN.items():
  if MEL_TODAY >= _reopen: closed_notes.pop(_slug, None)
if any(c.get("nearby_closures") for c in osm):
  bad.append(("status.json", "osm nearby closures"))
for camp in osm:
  note = closed_notes.get(camp.get("slug"))
  if note:
    if camp.get("status") != "closed" or (camp.get("closure") or {}).get("desc") != note or not (camp.get("closure") or {}).get("source_url"):
      bad.append((camp.get("slug"), "closed override"))
    else:
      page = open(os.path.join(D, "vic", "camp", camp["slug"], "index.html"), encoding="utf-8").read()
      if note not in page or 'id="camp-closure"' not in page:
        bad.append((camp.get("slug"), "closure box"))
  elif camp.get("status") != "check" or camp.get("closure"):
    bad.append((camp.get("slug"), "osm closure"))
if set(closed_notes) - {c.get("slug") for c in osm}:
  bad.append(("status.json", "missing closed override"))
if str(len(feed["camps"]) if national else len(vic_feed)) not in home: bad.append(("/", "home count"))
shown = {"call": False, "operator": False, "review": False, "confirmed": False, "max": False, "unknown": False, "tel": False, "https": False, "pub": False, "park": False, "water": False, "checked": False, "source": False, "access": False, "follow": False, "dogs": False}
PV = "Paid – Parks Victoria (book ahead)"
for camp in osm:
  page = os.path.join(D, "vic", "camp", camp["slug"], "index.html")
  if not os.path.isfile(page):
    bad.append((camp["slug"], "missing osm page")); continue
  html_page = open(page, encoding="utf-8").read()
  if "no road or track closures were found" in html_page: bad.append((camp["slug"], "false road claim"))
  if camp.get("category") == "Showground":
    if "Call first" not in html_page: bad.append((camp["slug"], "call first"))
    else: shown["call"] = True
  elif camp.get("category") == PV:
    if "Book ahead with Parks Victoria" not in html_page or f"Type: {PV}" not in html_page or ("13 1963" not in html_page and 'href="tel:' not in html_page):
      bad.append((camp["slug"], "parks victoria label"))
    else: shown["park"] = True
  elif "Conditions: check with operator" not in html_page:
    bad.append((camp["slug"], "operator conditions"))
  else:
    shown["operator"] = True
  if camp.get("category") == "Pub stay":
    if "Pub stay" not in html_page: bad.append((camp["slug"], "pub stay"))
    else: shown["pub"] = True
  if camp.get("needs_review"):
    if "Unverified, help us confirm" not in html_page or f'/report/?camp={camp["slug"]}' not in html_page:
      bad.append((camp["slug"], "unverified"))
    else:
      shown["review"] = True
  elif "Unverified, help us confirm" in html_page:
    bad.append((camp["slug"], "confirmed still unverified"))
  else:
    shown["confirmed"] = True
  if "Max stay:" not in html_page: bad.append((camp["slug"], "max stay"))
  else: shown["max"] = True
  if re.search(r"(?:Dogs|Dump point|Showers|Tents|Caravans|Motorhomes|Self-contained only): Unknown", html_page):
    bad.append((camp["slug"], "unknown facility row"))
  if "Other facilities not yet confirmed. Know this spot?" in html_page: shown["unknown"] = True
  if 'href="tel:' in html_page: shown["tel"] = True
  if ">Website</a>" in html_page: shown["https"] = True
  if "Water tap:" in html_page: shown["water"] = True
  if "Checked against official source," in html_page: shown["checked"] = True
  if ">official source</a>" in html_page: shown["source"] = True
  if "4WD (dry weather)" in html_page: shown["access"] = True
  if "Follow signs on site" in html_page: shown["follow"] = True
  if "Dogs: on lead" in html_page or "Dogs: yes (on lead)" in html_page: shown["dogs"] = True
for key in shown:
  if not shown[key]: bad.append(("osm pages", "missing example of " + key))
for r, _, fs in os.walk(D):
  for f in fs:
    if "osm-camps" in f: bad.append((f, "combined dataset published"))
if "osm-camps-vic" in home or "osm-camps-vic" in about: bad.append(("download", "combined dataset linked"))
import classify, towns as townmod, build_osm
allowed = {"free", "donation", "showground", "council_park", "council_park_leased", "rest_area"}
curated = json.load(open(os.path.join(root, "data", "osm-camps-vic.json"), encoding="utf-8"))
curated_sites = curated["sites"] if isinstance(curated, dict) else curated
corr_path = os.path.join(root, "data", "manual-corrections.json")
corrections_doc = build_osm.load_corrections(corr_path)
corrected_ids = set(corrections_doc) if isinstance(corrections_doc, dict) else set()
# The Monday refresh writes the extract after corrections, so hand-checked
# park camps and pub stays are already in the file. Guard the uncorrected rows.
# Rows the build quarantined (see scripts/quarantine.py) are logged per camp instead of
# failing every page: a published one kept its last good category, a pending one is off the site.
_quarantine = (feed.get("quarantine") or {}).get("camps") or []
_q_vic_ids = {q.get("id") for q in _quarantine if q.get("state") == "vic"}
_q_vic_pending = {q.get("id") for q in _quarantine if q.get("state") == "vic" and q.get("status") == "pending"}
fresh = [s for s in curated_sites if s.get("osm_id") not in corrected_ids and s.get("osm_id") not in _q_vic_ids]
if set(s.get("category") for s in fresh) - allowed: bad.append(("osm data", "category outside the six"))
merged = build_osm.apply_corrections(curated_sites, corrections_doc)
named = [s for s in merged if re.search(r"[A-Za-z0-9]", (s.get("name") or ""))]
border_dupes = {"hinches-beach-campsite", "paradise-beach-campsite", "sandy-beach-campsite", "top-end-beach-campsite", "willis-campground-w198711455"}
if border_dupes & {c.get("slug") for c in osm}: bad.append(("osm", "border duplicate kept"))
_named_live = [c for c in named if c.get("osm_id") not in _q_vic_pending]
if len(_named_live) - len(osm) != len(border_dupes): bad.append(("osm", f"built {len(osm)} overlay {len(_named_live)}"))
# Victorian OSM category baselines as of the 24 Nov 2026 refresh (162ad73 / PR #90).
# Earlier exact-count updates, each data drift rather than a code change:
# Free 1096 -> 1095: weekly OSM refresh 862df30 (10 Nov 2026) dropped one free VIC camp.
# Showground 40 -> 39, Donation 11 -> 12: OSM refresh 28825196 (17 Nov 2026) reclassified Merino Showgrounds as a donation reserve.
# Free 1095 -> 1094, Donation 12 -> 13: OSM refresh 162ad73 (24 Nov 2026) reclassified Piangil Rest Area as a donation site.
# These are not exact equality checks. Ordinary weekly OSM drift must not break the
# build. Every published camp must use a label in OSM_VIC_COUNTS; the Victorian OSM
# total must stay within ±2% of OSM_VIC_TOTAL; and no single category may move by
# more than max(5% of its baseline, 10 camps).
OSM_VIC_COUNTS = {"Free": 1094, "Camping area": 5, "Council park": 76, "Showground": 39, "Paid – Parks Victoria (book ahead)": 55, "Rest area": 24, "Donation": 13, "Pub stay": 6, "Council park (leased)": 8}
OSM_VIC_TOTAL = 1320  # sum of OSM_VIC_COUNTS
labels = {c.get("category") for c in osm}
if labels - set(OSM_VIC_COUNTS): bad.append(("osm", labels))
got_counts = {}
for camp in osm: got_counts[camp.get("category")] = got_counts.get(camp.get("category"), 0) + 1
if abs(len(osm) - OSM_VIC_TOTAL) > OSM_VIC_TOTAL * 0.02:
  bad.append(("osm", "total", len(osm), OSM_VIC_TOTAL))
for label, baseline in OSM_VIC_COUNTS.items():
  got = got_counts.get(label, 0)
  if abs(got - baseline) > max(baseline * 0.05, 10):
    bad.append(("osm", label, got, baseline))
if sum(1 for c in osm if c.get("needs_review")) != sum(1 for c in osm if c.get("needs_review") is True): bad.append(("osm", "review flag"))
if not any(c.get("needs_review") is False for c in osm): bad.append(("osm", "no confirmed sites"))
if any(classify.CHAIN.search(s.get("name") or "") for s in fresh): bad.append(("osm data", "chain name kept"))
def _still_excluded(name):
  checked = name or ""
  if re.search(r"(?i)camp", checked): checked = re.sub(r"(?i)picnic", "", checked)
  return classify.EXCL.search(checked)
if any(_still_excluded(s.get("name") or "") for s in fresh): bad.append(("osm data", "hiker or group name kept"))
show = classify.decide({"name": "Echuca Showgrounds"})
if not show or show["category"] != "showground" or show["label"] != "call first" or not show["needs_review"]: bad.append(("classify", "showground"))
if (classify.decide({"tourism": "camp_site", "fee": "no", "name": "Apex"}) or {}).get("category") != "free": bad.append(("classify", "free"))
if (classify.decide({"tourism": "camp_site", "fee": "donation", "name": "Mill"}) or {}).get("category") != "donation": bad.append(("classify", "donation"))
council = classify.decide({"tourism": "caravan_site", "operator": "Campaspe Shire Council", "fee": "no", "name": "Park"})
if not council or council["category"] != "council_park": bad.append(("classify", "council"))
leased = classify.decide({"tourism": "caravan_site", "name": "Marlo Caravan Park"})
if not leased or leased["category"] != "council_park_leased" or not leased["needs_review"]: bad.append(("classify", "leased"))
rest = classify.decide({"highway": "rest_area", "camping": "yes", "name": "Night Rest Area"})
if not rest or rest["category"] != "rest_area": bad.append(("classify", "rest"))
if classify.decide({"highway": "rest_area", "name": "Day use"}): bad.append(("classify", "day rest area"))
if classify.decide({"tourism": "camp_site", "name": ""}): bad.append(("classify", "unnamed"))
if classify.decide({"tourism": "camp_site", "name": "."}): bad.append(("classify", "dot name"))
if classify.decide({"tourism": "camp_site", "name": "Quiet", "access": "private"}): bad.append(("classify", "private"))
if classify.decide({"tourism": "camp_site", "name": "Old", "disused": "yes"}): bad.append(("classify", "disused"))
if classify.decide({"tourism": "camp_site", "name": "Mount Thackeray Hiker Camp"}): bad.append(("classify", "hiker"))
if classify.decide({"tourism": "camp_site", "name": "Stoney Creek Group Camping Area"}): bad.append(("classify", "group"))
if classify.decide({"tourism": "camp_site", "name": "1st Camberwell Scout Camp"}): bad.append(("classify", "scout"))
picnic_camp = classify.decide({"tourism": "camp_site", "fee": "no", "name": "Kurth Kiln Camping and Picnic"})
if not picnic_camp or picnic_camp["category"] != "free": bad.append(("classify", "picnic camp"))
if classify.decide({"tourism": "camp_site", "fee": "no", "name": "Riverside Picnic Area"}): bad.append(("classify", "picnic only"))
if classify.decide({"tourism": "camp_site", "name": "Scout Picnic Camp"}): bad.append(("classify", "scout picnic"))
if classify.decide({"tourism": "caravan_site", "name": "Discovery Parks Melbourne", "brand": "Discovery"}): bad.append(("classify", "chain"))
if classify.decide({"tourism": "caravan_site", "name": "BIG4 Bendigo Park Lane"}): bad.append(("classify", "big4"))
if classify.decide({"tourism": "caravan_site", "name": "Hamilton Caravan Park"}): bad.append(("classify", "commercial"))
unknown = classify.decide({"tourism": "camp_site", "name": "Border RA"})
if not unknown or unknown["category"] != "free" or not unknown["needs_review"] or unknown["dogs"] != "unknown": bad.append(("classify", "unconfirmed free"))
if classify.decide({"tourism": "camp_site", "name": "Paid Camp", "fee": "yes"}): bad.append(("classify", "paid other"))
if townmod.place_rank({"place": "town", "name": "Bendigo"}) != 0 or townmod.place_rank({"place": "locality", "name": "X"}) != 1: bad.append(("towns", "rank"))
if townmod.place_rank({"place": "isolated_dwelling", "name": "X"}) is not None: bad.append(("towns", "skip"))
before = os.path.getmtime(corr_path)
corrections = json.load(open(corr_path, encoding="utf-8"))
# Shape and ranges, not exact counts: every hand-checked batch adds or excludes rows, so an exact
# count fails the build the day the data legitimately changes. The wide bands still catch a
# truncated or emptied file; the per-row checks below hold at any size.
if not isinstance(corrections, dict) or not (1000 <= len(corrections) <= 6000) or "drop" in corrections or "overrides" in corrections:
  bad.append(("corrections", "shape", len(corrections) if isinstance(corrections, dict) else None))
if not all(isinstance(v, dict) for v in corrections.values()): bad.append(("corrections", "row shape"))
_excl_n = sum(1 for v in corrections.values() if isinstance(v, dict) and v.get("exclude"))
if not (len(corrections) * 0.05 <= _excl_n <= len(corrections) * 0.5): bad.append(("corrections", "exclusions", _excl_n, len(corrections)))
if corrections.get("w1474028458", {}).get("exclude") is not True or "no-private-caravan-parks" not in str(corrections.get("w1474028458", {}).get("exclude_reason")):
  bad.append(("corrections", "browns water holes"))
if corrections.get("w204763505", {}).get("name") != "Wye River Beachfront Campground":
  bad.append(("corrections", "wye river way"))
_new_rows = [v for k, v in corrections.items() if str(k).startswith("new:") and isinstance(v, dict) and not v.get("exclude")]
if len(_new_rows) < 200 or any("lat" not in v or "lon" not in v for v in _new_rows):
  bad.append(("corrections", "new sites", len(_new_rows)))
for _key, _name in (
  ("new:cubbys-camp-cobboboonee-forest-park", "Cubby's Camp"),
  ("new:cut-out-camp-cobboboonee-national-park", "Cut-Out Camp"),
  ("new:stockyard-campground-wilsons-promontory-national-park", "Stockyard Campground"),
  ("n1808392132", "Surry Ridge Campground"),
):
  _row = corrections.get(_key) or {}
  if _row.get("name") != _name or _row.get("exclude") or "lat" not in _row or "lon" not in _row:
    bad.append(("corrections", _key))
  if str(_row.get("label") or "").lower() == "no rating":
    bad.append(("corrections", "no rating", _key))
  if not (_row.get("closed_override") or {}).get("wording"):
    bad.append(("corrections", "missing closure", _key))
_otoole_corr = corrections.get("n3900592581") or {}
if _otoole_corr.get("closed_override"):
  bad.append(("corrections", "otoole still has a closed override"))
if "This closure may have ended" not in str(_otoole_corr.get("condition_note") or ""):
  bad.append(("corrections", "otoole unclear wording"))
if not (corrections.get("n1490233468") or {}).get("closed_override"):
  bad.append(("corrections", "fortress override"))
import facts
if facts.melbourne_iso("2026-12-23T13:00:00Z") != "2026-12-24": bad.append(("facts", "ingrams reopen"))
if facts.melbourne_iso("2027-01-31T13:00:00Z") != "2027-02-01": bad.append(("facts", "pine start"))
if facts.melbourne_iso("2027-05-27T14:00:00Z") != "2027-05-28": bad.append(("facts", "pine reopen"))
if facts.melbourne_iso("2027-03-04T13:00:00Z") != "2027-03-05": bad.append(("facts", "island reopen"))
if facts.melbourne_iso("2026-12-17T13:00:00Z") != "2026-12-18": bad.append(("facts", "parkers reopen"))
if facts.melbourne_iso("2026-04-29T14:00:00Z") != "2026-04-30": bad.append(("facts", "ingrams start"))
if facts.melbourne_iso("2026-12-24") != "2026-12-24": bad.append(("facts", "date only"))
if facts.melbourne_iso("2026-10-26T00:00:00Z") != "2026-10-26": bad.append(("facts", "midnight utc"))
vic_state = states.by_slug("vic")
for lon, lat, expect in (
    (145.919769, -37.117335, "high-country"),
    (145.978398, -37.138147, "high-country"),
    (145.986529, -37.142244, "high-country"),
    (145.963204, -37.125222, "high-country"),
    (145.980006, -37.138937, "high-country"),
    (145.968092, -37.264264, "high-country"),
    (145.857745, -37.140024, "high-country"),
    (145.84056, -37.17667, "high-country"),
    (146.306821, -37.944886, "gippsland"),
    (146.4, -37.98, "gippsland"),
    (145.98, -36.55, "gippsland"),
):
    got = states.region_id(vic_state, lon, lat)
    if got != expect: bad.append(("regions", f"{lon},{lat} {got}"))
vic_js = states.js_region_function(vic_state)
if "lon >= 145.89 && lon < 146.0 && lat > -37.4 && lat < -37.05" not in vic_js: bad.append(("regions", "eildon js"))
if "lon >= 145.83 && lon < 145.89 && lat > -37.2 && lat < -37.1" not in vic_js: bad.append(("regions", "fraser js"))
if facts.override_expired("2026-10-25", "2026-10-26") is not True: bad.append(("facts", "expired until"))
if facts.override_expired("2026-10-26", "2026-10-26") or facts.override_expired("2026-10-30", "2026-10-26") or facts.override_expired("", "2026-10-26"):
  bad.append(("facts", "until still current"))
build_src = open(os.path.join(root, "scripts", "build.py"), encoding="utf-8").read()
if "statecfg.enabled" not in build_src: bad.append(("build.py", "enabled states"))
# Home-screen shortcut: the sticky freshness bar must not cover the state menu.
_fresh_z = re.search(r"html\.standalone \.freshness\{([^}]*)\}", build_src)
_menu_z = re.search(r"\.state-menu\{([^}]*)\}", build_src)
def _z_index(rule):
  found = re.search(r"z-index:\s*(\d+)", rule or "")
  return int(found.group(1)) if found else -1
_fresh_zi = _z_index(_fresh_z.group(1) if _fresh_z else "")
_menu_zi = _z_index(_menu_z.group(1) if _menu_z else "")
if _fresh_zi < 0 or _menu_zi <= _fresh_zi:
  bad.append(("build.py", "state menu under standalone freshness bar"))
nsw = states.by_slug("nsw")
if not nsw.get("enabled"): bad.append(("states", "nsw enabled"))
nsw_hooks = {
    "npws_visitor_areas": "https://mapprod2.environment.nsw.gov.au/arcgis/rest/services/Assets/AMS_Assets/FeatureServer/24",
    "npws_alerts_api": "https://api-prd.nswparks.cloud/api/v1/AlertsClosures/alerts/AD1E62CD-1182-456A-9397-EB08FF3EC793",
    "npws_alerts_rss": "https://www.nationalparks.nsw.gov.au/api/rssfeed/get",
    "rfs_fdr": "https://www.rfs.nsw.gov.au/feeds/fdrToban.xml",
}
for hook, url in nsw_hooks.items():
    if ((nsw.get("sources") or {}).get(hook) or {}).get("url") != url: bad.append(("states", hook))
    if url in build_src: bad.append(("build.py", "fetches " + hook))
if "nsw_conditions" not in build_src or "fetch_text" not in build_src: bad.append(("build.py", "nsw conditions"))
import nsw_conditions as nswcond
_square = {"title": "Test National Park", "title_norm": "test national park", "name_norm": "test", "abbrev": "np", "prep": nswcond._prepare([[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]])}
if not nswcond._contains(_square["prep"], 0.5, 0.5) or nswcond._contains(_square["prep"], 2, 2): bad.append(("nsw", "point in polygon"))
_rss = """<?xml version="1.0"?><rss><channel>
<item><title>Test National Park</title><link>https://www.nationalparks.nsw.gov.au/visit-a-park/parks/test/local-alerts</link>
<category>Closed parks</category><description>&lt;strong&gt;Closed parks: Test National Park closed&lt;/strong&gt;&lt;br/&gt;Test National Park is closed to the public.</description></item>
<item><title>Kinchega National Park</title><link>https://www.nationalparks.nsw.gov.au/visit-a-park/parks/kinchega/local-alerts</link>
<category>Closed parks</category><description>&lt;strong&gt;Closed parks: No Solid Fuel Fires in Kinchega National Park&lt;/strong&gt;&lt;br/&gt;A park fire ban is in place. Solid fuel fires are prohibited.</description></item>
<item><title>Bournda National Park</title><link>https://www.nationalparks.nsw.gov.au/visit-a-park/parks/bournda/local-alerts</link>
<category>Closed areas</category><description>&lt;strong&gt;Closed areas: Hobart Beach Campground Closure&lt;/strong&gt;&lt;br/&gt;Hobart Beach Campground is closed from Sunday.</description></item>
<item><title>Murray Valley National Park</title><link>https://www.nationalparks.nsw.gov.au/visit-a-park/parks/murray/local-alerts</link>
<category>Closed areas</category><description>&lt;strong&gt;Closed areas: Millewa Campgrounds CLOSED due to flooding&lt;/strong&gt;Millewa National Park campgrounds are CLOSED:&lt;ul&gt;&lt;li&gt;Wire Fence Landing campground&lt;/li&gt;&lt;/ul&gt;Millewa National Park campgrounds are OPEN:&lt;ul&gt;&lt;li&gt;McLaurens campground&lt;/li&gt;&lt;/ul&gt;</description></item>
</channel></rss>"""
_items = nswcond.parse_rss(_rss)
def _reserve(title, code):
    label = nswcond.TYPE_LABEL[code]
    name = title[: -len(label)].strip()
    return {"title": title, "title_norm": nswcond.norm(title), "name_norm": nswcond.norm(name), "abbrev": nswcond.BULLET_ABBREV.get(code, "")}
_by = {item["title"]: item for item in _items}
if not nswcond.closure_for(_reserve("Test National Park", "NP"), "Any Camp", _by["Test National Park"]): bad.append(("alerts", "whole park"))
if nswcond.closure_for(_reserve("Kinchega National Park", "NP"), "Any Camp", _by["Kinchega National Park"]): bad.append(("alerts", "fire ban closed"))
if not nswcond.closure_for(_reserve("Bournda National Park", "NP"), "Hobart Beach Campground", _by["Bournda National Park"]): bad.append(("alerts", "named camp"))
if nswcond.closure_for(_reserve("Bournda National Park", "NP"), "Other Campground", _by["Bournda National Park"]): bad.append(("alerts", "other camp"))
_millewa = _reserve("Millewa National Park", "NP")
_index = nswcond.index_closures([_by["Murray Valley National Park"]], [_millewa, _reserve("Murray Valley National Park", "NP")])
if not nswcond.lookup_closure(_index, _millewa, "Wire Fence Landing Campground"): bad.append(("alerts", "named in another park"))
if nswcond.lookup_closure(_index, _millewa, "McLaurens Campground"): bad.append(("alerts", "open list"))
_when = __import__("datetime").datetime(2026, 10, 29, 8, 0, tzinfo=facts.MELBOURNE)
def _dated_item(title, description):
    return nswcond.parse_rss(
        '<?xml version="1.0"?><rss><channel><item><title>' + title + '</title>'
        '<link>https://www.nationalparks.nsw.gov.au/visit-a-park/parks/example/local-alerts</link>'
        '<description>' + description + '</description></item></channel></rss>'
    )[0]
_mero = _dated_item("Meroo National Park",
    "&lt;strong&gt;Closed areas: Meroo Head campground closed&lt;/strong&gt;&lt;br/&gt;"
    "Some parts of this park are closed from Monday 2 November to Friday 6 November 2026."
    "&lt;ul&gt;&lt;li&gt;Meroo Head campground&lt;/li&gt;&lt;/ul&gt;")
_mero_hit = nswcond.closure_for(_reserve("Meroo National Park", "NP"), "Meroo Head campground", _mero, _when)
if not _mero_hit or _mero_hit.get("kind") != "upcoming" or _mero_hit.get("start") != "2026-11-02" or _mero_hit.get("reopen") != "2026-11-07":
    bad.append(("alerts", "meroo upcoming " + str(_mero_hit)))
_barokee = _dated_item("Cathedral Rock National Park",
    "&lt;strong&gt;Closed areas: Barokee Campground Closed Due to Maintenance&lt;/strong&gt;&lt;br/&gt;"
    "Barokee Campground will be closed from 10am Monday 13 April to 10am Wednesday 30 June 2027 for maintenance.")
_barokee_hit = nswcond.closure_for(_reserve("Cathedral Rock National Park", "NP"), "Barokee campground", _barokee, _when)
# The end date prints 2027, so the yearless start stays 13 April 2027 and is upcoming.
# A weekday does not pull that start back to Monday 13 April 2026.
if not _barokee_hit or _barokee_hit.get("kind") != "upcoming" or _barokee_hit.get("start") != "2027-04-13" or _barokee_hit.get("reopen") != "2027-06-30":
    bad.append(("alerts", "barokee future start " + str(_barokee_hit)))
_barokee_now = nswcond.closure_timing(
    "Barokee Campground will be closed from 10am Monday 13 April to 10am Wednesday 30 June 2027 for maintenance.",
    __import__("datetime").datetime(2026, 12, 30, 8, 0, tzinfo=facts.MELBOURNE))
if _barokee_now.get("kind") != "upcoming" or _barokee_now.get("start") != "2027-04-13":
    bad.append(("alerts", "barokee december " + str(_barokee_now)))
for _tok, _yr, _want in (("Monday 13 April", 2027, 2026), ("Saturday 7 November", 2026, 2026), ("Friday 1 January", 2026, 2027), ("13 April", 2027, 2027)):
    if nswcond._weekday_year(nswcond._date_tokens(_tok)[0], _yr) != _want: bad.append(("alerts", "weekday year " + _tok))
# The NPWS alerts API (the JSON the NPWS alerts pages load), in its own shape.
def _api_alert(kind, title, desc, where, locs, start="2026-10-01T00:00:00", end="2026-11-20T00:00:00", status="Active"):
    return {"Type": kind, "AlertStatus": status, "Title": title, "Description": desc, "LocationDetail": "**Where:** " + where,
            "LastModifiedDate": "2026-10-29T01:00:00", "AlertDateTimes": [{"StartDateTimeUtc": start, "EndDateTimeUtc": end}],
            "Locations": [{"Type": t, "Name": n, "EntireArea": ea, "LocationImpact": f"**Impact on {n}:** {imp}", "Url": "/visit-a-park/parks/" + n.lower().replace(" ", "-"), "ContentDataFeedItemId": cid} for t, n, ea, imp, cid in locs]}
_api = json.dumps({"AlertsMeta": {"LocationAlerts": [
    {"ContentDataFeedItemId": "c1", "Name": "Alpha campground", "Type": "Campground", "ParentName": "Alpha National Park"},
    {"ContentDataFeedItemId": "c2", "Name": "Gamma campground", "Type": "Campground", "ParentName": "Gamma National Park"},
    {"ContentDataFeedItemId": "c3", "Name": "Delta campground", "Type": "Campground"},
]}, "Alerts": [
    _api_alert("Closure", "Closure due to flooding", "The park is closed due to flooding.", "All parts of [Beta National Park](/x)",
               [("Park", "Beta National Park", True, "All parts are closed.", "p1")]),
    _api_alert("Closure", "Campground closed", "Alpha campground is closed for works. All other areas in Alpha National Park will remain open.", "Some parts of [Alpha National Park](/x)",
               [("Campground", "Alpha campground", True, "All parts are closed.", "c1")]),
    _api_alert("Closure", "Weekday closures", "Gamma campground will be open from Friday to Sunday each week.", "Some parts of Gamma National Park",
               [("Campground", "Gamma campground", True, "All parts are closed.", "c2")]),
    _api_alert("Closure", "Caves closed", "The caves are closed.", "Some parts of [Kappa National Park](/x). Only applies to: caves",
               [("Park", "Kappa National Park", True, "All parts are closed.", "p4")]),
    _api_alert("NPWS fire ban", "NPWS fire ban", "A park fire ban is in place.", "All parts of [Beta National Park](/x) and [Alpha National Park](/y)",
               [("Park", "Beta National Park", True, "All parts are affected.", "p1"), ("Park", "Alpha National Park", True, "All parts are affected.", "p5")]),
]}).encode()
_api_items, _api_newest = nswcond.parse_api(_api)
_api_by = {it["title"]: it for it in _api_items}
if not _api_newest or _api_newest.isoformat() != "2026-10-29T12:00:00+11:00": bad.append(("alerts api", "newest " + str(_api_newest)))
_api_when = __import__("datetime").datetime(2026, 10, 30, 12, tzinfo=facts.MELBOURNE)
_beta = nswcond.closure_for(_reserve("Beta National Park", "NP"), "Any campground", _api_by.get("Beta National Park") or {"sections": [], "link": ""}, _api_when)
if not _beta or _beta.get("kind") != "current": bad.append(("alerts api", "whole park " + str(_beta)))
_alpha_idx = nswcond.index_closures(_api_items, [_reserve("Alpha National Park", "NP")])
if not nswcond.lookup_closure(_alpha_idx, _reserve("Alpha National Park", "NP"), "Alpha campground", _api_when): bad.append(("alerts api", "campground all parts closed"))
if nswcond.lookup_closure(_alpha_idx, _reserve("Alpha National Park", "NP"), "Other campground", _api_when): bad.append(("alerts api", "campground closure spread to the park"))
_gamma_idx = nswcond.index_closures(_api_items, [_reserve("Gamma National Park", "NP")])
if nswcond.lookup_closure(_gamma_idx, _reserve("Gamma National Park", "NP"), "Gamma campground", _api_when): bad.append(("alerts api", "open part days read as closed"))
_kappa_idx = nswcond.index_closures(_api_items, [_reserve("Kappa National Park", "NP")])
if nswcond.lookup_closure(_kappa_idx, _reserve("Kappa National Park", "NP"), "Kappa campground", _api_when): bad.append(("alerts api", "some parts read as whole park"))
_ban = [(h, b) for h, b in (_api_by.get("Alpha National Park") or {}).get("sections", []) if h.startswith("Fire bans")]
if not _ban or not nswcond.section_applies(_ban[0][0], _ban[0][1], _reserve("Alpha National Park", "NP"), "Alpha campground") or "Closed from" in _ban[0][1]:
    bad.append(("alerts api", "fire ban note " + str(_ban)))
_water = _dated_item("Kosciuszko National Park",
    "&lt;strong&gt;Closed areas: Blue Waterholes campground closed for upgrade work&lt;/strong&gt;&lt;br/&gt;"
    "Blue Waterholes campground is closed until Friday 27th November 2026 for significant upgrades.")
_water_hit = nswcond.closure_for(_reserve("Kosciuszko National Park", "NP"), "Blue Water Holes campground", _water, _when)
if not _water_hit or _water_hit.get("kind") != "current":
    bad.append(("alerts", "blue water holes " + str(_water_hit)))
_perkins = _dated_item("Kosciuszko National Park",
    "&lt;strong&gt;Closed areas: No access to Perkins Flat campground&lt;/strong&gt;&lt;br/&gt;"
    "Long Plain Road is closed. There will be no access to Perkins Flat campground.")
if not nswcond.closure_for(_reserve("Kosciuszko National Park", "NP"), "Perkins Flat campground", _perkins, _when):
    bad.append(("alerts", "perkins access"))
_gulpa = _dated_item("Murray Valley National Park",
    "&lt;strong&gt;Closed areas: Gulpa Island National Park Campgrounds CLOSED due to flooding&lt;/strong&gt;"
    "The following campgrounds are CLOSED until 2 November:&lt;ul&gt;"
    "&lt;li&gt;Taylors Bridge campground&lt;/li&gt;&lt;li&gt;Langmans campground&lt;/li&gt;&lt;li&gt;Cod campground&lt;/li&gt;&lt;/ul&gt;")
_gulpa_reserves = [_reserve("Murray Valley National Park", "NP"), _reserve("Gulpa Island National Park", "NP")]
_gulpa_index = nswcond.index_closures([_gulpa], _gulpa_reserves)
for _camp in ("Taylors Bridge campground", "Langmans campground", "Cod campground"):
    _hit = nswcond.lookup_closure(_gulpa_index, _gulpa_reserves[0], _camp, _when)
    if not _hit or _hit.get("kind") != "current":
        bad.append(("alerts", "gulpa " + _camp))
if nswcond.lookup_closure(_gulpa_index, _gulpa_reserves[0], "Cod Hole campground", _when):
    bad.append(("alerts", "cod hole"))
_aerial = _dated_item("Nadgee Nature Reserve",
    "&lt;strong&gt;Closed areas: Parks closed for aerial shooting for feral animal control&lt;/strong&gt;"
    "The following parks will be closed from 2pm on Sunday 25th October until 10am on Saturday 31st October 2026:"
    "&lt;ul&gt;&lt;li&gt;Beowa National Park (Green Cape area), including Light to Light walk, Bittangabee campground, Mowarry campground, and Saltwater Creek campgrounds&lt;/li&gt;"
    "&lt;li&gt;Nadgee Nature Reserve (including Nadgee Wilderness Walk)&lt;/li&gt;&lt;/ul&gt;")
_nadgee = _reserve("Nadgee Nature Reserve", "NR")
_beowa = _reserve("Beowa National Park", "NP")
_air_index = nswcond.index_closures([_aerial], [_nadgee, _beowa])
if nswcond.lookup_closure(_air_index, _nadgee, "Newtons Beach camp", _when):
    bad.append(("alerts", "newtons closed"))
_bitt = nswcond.lookup_closure(_air_index, _beowa, "Bittangabee campground", _when)
if not _bitt or _bitt.get("kind") != "current":
    bad.append(("alerts", "bittangabee " + str(_bitt)))
_air_heading, _air_body = _aerial["sections"][0]
if nswcond.section_applies(_air_heading, _air_body, _nadgee, "Newtons Beach camp"):
    bad.append(("alerts", "newtons note"))
if not nswcond.section_applies(_air_heading, _air_body, _beowa, "Bittangabee campground"):
    bad.append(("alerts", "bittangabee note"))
_dt = __import__("datetime").datetime
if nswcond.lookup_closure(_air_index, _beowa, "Bittangabee campground", _dt(2026, 10, 31, 10, 30, tzinfo=facts.MELBOURNE)):
    bad.append(("alerts", "bittangabee after 10am 31 Oct"))
_wtb = _dated_item("Myall Lakes National Park",
    "&lt;strong&gt;Closed areas: White Tree Bay campground closed due to flood repairs&lt;/strong&gt;&lt;br/&gt;"
    "White Tree Bay campground in Myall Lakes National Park remains temporarily closed due to damaged amenities from flood impact.")
_myall = _reserve("Myall Lakes National Park", "NP")
_wtb_index = nswcond.index_closures([_wtb], [_myall])
_wtb_hit = nswcond.lookup_closure(_wtb_index, _myall, "White Tree Bay campground", _when)
if not _wtb_hit or _wtb_hit.get("kind") != "current":
    bad.append(("alerts", "white tree bay " + str(_wtb_hit)))
if nswcond.lookup_closure(_wtb_index, _myall, "Mungo Brush campground", _when):
    bad.append(("alerts", "white tree bay other camp"))
_wtb_head = _dated_item("Myall Lakes National Park",
    "&lt;strong&gt;Closed areas: White Tree Bay campground closed due to flood repairs&lt;/strong&gt;&lt;br/&gt;"
    "Repairs are under way after flood damage.")
if not nswcond.lookup_closure(nswcond.index_closures([_wtb_head], [_myall]), _myall, "White Tree Bay campground", _when):
    bad.append(("alerts", "closed heading"))
_4wd = _dated_item("Myall Lakes National Park",
    "&lt;strong&gt;Closed areas: Mungo Beach campground closed to 4WD vehicles&lt;/strong&gt;&lt;br/&gt;"
    "Vehicles can not drive on the beach.")
if nswcond.lookup_closure(nswcond.index_closures([_4wd], [_myall]), _myall, "Mungo Beach campground", _when):
    bad.append(("alerts", "closed to 4wd"))
if nswcond._CLOSED_SENTENCE.search("Mungo Brush campground is partially closed for works"):
    bad.append(("alerts", "partially closed"))
_berlang = _dated_item("Deua National Park",
    "&lt;strong&gt;Closed areas: Berlang campground closed for pest control&lt;/strong&gt;&lt;br/&gt;"
    "Berlang campground will be closed to the public from 2pm Sunday 1st November until 10am Saturday 7th November 2026.")
_deua = _reserve("Deua National Park", "NP")
_berlang_index = nswcond.index_closures([_berlang], [_deua])
_b1 = nswcond.lookup_closure(_berlang_index, _deua, "Berlang campground", _dt(2026, 11, 1, 13, 0, tzinfo=facts.MELBOURNE))
_b2 = nswcond.lookup_closure(_berlang_index, _deua, "Berlang campground", _dt(2026, 11, 1, 14, 30, tzinfo=facts.MELBOURNE))
if not _b1 or _b1.get("kind") != "upcoming" or not _b2 or _b2.get("kind") != "current":
    bad.append(("alerts", "berlang flip " + str(_b1) + " " + str(_b2)))
_willows = _dated_item("Yanga State Conservation Area",
    "&lt;strong&gt;Closed areas: Campground closures&lt;/strong&gt;"
    "Campgrounds will be closed as follows;&lt;ul&gt;&lt;li&gt;Willows Picnic area &amp; Campground - CLOSED 15 – 25 October for aerial shooting operations&lt;/li&gt;&lt;/ul&gt;")
if nswcond.closure_for(_reserve("Yanga State Conservation Area", "SC"), "Willows campground", _willows, _when):
    bad.append(("alerts", "willows expired"))
_thredbo = _dated_item("Kosciuszko National Park",
    "&lt;strong&gt;Closed areas: Thredbo Diggings Campground Post-Winter Closures&lt;/strong&gt;"
    "Thredbo Diggings Campground is closed for post-winter maintenance from Monday 12 October 2026 to Saturday 31 October 2026.")
_thredbo_hit = nswcond.closure_for(_reserve("Kosciuszko National Park", "NP"), "Thredbo Diggings campground", _thredbo, _when)
if not _thredbo_hit or _thredbo_hit.get("reopen") != "2026-11-01":
    bad.append(("alerts", "thredbo " + str(_thredbo_hit)))
# "to Saturday 31 October" is inclusive; "until 10am Saturday 31 October" is compared with the clock.
_kos = _reserve("Kosciuszko National Park", "NP")
for _at, _want in (((10, 31, 0, 17), "current"), ((10, 31, 23, 59), "current"), ((11, 1, 0, 0), None)):
    _h = nswcond.closure_for(_kos, "Thredbo Diggings campground", _thredbo, _dt(2026, _at[0], _at[1], _at[2], _at[3], tzinfo=facts.MELBOURNE))
    if (_h or {}).get("kind") != _want:
        bad.append(("alerts", "thredbo inclusive " + str(_at) + " " + str(_h)))
_beowa_item = _dated_item("Beowa National Park",
    "&lt;strong&gt;Closed areas: Parks closed for aerial shooting for feral animal control&lt;/strong&gt;&lt;br/&gt;"
    "The following parks, reserves and areas will be closed from 2pm on Sunday 25th October until 10am on Saturday 31st October 2026 for a pest management program:"
    "&lt;ul&gt;&lt;li&gt;Beowa National Park (Green Cape area), including Light to Light walk, Bittangabee campground, Mowarry campground, and Saltwater Creek campgrounds and&lt;/li&gt;&lt;/ul&gt;")
for _camp in ("Bittangabee campground", "Mowarry campground", "Saltwater Creek campground"):
    for _at, _want in (((31, 0, 17), "current"), ((31, 9, 59), "current"), ((31, 10, 0), None)):
        _h = nswcond.closure_for(_reserve("Beowa National Park", "NP"), _camp, _beowa_item, _dt(2026, 10, _at[0], _at[1], _at[2], tzinfo=facts.MELBOURNE))
        if (_h or {}).get("kind") != _want:
            bad.append(("alerts", "beowa 10am " + _camp + " " + str(_at) + " " + str(_h)))
_toor = _dated_item("Morton National Park",
    "&lt;strong&gt;Closed areas: Toorooroo campground closed due to damage&lt;/strong&gt;&lt;br/&gt;"
    "Toorooroo campground is closed due to fire and flood damage. Please check back for updates.")
if (nswcond.closure_for(_reserve("Morton National Park", "NP"), "Yalwal/Toorooroo campground", _toor, _when) or {}).get("kind") != "current":
    bad.append(("alerts", "toorooroo slash name"))
for _camp_name, _piece, _want in (("Bandahngan (Tooloom Falls) campground", "Tooloom Falls campground", True),
                                  ("Black Rocks - Booroora campground", "Booroora campground", True),
                                  ("Black Rocks - Booroora campground", "Black Rocks campground", False),
                                  ("Mt Warrawolong Campground - GNW", "Mt Warrawolong campground", True),
                                  ("Kira/Leaves campground", "Leaves campground", True)):
    if nswcond.keys_match(_camp_name, _piece) != _want:
        bad.append(("alerts", "compound name " + _camp_name + " / " + _piece))
_wash = _dated_item("Towarri National Park",
    "&lt;strong&gt;Closed areas: Towarri National Park partial closure&lt;/strong&gt;"
    "Areas within Towarri National Park may be intermittently closed. * Note: Washpools campground and picnic area will not be directly affected by these closures.")
if nswcond.closure_for(_reserve("Towarri National Park", "NP"), "Washpools campground", _wash, _when):
    bad.append(("alerts", "washpools exempt"))
if not nswcond.keys_match("Alexander's Hut campground", "Alexanders Hut campground"):
    bad.append(("alerts", "apostrophe"))
if not nswcond.keys_match("Mungo Main Camp campground", "Main campground"):
    bad.append(("alerts", "mungo main campground"))
if nswcond.keys_match("Some Other campground", "Main campground"):
    bad.append(("alerts", "main campground over-match"))
# Upcoming NPWS closures say "All parts will be closed" rather than "are closed".
_mungo_api = json.dumps({"AlertsMeta": {"LocationAlerts": [
    {"ContentDataFeedItemId": "mc", "Name": "Main campground", "Type": "Campground", "ParentName": "Mungo National Park"},
    {"ContentDataFeedItemId": "bc", "Name": "Belah campground", "Type": "Campground", "ParentName": "Mungo National Park"},
]}, "Alerts": [
    _api_alert("Closure", "Upcoming emergency closure today due to storms and severe weather",
               "This area is closed due to forecast severe weather conditions.",
               "Some parts of [Mungo National Park](/visit-a-park/parks/mungo-national-park)",
               [("Park", "Mungo National Park", False, "Some parts will be closed.", "mp"),
                ("Campground", "Main campground", True, "All parts will be closed.", "mc"),
                ("Campground", "Belah campground", True, "All parts will be closed.", "bc")],
               start="2026-11-26T03:00:00", end="2026-11-30T03:00:00", status="Upcoming"),
]}).encode()
_mungo_items, _ = nswcond.parse_api(_mungo_api)
_mungo_idx = nswcond.index_closures(_mungo_items, [_reserve("Mungo National Park", "NP")])
_mungo_morning = __import__("datetime").datetime(2026, 11, 26, 6, 0, tzinfo=facts.MELBOURNE)
_mungo_afternoon = __import__("datetime").datetime(2026, 11, 26, 15, 0, tzinfo=facts.MELBOURNE)
for _camp in ("Mungo Main Camp campground", "Belah campground"):
    _hit = nswcond.lookup_closure(_mungo_idx, _reserve("Mungo National Park", "NP"), _camp, _mungo_morning)
    if not _hit or _hit.get("kind") != "upcoming" or _hit.get("start") != "2026-11-26":
        bad.append(("alerts api", "mungo upcoming " + _camp, _hit))
    _hit = nswcond.lookup_closure(_mungo_idx, _reserve("Mungo National Park", "NP"), _camp, _mungo_afternoon)
    if not _hit or _hit.get("kind") != "current":
        bad.append(("alerts api", "mungo current " + _camp, _hit))
if nswcond.lookup_closure(_mungo_idx, _reserve("Mungo National Park", "NP"), "Vigars Well picnic area", _mungo_afternoon):
    bad.append(("alerts api", "mungo picnic closed as a camp"))
_near = {"title": "Edge National Park", "title_norm": "edge national park", "name_norm": "edge", "abbrev": "np", "prep": nswcond._prepare([[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]])}
_grid = nswcond._index([_near])
if not nswcond.reserves_at(_grid, -0.0004, 0.5) or nswcond.reserves_at(_grid, -0.002, 0.5):
    bad.append(("alerts", "boundary snap"))
_fire_only = {"name": "Test", "key": "test", "prep": nswcond._prepare([[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]])}
_fire_grid = nswcond._index([_fire_only])
try:
    if nswcond.reserves_at(_fire_grid, -0.0004, 0.5) or not nswcond.reserves_at(_fire_grid, 0.5, 0.5):
        bad.append(("alerts", "fire polygon snap"))
except Exception as _exc:
    bad.append(("alerts", "fire polygon " + str(_exc)))
# Fire-district fallback (row 57, Nev 6 Nov 2026): nearest SAME-state district only within
# FIRE_FALLBACK_KM (border river, shore); islands further out stay unmapped, never "No Rating".
try:
    _fa = {"name": "Alpha", "key": "alpha", "prep": nswcond._prepare([[[0, 0], [0, 1], [1, 1], [1, 0], [0, 0]]])}
    _fb = {"name": "Beta", "key": "beta", "prep": nswcond._prepare([[[1, 0], [1, 1], [2, 1], [2, 0], [1, 0]]])}
    _fgrid = nswcond._index([_fa, _fb])
    _rated = lambda key: key in ("alpha", "beta")
    _r, _km, _how = nswcond.district_for(_fgrid, [_fa, _fb], 0.5, 0.5, _rated)
    if _how != "inside" or _r["key"] != "alpha" or _km != 0: bad.append(("fire fallback", "inside", _how))
    _r, _km, _how = nswcond.district_for(_fgrid, [_fa, _fb], -0.0008, 0.5, _rated)  # ~89 m west of Alpha
    if _how != "fallback" or _r["key"] != "alpha" or not (0.07 < _km < 0.11): bad.append(("fire fallback", "border river", _how, _km))
    _r, _km, _how = nswcond.district_for(_fgrid, [_fa, _fb], 1.5, -0.005, _rated)  # ~550 m south of Beta
    if _how != "fallback" or _r["key"] != "beta": bad.append(("fire fallback", "shore nearest", _how))
    _r, _km, _how = nswcond.district_for(_fgrid, [_fa, _fb], -0.03, 0.5, _rated)  # ~3.3 km offshore island
    if _how != "unmapped" or _r is not None: bad.append(("fire fallback", "island 1-10 km kept unmapped", _how))
    _r, _km, _how = nswcond.district_for(_fgrid, [_fa, _fb], 0.5, 0.5, lambda key: key == "beta")
    if _how != "unrated" or _r is not None: bad.append(("fire fallback", "inside unrated never takes a neighbour", _how))
    if nswcond.FIRE_FALLBACK_KM != 1.0 or nswcond.NO_FIRE_DISTRICT != "No fire district mapped": bad.append(("fire fallback", "rule constants"))
    if "no rating" in nswcond.NO_FIRE_DISTRICT.lower() or "no rating" in nswcond.fallback_note(0.08).lower(): bad.append(("fire fallback", "No Rating wording"))
    if "80 m" not in nswcond.fallback_note(0.08) or "a few metres" not in nswcond.fallback_note(0.0): bad.append(("fire fallback", "note distance"))
    _fcamps = [{"lon": -0.0008, "lat": 0.5}, {"lon": -0.03, "lat": 0.5}, {"lon": 0.5, "lat": 0.5}]
    _frat = {k: {"district": n, "today": "High", "tomorrow": "Moderate", "ban_today": "No", "ban_tomorrow": "No"} for k, n in (("alpha", "Alpha"), ("beta", "Beta"))}
    nswcond.apply_fire_records(_fcamps, [_fa, _fb], _frat, "https://www.rfs.nsw.gov.au/feeds/fdrToban.xml")
    if (_fcamps[0].get("fire") or {}).get("today") != "High" or "fallback_km" not in (_fcamps[0].get("fire") or {}): bad.append(("fire fallback", "nsw fallback keeps official rating", _fcamps[0]))
    if _fcamps[1].get("fire") or (_fcamps[1].get("fire_unmapped") or {}).get("label") != "No fire district mapped": bad.append(("fire fallback", "nsw island unmapped", _fcamps[1]))
    if "fallback_km" in (_fcamps[2].get("fire") or {}) or _fcamps[2].get("fire_unmapped"): bad.append(("fire fallback", "nsw inside", _fcamps[2]))
    import cfa_conditions as _cfa
    _vc = [{"lon": -0.0008, "lat": 0.5}, {"lon": -0.2, "lat": 0.5}]
    _cfa.apply_fire_records(_vc, [_fa], {"alpha": {"district": "Alpha", "today": "No Rating", "ban_today": "No"}}, {}, "https://www.cfa.vic.gov.au/cfa/rssfeed/tfbfdrforecast_rss.xml", {}, "Check CFA fire danger")
    # Victoria's official "No Rating" stays as the real rating of the fallback district.
    if (_vc[0].get("fire") or {}).get("today") != "No Rating" or "fallback_km" not in _vc[0]["fire"]: bad.append(("fire fallback", "cfa fallback", _vc[0]))
    if (_vc[1].get("fire_unmapped") or {}).get("label") != "No fire district mapped" or not (_vc[1]["fire_unmapped"].get("page_url") or "").startswith("https://www.cfa.vic.gov.au/"): bad.append(("fire fallback", "cfa unmapped", _vc[1]))
except Exception as _exc:
    bad.append(("fire fallback", "error " + repr(_exc)))
for _cfg, _old in (("config/states/nsw.json", "bom.gov.au/nsw/warnings"), ("config/states/vic.json", "bom.gov.au/vic/warnings")):
    _text = open(os.path.join(root, _cfg), encoding="utf-8").read()
    if _old in _text or "weather-and-climate/warnings-and-alerts" not in _text:
        bad.append(("bom", _cfg))
_fdr = nswcond.parse_fdr(b"<FireDangerMap><District><Name>Illawarra/Shoalhaven</Name><DangerLevelToday>HIGH</DangerLevelToday><DangerLevelTomorrow>EXTREME</DangerLevelTomorrow><FireBanToday>No</FireBanToday><FireBanTomorrow>Yes</FireBanTomorrow></District></FireDangerMap>")
_row = _fdr.get("illawarrashoalhaven") or {}
if _row.get("today") != "High" or _row.get("tomorrow") != "Extreme" or _row.get("ban_today") != "No": bad.append(("fdr", "parse"))
if nswcond.parse_rss(b"") or nswcond.parse_fdr(b"not xml"): bad.append(("feeds", "empty"))
if "facts.override_expired" not in build_src or "Closure override expired:" not in build_src:
  bad.append(("build.py", "expired override"))
suit_cases = [
  ("tent|caravan|motorhome", (True, True, True)),
  ("tents, caravans", (True, True, None)),
  ("Tents, Caravans, Motorhomes", (True, True, True)),
  ("tents, caravans, campervans; limited powered sites", (True, True, True)),
  ("caravan", (None, True, None)),
  ("4WD only, river crossings", (None, None, None)),
  ("unknown", (None, None, None)),
  ("tents only (walk-in about 300 m, single site; no vehicle camping)", (True, None, None)),
]
for raw, expect in suit_cases:
  if facts.suit_flags(raw) != expect: bad.append(("suits", raw))
if facts.fee_label("paid") != "Paid – contact for details" or facts.fee_label("paid", "book_ahead") != "Paid – book ahead" or facts.fee_label("paid", "pay_on_site") != "Fee payable on site" or facts.fee_label("paid", "permit") != "Permit required" or facts.fee_label("free") != "Free" or facts.fee_label("free", "permit") != "Free" or facts.fee_label("$25") != "": bad.append(("fee", "label"))
if "$" in facts.without_prices("A permit site. Cars $7 per night. Dogs are not allowed.") or "Dogs are not allowed" not in facts.without_prices("A permit site. Cars $7 per night. Dogs are not allowed."): bad.append(("fee", "sentence"))
if "$" in facts.scrub_money("yes ($5 public)") or facts.yn_flag("yes ($5 public)") is not True: bad.append(("fee", "amount"))
if facts.booking_label("not required") != "No" or facts.booking_label("required (Parks Victoria)") != "Yes": bad.append(("booking", "label"))
dv_path = os.path.join(root, "data", "datavic-enrichment.json")
dv_before = os.path.getmtime(dv_path)
dv_doc = json.load(open(dv_path, encoding="utf-8"))
dv_camps = dv_doc.get("camps") or {}
# The file's own count must match its rows. The row count is a lower bound, not a pinned number:
# DataVic removes camps now and then (Mount Taylor, 12 Nov 2026).
if len(dv_camps) != dv_doc.get("_meta", {}).get("count") or len(dv_camps) < 300: bad.append(("datavic enrichment", "count", len(dv_camps)))
cache_path = os.path.join(root, "data", "recweb-camping-cache.json.gz")
try:
  with gzip.open(cache_path, "rt", encoding="utf-8") as handle:
    cached_feed = json.load(handle)
  cached_features = cached_feed.get("features") or []
except Exception as exc:
  cached_features = []
  bad.append(("datavic cache", str(exc)[:120]))
if len(cached_features) < 342 or any((f.get("properties") or {}).get("camping") != "Y" for f in cached_features):
  bad.append(("datavic cache", len(cached_features)))
build_src = open(os.path.join(root, "scripts", "build.py"), encoding="utf-8").read()
if os.path.basename((states.by_slug("vic").get("files") or {}).get("enrichment") or "") != "datavic-enrichment.json": bad.append(("states", "enrichment path"))
if re.search(r"open\(\s*.*datavic-enrichment[^)]*[\"']w", build_src): bad.append(("build.py", "enrichment write"))
if "apply_row_facts" not in build_src or "_FACT_PROTECTED" not in build_src: bad.append(("build.py", "status guard"))
def page_of(slug):
  path = os.path.join(D, "vic", "camp", slug, "index.html")
  if not os.path.isfile(path):
    bad.append((slug, "missing sample")); return ""
  return open(path, encoding="utf-8").read()
def must(slug, html_page, bits):
  for bit in bits:
    if bit not in html_page: bad.append((slug, "missing " + bit))
king = page_of("king-hut-alpine-np")
must("king-hut-alpine-np", king, ["Drinking water: No", "Dogs: No", "<strong>Free</strong>", "bring your own drinking water", "Checked against official source, 18 October 2026", ">official source</a>", "parks.vic.gov.au", 'data-camp="king-hut-alpine-np"', 'id="checked-line"', 'id="refresh-data"'])
if 'id="camp-closure"' in king: bad.append(("king-hut-alpine-np", "osm closure block"))
if "Unverified, help us confirm" in king: bad.append(("king-hut-alpine-np", "still unverified"))
if "$" in king.split('id="newsletter"')[0]: bad.append(("king-hut-alpine-np", "fee amount"))
dargo = page_of("dargo-river-inn")
must("dargo-river-inn", dargo, ["Pub stay", "<strong>Paid – contact for details</strong>", "Toilets: Yes", "Showers: Yes", "Tents: Yes", "Caravans: Yes", "Motorhomes: Yes", 'href="tel:0351401330"', "info@dargoriverinn.com.au", "Checked against official source, 18 October 2026"])
if "$" in dargo.split('id="newsletter"')[0]: bad.append(("dargo-river-inn", "fee amount"))
goulburn = page_of("angling-club-bend-camping-area-lower-goulburn-national-park-goulburn-river-heritage-river")
must("angling-club-bend", goulburn, ["Lower Goulburn National Park", "Dogs: No", 'href="tel:131963"', "parks.vic.gov.au", "Checked against official source"])
murray = page_of("abbotsford-bend-camping-area-murray-river")
must("abbotsford-bend", murray, ["<strong>Free</strong>", "Booking required:</strong> No", "Dogs: on lead", "Murray", "Checked against official source, 18 October 2026"])
orchard = page_of("the-orchard")
must("the-orchard", orchard, ["Toilets: Yes (sealed pump-out)", "Drinking water: No", "Water source: reliable access to water (not stated as drinkable)", "Booking required:</strong> No", "<strong>Free</strong>", "Caravans: Yes", "Access: 2WD access", "Area:</strong> Delatite Arm Reserve, Lake Eildon", "reserve-wide", "toilet from the DataVic Recreation Assets layer", "exploreoutdoors.vic.gov.au", "Checked against official source, 18 October 2026"])
if "Tents: Yes" in orchard or "Matched via the Delatite" in orchard or "Operator: MANSFIELD" in orchard or "Resolved 18 Oct" in orchard: bad.append(("the-orchard", "suits, flag or raw maintainer"))
orchard_footer = orchard.split("<footer>", 1)[-1].split("</footer>", 1)[0] if orchard else ""
if "Victoria: DataVic, Explore Outdoors and Parks Victoria" not in orchard_footer or "Vicmap Admin" not in orchard_footer or 'href="/about/#vic-sources"' not in orchard_footer: bad.append(("the-orchard", "footer attribution"))
tunnel = page_of("tunnel-bend")
must("tunnel-bend", tunnel, ["Area:</strong> Upper Goulburn State Forest (Goulburn River)", "area-wide statements on the Explore Outdoors page upper-goulburn-and-big-river-camping, not site-specific"])
burrum = page_of("lake-burrumbeet-south-1")
must("lake-burrumbeet-south-1", burrum, ["Area:</strong> Lake Burrumbeet", "lake-wide statements on the Explore Outdoors Lake Burrumbeet page"])
if "$" in orchard.split('id="newsletter"')[0]: bad.append(("the-orchard", "fee amount"))
horseshoe = page_of("horseshoe-bend-camping-area")
must("horseshoe-bend", horseshoe, ["Rubbish: take rubbish home", "Toilets: Yes"])
if 'class="badge closed"' in horseshoe: bad.append(("horseshoe-bend", "marked closed"))
lands = page_of("landsborough-caravan-park")
must("landsborough-caravan-park", lands, ["Type: Council park", "<strong>Paid – contact for details</strong>"])
if "<strong>Free</strong>" in lands: bad.append(("landsborough-caravan-park", "still free"))
donald = page_of("donald-lakeside-caravan-park")
must("donald-lakeside-caravan-park", donald, ["Type: Council park (leased)", "<strong>Paid – contact for details</strong>"])
if "<strong>Free</strong>" in donald: bad.append(("donald-lakeside-caravan-park", "still free"))
forrest = page_of("forrest-holiday-park")
must("forrest-holiday-park", forrest, ["Type: Council park (leased)", "<strong>Paid – contact for details</strong>", "Forrest Holiday Park"])
if "<strong>Free</strong>" in forrest: bad.append(("forrest-holiday-park", "still free"))
corinella = page_of("corinella-foreshore-caravan-park")
must("corinella-foreshore-caravan-park", corinella, ["Type: Council park", "<strong>Paid – book ahead</strong>"])
if "<strong>Free</strong>" in corinella or "Council park (leased)" in corinella: bad.append(("corinella-foreshore-caravan-park", "category"))
tolmie = page_of("tolmie-recreational-reserve")
must("tolmie-recreational-reserve", tolmie, ["Type: Camping area", "<strong>Fee payable on site</strong>", "Booking required:</strong> No", "Max stay: 28 nights", "honesty box"])
if "Type: Free" in tolmie: bad.append(("tolmie-recreational-reserve", "paid site still typed Free"))
if "$" in tolmie.split('id="newsletter"')[0]: bad.append(("tolmie-recreational-reserve", "fee amount"))
permit = page_of("blackwood")
must("blackwood", permit, ["<strong>Permit required</strong>", "Toilets: Yes (sealed pump-out, septic)", "Water source: tap (not stated as drinkable)", "Vehicles: Camper trailers mentioned as suitable", "Accessibility: Partial wheelchair access (DataVic)"])
if "$" in permit.split('id="newsletter"')[0]: bad.append(("blackwood", "fee amount"))
beer = page_of("beeripmo-campground")
must("beeripmo-campground", beer, ["<strong>Free</strong>", "Toilets: Yes", "Drinking water: No (untreated rainwater tank, not reliable for drinking)", "Water source: untreated rainwater tank", "dogs on lead in daytime only"])
if "Booking conflict" in beer or "Resolved 18 Oct" in beer: bad.append(("beeripmo-campground", "internal note"))
if "$" in beer.split('id="newsletter"')[0]: bad.append(("beeripmo-campground", "fee amount"))
avondale = next((c for c in feed["camps"] if c.get("slug") == "avondale-gardens"), None)
if not avondale or avondale.get("status") == "closed" or avondale.get("source") != "datavic" or avondale.get("closure"):
  bad.append(("avondale-gardens", "still closed"))
else:
  av_html = page_of("avondale-gardens")
  must("avondale-gardens", av_html, ["<strong>Free</strong>", "Dogs: Yes", 'data-camp="avondale-gardens"'])
  line = re.search(r'class="status-line" data-camp="avondale-gardens">(.*?)</p>', av_html)
  box = av_html.split('id="camp-closure"', 1)[-1][:500] if av_html else ""
  if not line or "badge closed" in line.group(1) or "badge open" not in line.group(1) or "<strong>Closed:</strong>" in box:
    bad.append(("avondale-gardens", "closure box"))
for slug, vans, homes in (("dargo-river-inn", 1, 1), ("coleraine-caravan-park", 1, 1)):
  point = next((p for p in home_pts if p.get("url", "").rstrip("/").endswith("/" + slug)), None)
  if not point or point.get("caravans") != vans or point.get("motorhomes") != homes or "tents" in point or "self" in point:
    bad.append((slug, "map suit flags"))
# Last known-good DataVic Recreation Sites count (22 Oct 2026, before Dindi Mill
# left the feed). A site can disappear upstream without the build being broken.
DATAVIC_BASELINE = 360
DATAVIC_DROP = 0.05
dv_count = len(dv)
if dv_count == 0 or dv_count < DATAVIC_BASELINE * (1 - DATAVIC_DROP):
  bad.append(("datavic count", dv_count))
elif dv_count < DATAVIC_BASELINE:
  warnings.append(("datavic count", f"{dv_count} of {DATAVIC_BASELINE}"))
applied = 0
missing_enrichment = []
for row in dv_camps.values():
  slug = str(row.get("slug") or "")
  path = os.path.join(D, "vic", "camp", slug, "index.html")
  html_page = open(path, encoding="utf-8").read() if slug and os.path.isfile(path) else ""
  if "Checked against official source" not in html_page:
    missing_enrichment.append(slug or str(row.get("name") or "?"))
  else:
    applied += 1
# Named camps above stay hard failures. Overlay rows can leave the feed: a gap
# within 5% warns, an empty match or a larger gap still fails the deploy.
if applied == 0 or len(missing_enrichment) > len(dv_camps) * DATAVIC_DROP:
  bad.append(("datavic enrichment", applied, missing_enrichment[:12]))
elif missing_enrichment:
  shown = ", ".join(missing_enrichment[:12])
  extra = "" if len(missing_enrichment) <= 12 else f" (+{len(missing_enrichment) - 12} more)"
  warnings.append(("datavic enrichment", f"{applied} of {len(dv_camps)}; not on a page: {shown}{extra}"))
if os.path.getmtime(dv_path) != dv_before: bad.append(("datavic enrichment", "file overwritten"))
kept = build_osm.apply_corrections([{"osm_id": "node/1", "name": "A"}, {"osm_id": "node/2", "name": "B"}], {"drop": ["node/1"], "overrides": {"node/2": {"category": "Free"}}})
if [c["osm_id"] for c in kept] != ["node/2"] or kept[0]["category"] != "Free": bad.append(("corrections", "legacy apply"))
overlay = build_osm.apply_corrections(
  [{"osm_id": "n1", "name": "Stop", "category": "free", "needs_review": True}, {"osm_id": "n2", "name": "Old", "category": "free", "needs_review": True}],
  {"n1": {"exclude": "bus stop", "checked_date": "2026-10-16"}, "n2": {"category": "pub_stay", "needs_review": False, "phone": "13 1963"},
   "new:pub": {"name": "Pub Camp", "lat": -37.1, "lon": 144.2, "category": "pub_stay", "new": True, "needs_review": False}})
if [c["osm_id"] for c in overlay] != ["n2", "new:pub"] or overlay[0]["category"] != "pub_stay" or overlay[0]["needs_review"] is not False or overlay[1]["lat"] != -37.1:
  bad.append(("corrections", "overlay apply"))
again = build_osm.apply_corrections(overlay, {"n1": {"exclude": "bus stop"}, "n2": {"category": "pub_stay", "needs_review": False}, "new:pub": {"name": "Pub Camp", "lat": -37.1, "lon": 144.2, "category": "pub_stay", "new": True}})
if [c["osm_id"] for c in again] != ["n2", "new:pub"]: bad.append(("corrections", "overlay twice"))
if os.path.getmtime(corr_path) != before: bad.append(("corrections", "file overwritten"))
osm_src = open(os.path.join(root, "scripts", "build_osm.py"), encoding="utf-8").read()
if "manual-corrections.json" not in osm_src or re.search(r"open\(\s*CORRECTIONS\s*,\s*[\"']w", osm_src): bad.append(("build_osm.py", "corrections write"))
refresh = open(os.path.join(root, ".github", "workflows", "refresh-osm.yml"), encoding="utf-8").read()
if "wrangler" in refresh or "pages deploy" in refresh or "--branch=main" in refresh: bad.append(("refresh-osm.yml", "must not deploy"))
add = refresh.split("git add", 1)[1].split("git commit", 1)[0]
if "manual-corrections" in add or "osm-camps-vic.json" not in add or "vic-towns.json" not in add or "pending-osm.json" not in add: bad.append(("refresh-osm.yml", "git add"))
if "left the vetted files unchanged" not in osm_src or "outside Victoria" not in osm_src or "missing id, needs remap" not in osm_src: bad.append(("build_osm.py", "soft fail or pending"))
if not build_osm.in_state(-37.8136, 144.9631) or build_osm.in_state(-36.09, 144.75) or build_osm.in_state(-37.993592, 140.965965): bad.append(("boundary", "Victoria"))
def _sample(osm_id, name, lat, lon):
  return {"osm_id": osm_id, "name": name, "lat": lat, "lon": lon, "category": "free", "tags": {"tourism": "camp_site", "name": name}}
published, pending = build_osm.vet_camps(
  [_sample("n1", "Old Camp", -37.1, 144.2), _sample("n2", "Red Bank Camp", -37.2, 144.3)],
  [_sample("n3", "Moama Camp", -36.09, 144.75)],
  {"n1": {"needs_review": False, "name": "Old Camp", "checked_date": "2026-10-20"}},
  [{"osm_id": "n1", "name": "Old Camp", "lat": -37.1, "lon": 144.2, "category": "free"}],
)
if [c.get("osm_id") for c in published] != ["n1"] or any(c.get("osm_id") == "n2" for c in published): bad.append(("vet", "new id published"))
new_row = next((row for row in pending if row.get("id") == "n2"), None)
out_row = next((row for row in pending if row.get("id") == "n3"), None)
if not new_row or new_row.get("tags", {}).get("name") != "Red Bank Camp" or "lat" not in new_row: bad.append(("vet", "pending new id"))
if not out_row or out_row.get("note") != "outside Victoria": bad.append(("vet", "outside Victoria"))
published, pending = build_osm.vet_camps(
  [_sample("n1", "Red Bank Camp", -37.2, 144.3), _sample("n4", "Red Bank Campsite", -37.2004, 144.3004)],
  [],
  {"n1": {"name": "Red Bank Camp"}},
  [{"osm_id": "n1", "name": "Red Bank Camp", "lat": -37.2, "lon": 144.3, "category": "free"}],
)
flagged = next((row for row in pending if row.get("id") == "n4"), None)
if not flagged or "likely duplicate of n1" not in flagged.get("duplicate", ""): bad.append(("vet", "duplicate"))
far, far_pending = build_osm.vet_camps(
  [_sample("n1", "Red Bank Camp", -37.2, 144.3), _sample("n5", "Red Bank Camp", -38.2, 146.3)],
  [],
  {"n1": {"name": "Red Bank Camp"}},
  [{"osm_id": "n1", "name": "Red Bank Camp", "lat": -37.2, "lon": 144.3, "category": "free"}],
)
far_row = next((row for row in far_pending if row.get("id") == "n5"), {})
if far_row.get("duplicate"): bad.append(("vet", "distant duplicate"))
kept, missing = build_osm.vet_camps(
  [],
  [],
  {"n9": {"name": "Gone Camp", "category": "free"}, "n8": {"exclude": "closed"}},
  [{"osm_id": "n9", "name": "Gone Camp", "lat": -37.5, "lon": 145.1, "category": "free"}],
)
if not any(c.get("osm_id") == "n9" for c in kept) or any(c.get("osm_id") == "n8" for c in kept): bad.append(("vet", "missing kept"))
if not any(row.get("id") == "n9" and row.get("note") == "missing id, needs remap" for row in missing): bad.append(("vet", "missing note"))
if any(row.get("id") == "n8" for row in missing): bad.append(("vet", "exclusion logged missing"))
# NSW and QLD weekly OSM refresh: same care rule as Victoria, overlay left for the site build.
import refresh_osm_states, io, states as _states_mod
nsw_pub, nsw_pend = build_osm.vet_camps(
  [_sample("n1", "Old Camp", -33.1, 150.2), _sample("n2", "Red Bank Camp", -33.2, 150.3)],
  [],
  {"n1": {"needs_review": False, "name": "Old Camp Renamed", "checked_date": "2026-10-20"}},
  [{"osm_id": "n1", "name": "Old Camp", "lat": -33.1, "lon": 150.2, "category": "free"}],
  apply=False,
)
if [c.get("osm_id") for c in nsw_pub] != ["n1"] or nsw_pub[0].get("name") != "Old Camp" or "tags" in nsw_pub[0]: bad.append(("vet nsw", "overlay applied or tags kept"))
if [row.get("id") for row in nsw_pend] != ["n2"] or nsw_pend[0].get("tags", {}).get("name") != "Red Bank Camp": bad.append(("vet nsw", "new id not held back"))
for _slug_name, _pend in (("nsw", "pending-osm-nsw.json"), ("qld", "pending-osm-qld.json")):
  _st = _states_mod.by_slug(_slug_name)
  if not _states_mod.path(_st, "pending").endswith(os.path.join("data", _pend)): bad.append(("config", _slug_name + " pending path"))
  if not _states_mod.path(_st, "osm_camps") or not _states_mod.path(_st, "corrections"): bad.append(("config", _slug_name + " osm files"))
with tempfile.TemporaryDirectory() as _tmp_dir:
  _towns_path = os.path.join(_tmp_dir, "towns.json")
  _old_rows = json.dumps([{"name": "Town %d" % i} for i in range(10)])
  open(_towns_path, "w").write(_old_rows)
  def _shrinks():
    open(_towns_path, "w").write(json.dumps([{"name": "Only"}]))
  def _crashes():
    open(_towns_path, "w").write("not json")
    raise SystemExit("service error")
  def _grows():
    open(_towns_path, "w").write(json.dumps([{"name": "Town %d" % i} for i in range(11)]))
  for _fn, _label in ((_shrinks, "shrink"), (_crashes, "crash")):
    try:
      refresh_osm_states.guarded([_towns_path], _fn)
      bad.append(("refresh guard", _label + " not raised"))
    except RuntimeError:
      pass
    if open(_towns_path).read() != _old_rows: bad.append(("refresh guard", _label + " file not restored"))
  refresh_osm_states.guarded([_towns_path], _grows)
  if len(json.load(open(_towns_path))) != 11: bad.append(("refresh guard", "good refresh not kept"))
_saved_refresh = refresh_osm_states.refresh_camps
def _boom(*_args): raise RuntimeError("extract unavailable")
refresh_osm_states.refresh_camps = _boom
_quiet, sys.stderr = sys.stderr, io.StringIO()
try: _soft_exit = refresh_osm_states.main(["x", "camps", "nsw"])
finally: sys.stderr = _quiet; refresh_osm_states.refresh_camps = _saved_refresh
if _soft_exit != 0: bad.append(("refresh_osm_states", "a failure must not fail the step"))
_wf = open(os.path.join(root, ".github", "workflows", "refresh-osm.yml"), encoding="utf-8").read()
_order = [_wf.find(x) for x in ("scripts/build_osm.py", "refresh_osm_states.py camps nsw", "refresh_osm_states.py towns nsw", "refresh_osm_states.py camps qld", "refresh_osm_states.py towns qld", "git add")]
if -1 in _order or _order != sorted(_order): bad.append(("refresh-osm.yml", "Victoria first, then NSW and QLD steps, then commit"))
if _wf.count("continue-on-error: true") < 4: bad.append(("refresh-osm.yml", "each NSW and QLD step must be allowed to fail"))
_add_block = _wf.split("git add", 1)[1].split("git commit", 1)[0]
for _needed in ("osm-camps-nsw.json", "pending-osm-nsw.json", "nsw-towns.json", "nsw-place-points.json", "osm-camps-qld.json", "pending-osm-qld.json", "qld-towns.json", "qld-place-points.json"):
  if _needed not in _add_block: bad.append(("refresh-osm.yml", "git add " + _needed))
# Removals are treated like additions: a published camp missing from the new pull stays published and is logged.
import build_osm_nsw, classify
_prev = [
  {"osm_id": "n1", "name": "Still There", "lat": -33.1, "lon": 150.2, "category": "free"},
  {"osm_id": "n2", "name": "Vanished Camp", "lat": -33.2, "lon": 150.3, "category": "free"},
  {"osm_id": "n3", "name": "Gone Private", "lat": -33.3, "lon": 150.4, "category": "free"},
  {"osm_id": "n4", "name": "Already Excluded", "lat": -33.4, "lon": 150.5, "category": "free"},
  {"osm_id": "n5", "name": "Merged Away", "lat": -33.5, "lon": 150.6, "category": "free"},
  {"osm_id": "new:added", "name": "Hand Added", "lat": -33.6, "lon": 150.7, "category": "free"},
]
_now = [_sample("n1", "Still There", -33.1, 150.2)]
_corr = {"n4": {"exclude": "closed"}}
_pub, _pend = build_osm.vet_camps(_now, [], _corr, _prev, apply=False)
_watched = {"n3": {"reason": classify.why_dropped({"tourism": "camp_site", "name": "Gone Private", "access": "private"}), "tags": {"access": "private"}}}
_kept, _removals = build_osm.track_removals(_prev, {"n1", "n5"}, _pub, _corr, _watched, [], "2026-12-01")
_kept_ids = sorted(c["osm_id"] for c in _kept)
if _kept_ids != ["n2", "n3"]: bad.append(("removals", "kept " + repr(_kept_ids)))
if [r["id"] for r in _removals if r["id"] == "n2"] != ["n2"] or not _removals[0]["first_missed"] == "2026-12-01": bad.append(("removals", "vanished camp not logged"))
_by_id = {r["id"]: r for r in _removals}
if "gone from OpenStreetMap" not in _by_id["n2"]["reason"]: bad.append(("removals", "gone reason"))
if "private" not in _by_id["n3"]["reason"] or _by_id["n3"].get("tags_now") != {"access": "private"}: bad.append(("removals", "private reason"))
if any(r["id"] in ("n1", "n4", "n5", "new:added") for r in _removals): bad.append(("removals", "excluded, deduped, present or hand-added camp logged"))
if len(_pub) + len(_kept) < len([c for c in _prev if c["osm_id"] not in ("n4", "new:added")]) - 1: bad.append(("removals", "count dropped"))
# A second run keeps the date first missed and counts the run; a camp that comes back leaves the list.
_again = build_osm.track_removals(_prev, {"n1", "n5"}, _pub, _corr, {}, _removals, "2026-12-08")[1]
_again_by_id = {r["id"]: r for r in _again}
if _again_by_id["n2"]["first_missed"] != "2026-12-01" or _again_by_id["n2"]["runs_missed"] != 2: bad.append(("removals", "first_missed not kept"))
_back = build_osm.track_removals(_prev, {"n1", "n2", "n5"}, _pub, _corr, {}, _again, "2026-12-15")[1]
if any(r["id"] == "n2" for r in _back): bad.append(("removals", "returned camp still listed"))
# An exclude record added after review removes the camp for good and takes it off the list.
_after_review = build_osm.track_removals(_prev, {"n1", "n5"}, _pub, {"n4": {"exclude": "closed"}, "n2": {"exclude": "confirmed gone"}}, {}, _again, "2026-12-15")
if "n2" in [c["osm_id"] for c in _after_review[0]] or any(r["id"] == "n2" for r in _after_review[1]): bad.append(("removals", "reviewed removal not honoured"))
# With the overlay left to the site build, a camp that is excluded and still in OSM stays in the file as before.
_pub_ex, _ = build_osm.vet_camps([_sample("n4", "Already Excluded", -33.4, 150.5)], [], _corr, _prev, apply=False)
if [c["osm_id"] for c in _pub_ex] != ["n4"]: bad.append(("vet nsw", "excluded camp dropped from raw file"))
# A new twin never pushes a published camp out through the same-name duplicate rule.
_twins = [_sample("n7", "Twin Camp", -33.1, 150.2), _sample("n6", "Twin Camp", -33.1001, 150.2001)]
if [c["osm_id"] for c in build_osm.dedupe_internal(list(_twins), {"n6"})] != ["n6"]: bad.append(("dedupe", "published twin must win"))
if [c["osm_id"] for c in build_osm.dedupe_internal(list(_twins))] != ["n7"]: bad.append(("dedupe", "default order changed"))
# Shrink backstop counts live camps only.
try:
  build_osm.check_shrink([{"osm_id": "a%d" % i} for i in range(10)], [{"osm_id": "a1"}], {}, "T")
  bad.append(("shrink guard", "not raised"))
except RuntimeError:
  pass
build_osm.check_shrink([{"osm_id": "a%d" % i} for i in range(10)], [{"osm_id": "a%d" % i} for i in range(5)], {"a%d" % i: {"exclude": "x"} for i in range(5, 10)}, "T")
# Reasons name the tag change.
for _tags, _word in (({"tourism": "camp_site", "name": "X", "access": "private"}, "private"), ({"tourism": "camp_site", "name": "X", "disused": "yes"}, "disused"),
                     ({"tourism": "hotel", "name": "X"}, "no longer tagged"), ({"tourism": "camp_site", "name": "X Holiday Haven"}, "commercial"), ({"tourism": "camp_site", "name": "X", "fee": "no"}, None)):
  _why = classify.why_dropped(_tags)
  if (_word is None and _why) or (_word is not None and _word not in _why): bad.append(("why_dropped", repr(_tags) + " -> " + repr(_why)))
# NSW and QLD extractors keep the tags of a watched camp that no longer qualifies.
_ext = object.__new__(build_osm_nsw.Extractor)
_ext.state_slug = "nsw"
_ext.watched = {}
_ext._place = lambda lat, lon: True
build_osm_nsw.Extractor._watch(_ext, "n", 3, {"tourism": "camp_site", "name": "Gone Private", "access": "private"}, -33.3, 150.4)
if "private" not in _ext.watched["n3"]["reason"]: bad.append(("extractor watch", "reason"))
_ext.set_watch = build_osm_nsw.Extractor.set_watch.__get__(_ext)
_ext.set_watch(["n12", "w34", "new:x", None])
if _ext.watch != {"n": {12}, "w": {34}}: bad.append(("extractor watch", "set_watch " + repr(_ext.watch)))
# End to end through refresh_camps with a fake extract in a temp folder.
with tempfile.TemporaryDirectory() as _rd:
  _paths = {"osm_camps": os.path.join(_rd, "osm-camps-nsw.json"), "pending": os.path.join(_rd, "pending.json"),
            "pending_removals": os.path.join(_rd, "removals.json"), "corrections": os.path.join(_rd, "corr.json")}
  json.dump({"sites": _prev[:5]}, open(_paths["osm_camps"], "w"))
  json.dump(_corr, open(_paths["corrections"], "w"))
  class _FakeExtractor:
    watched = {"n3": {"reason": "tag changed to private (access=private)", "tags": {"access": "private"}}}
    def set_watch(self, ids): self.ids = set(ids)
    def run(self, path): return [_sample("n1", "Still There", -33.1, 150.2), _sample("n5", "Merged Away", -33.5, 150.6), _sample("n9", "Brand New", -33.9, 150.9)]
  _real = (refresh_osm_states._download, refresh_osm_states._extractor, _states_mod.path)
  refresh_osm_states._download = lambda url, path, min_bytes: path
  refresh_osm_states._extractor = lambda slug, pbf: (_FakeExtractor(), "note")
  _states_mod.path = lambda state, key: _paths.get(key) if key in _paths else _real[2](state, key)
  _quiet, sys.stdout = sys.stdout, io.StringIO()
  try: refresh_osm_states.refresh_camps("nsw", "x")
  finally: sys.stdout = _quiet; refresh_osm_states._download, refresh_osm_states._extractor, _states_mod.path = _real
  _out = json.load(open(_paths["osm_camps"]))
  _out_ids = sorted(c["osm_id"] for c in _out["sites"])
  if _out_ids != ["n1", "n2", "n3", "n5"]: bad.append(("refresh_camps removals", "published " + repr(_out_ids)))
  if [r["id"] for r in json.load(open(_paths["pending"]))["sites"]] != ["n9"]: bad.append(("refresh_camps removals", "addition not pending"))
  _rm = json.load(open(_paths["pending_removals"]))
  if sorted(r["id"] for r in _rm["sites"]) != ["n2", "n3"] or _rm["count"] != 2: bad.append(("refresh_camps removals", "removal list"))
for _slug_name in ("vic", "nsw", "qld"):
  if not _states_mod.path(_states_mod.by_slug(_slug_name), "pending_removals").endswith("pending-osm-removals-%s.json" % _slug_name): bad.append(("config", _slug_name + " pending_removals path"))
for _slug_name in ("vic", "nsw", "qld"):
  _seed = os.path.join(root, "data", "pending-osm-removals-%s.json" % _slug_name)
  if not os.path.isfile(_seed): bad.append(("refresh-osm.yml", "seed file missing, git add would fail: " + _seed))
_vic_add = refresh.split("git add", 1)[1].split("git commit", 1)[0]
for _slug_name in ("vic", "nsw", "qld"):
  if "pending-osm-removals-%s.json" % _slug_name not in _vic_add: bad.append(("refresh-osm.yml", "git add removals " + _slug_name))
import check_parksvic
sample_html = """
<p>Please note: Princess Margaret Rose Cave Campground remains closed for assessments and upgrade works.</p>
<p>The gates closed at night.</p>
<p>The campground is closed over the winter shoulder season.</p>
<div class="quick-reference"><a href="#change-of-conditions">This area is closed</a></div>
<p>These tracks will remain closed until further notice.</p>
<p>The lookout is closed to visitors.</p>
"""
sample_found = check_parksvic.classify_html(sample_html)
if sample_found["closed"] != ["Please note: Princess Margaret Rose Cave Campground remains closed for assessments and upgrade works."]:
  bad.append(("check_parksvic", "closed sentence " + repr(sample_found["closed"])))
if sample_found["seasonal"] != ["The campground is closed over the winter shoulder season."]:
  bad.append(("check_parksvic", "seasonal sentence " + repr(sample_found["seasonal"])))
named_html = """
<div class="explore__overview"><p>Stapylton Campground is open all year.</p></div>
<div class="change-of-conditions__item">
  <h4 class="change-of-conditions__subtitle">Strachans Campground</h4>
  <div class="change-of-conditions__content"><p>Strachans Campground is closed for upgrades.</p></div>
</div>
<div class="change-of-conditions__item">
  <h4 class="change-of-conditions__subtitle">Stapylton Campground</h4>
  <div class="change-of-conditions__content"><p>Stapylton Campground remains closed for upgrade works.</p></div>
</div>
"""
named_found = check_parksvic.classify_html(named_html, "Stapylton Campground (Grampians (Gariwerd) National Park)")
if named_found["closed"] != ["Stapylton Campground remains closed for upgrade works."]:
  bad.append(("check_parksvic", "named alert " + repr(named_found["closed"])))
area_html = """
<div class="change-of-conditions__item">
  <h3 class="change-of-conditions__title-text">No Vehicle access to Farley Bend</h3>
  <div class="change-of-conditions__content"><p>This section of the River Murray reserve is closed to vehicles due to the poor and unsafe condition of the roads.</p><p>In the interest of visitor safety, this area is closed until further notice.</p></div>
</div>
<div class="change-of-conditions__item">
  <h3 class="change-of-conditions__title-text">Strachans Campground</h3>
  <div class="change-of-conditions__content"><p>Strachans Campground is closed for upgrades.</p></div>
</div>
"""
abbotsford_found = check_parksvic.classify_html(area_html, "Abbotsford Bend Camping Area (Murray River)")
if abbotsford_found["closed"]:
  bad.append(("check_parksvic", "shared murray notice " + repr(abbotsford_found["closed"])))
farley_found = check_parksvic.classify_html(area_html, "Farley Bend Camping Area Site 2")
if farley_found["closed"] != ["In the interest of visitor safety, this area is closed until further notice."]:
  bad.append(("check_parksvic", "farley " + repr(farley_found["closed"])))
if check_parksvic.site_phrase("Farley Bend Camping Area Site 2") != "farley bend":
  bad.append(("check_parksvic", "farley phrase"))
cubby_note = "Department of Energy, Environment and Climate Action have informed Parks Victoria that Cubby's Camp and adjoining sections of the Great South West Walk, located within Cobboboonee Forest Park, are temporarily closed. It is unknown when the site and sections of walking track will be reopened."
if not check_parksvic.wording_closes_camp(cubby_note, "Cubby's Camp"):
  bad.append(("check_parksvic", "cubby temporarily closed"))
if check_parksvic.site_phrase("O'Tooles Flat") != "otooles flat":
  bad.append(("check_parksvic", "otoole phrase"))
otoole_html = """
<div class="change-of-conditions__item">
  <h3 class="change-of-conditions__title-text">Gap Track &amp; O’Toole Flat Camping Area is closed during bridge construction works</h3>
  <div class="change-of-conditions__content"><p>The O’Toole Flat Camping Area is closed during bridge construction works. Works are expected to be finished by mid-December.</p></div>
</div>
"""
if not check_parksvic._phrase_in(check_parksvic.site_phrase("O'Tooles Flat"), "Gap Track & O’Toole Flat Camping Area is closed"):
  bad.append(("check_parksvic", "otoole phrase_in"))
otoole_found = check_parksvic.classify_html(otoole_html, "O'Tooles Flat")
if not otoole_found["closed"]:
  bad.append(("check_parksvic", "otoole not closed " + repr(otoole_found)))
gippsland_found = check_parksvic.classify_html(otoole_html, "Little OTooles")
if gippsland_found["closed"]:
  bad.append(("check_parksvic", "little otooles wrongly closed"))
import digest_layout
if digest_layout.plain_subject("VIC weekend: wet Fri &amp; Sat, fine Sun, 10 closures") != "VIC weekend: wet Fri & Sat, fine Sun, 10 closures":
  bad.append(("digest_layout", "subject entities"))
if digest_layout.plain_subject("VIC weekend: wet Fri & Sat, fine Sun, 10 closures") != "VIC weekend: wet Fri & Sat, fine Sun, 10 closures":
  bad.append(("digest_layout", "plain ampersand"))
if not digest_layout.subject_is_plain("wet Fri & Sat") or digest_layout.subject_is_plain("wet Fri &amp; Sat"):
  bad.append(("digest_layout", "plain check"))
if digest_layout.unsubscribe_href() != "{{{RESEND_UNSUBSCRIBE_URL}}}":
  bad.append(("digest_layout", "unsub href"))
if digest_layout.uses_resend_unsubscribe('<a href="https://campconditions.au/unsubscribe/">Unsubscribe</a>'):
  bad.append(("digest_layout", "form url accepted"))
if not digest_layout.uses_resend_unsubscribe('<a href="{{{RESEND_UNSUBSCRIBE_URL}}}">Unsubscribe from this digest</a>'):
  bad.append(("digest_layout", "merge tag rejected"))

if digest_layout.collapse_weather_lines([
    "Adelaide: sunny, tops of 28–32°",
    "Fleurieu: sunny, tops of 28–32°",
    "Riverland: showers, 4–25 mm",
    "Limestone Coast: showers, 4–25 mm",
]) != [
    "Adelaide and Fleurieu: sunny, tops of 28–32°",
    "Riverland and Limestone Coast: showers, 4–25 mm",
]:
  bad.append(("digest_layout", "collapse weather"))
if digest_layout.SA_FLOOD_CAVEAT_SLOT != "after_closures_before_weather":
  bad.append(("digest_layout", "innamincka slot"))
if "Chip in" in digest_layout.top_line_html("mailto:x"):
  bad.append(("digest_layout", "top line still has chip in"))
if digest_layout.tip_block_html().count(">Chip in<") != 1 or "Chip in</a> (optional)" in digest_layout.tip_block_html():
  bad.append(("digest_layout", "tip block chip in count"))
if not check_parksvic.campground_url("https://www.parks.vic.gov.au/places-to-see/sites/desert-discovery-walk---kiata-to-mallee-camp"):
  bad.append(("check_parksvic", "camp url"))
if check_parksvic.campground_url("https://www.parks.vic.gov.au/places-to-see/parks/little-desert-national-park"):
  bad.append(("check_parksvic", "park url"))
murray = "https://www.parks.vic.gov.au/places-to-see/sites/centre-track-camping-area-(nurrung)"
if check_parksvic.campground_url(murray) != murray:
  bad.append(("check_parksvic", "parenthesis slug"))
if check_parksvic.campground_url("See https://www.parks.vic.gov.au/places-to-see/sites/mallee-camp).") != "https://www.parks.vic.gov.au/places-to-see/sites/mallee-camp":
  bad.append(("check_parksvic", "sentence parenthesis"))
from datetime import datetime, timedelta
_pv_now = datetime(2026, 11, 9, 12, 0, tzinfo=check_parksvic.MELBOURNE)
if not check_parksvic.cache_is_older_than_a_day(_pv_now - timedelta(hours=25), _pv_now):
  bad.append(("check_parksvic", "25h cache not stale"))
if check_parksvic.cache_is_older_than_a_day(_pv_now - timedelta(hours=2), _pv_now):
  bad.append(("check_parksvic", "2h cache counted stale"))
_pv_cache = check_parksvic.CACHE_DIR
_pv_dir = tempfile.mkdtemp(prefix="parksvic-stale-")
check_parksvic.CACHE_DIR = _pv_dir
try:
  _fresh_url = "https://www.parks.vic.gov.au/places-to-see/sites/centre-track-camping-area-(nurrung)"
  _old_url = "https://www.parks.vic.gov.au/places-to-see/sites/dry-creek-camping-area-west-(nurrung)"
  check_parksvic._cache_put(_fresh_url, {"html": "<p>open</p>", "status": 200}, _pv_now - timedelta(hours=2))
  check_parksvic._cache_put(_old_url, {"html": "<p>open</p>", "status": 200}, _pv_now - timedelta(hours=30))
  _pv_dest = os.path.join(_pv_dir, "flags.json")
  _pv_camps = [
    {"id": "new:centre-track-camping-area-murray-river", "slug": "centre-track", "name": "Centre Track Camping Area", "status": "check"},
    {"id": "new:dry-creek-camping-area-west-murray-river", "slug": "dry-creek", "name": "Dry Creek Camping Area West", "status": "check"},
  ]
  check_parksvic.write_flags(_pv_camps, _pv_dest, now=_pv_now, overall_seconds=-1, sleeper=lambda _n: None)
  _pv_doc = json.load(open(_pv_dest, encoding="utf-8"))
  if _pv_doc.get("pages_older_than_a_day") != 1:
    bad.append(("check_parksvic", "stale count", _pv_doc.get("pages_older_than_a_day")))
finally:
  check_parksvic.CACHE_DIR = _pv_cache
if check_parksvic.park_url("https://www.parks.vic.gov.au/places-to-see/parks/paddys-ranges-state-park") != "https://www.parks.vic.gov.au/places-to-see/parks/paddys-ranges-state-park":
  bad.append(("check_parksvic", "whole park url"))
paddys_html = """
<div class="explore__overview"><p>Some tracks in the park are closed for maintenance.</p></div>
<div class="change-of-conditions__item">
  <h4 class="change-of-conditions__subtitle">Paddy&#39;s Ranges Camping Area (Paddys Ranges State Park)</h4>
  <h3 class="change-of-conditions__title"><span class="change-of-conditions__title-text">Closed For Upgrades - Paddy&#39;s Ranges Campground</span></h3>
  <div class="change-of-conditions__content"><p>Paddy's Ranges Campground will be closed from Wednesday 09/09/2026 until Monday 30/11/2026.</p></div>
</div>
"""
if check_parksvic.classify_html(paddys_html, "Paddys Range State Park", True)["closed"] != ["Closed For Upgrades - Paddy's Ranges Campground"]:
  bad.append(("check_parksvic", "paddys name match"))
if check_parksvic.classify_html(paddys_html, "Greens Campground - Whroo Historical Area", True)["closed"]:
  bad.append(("check_parksvic", "park page other camp"))
facility_html = """
<div class="change-of-conditions__item">
  <h3 class="change-of-conditions__title-text">The Gums campground Communal BBQ closed</h3>
  <div class="change-of-conditions__content"><p>The Gums campground communal BBQ is closed. Nearest alternative BBQ is Jehosaphat Gully.</p><p>The toilets are closed.</p><p>The picnic shelter is closed.</p><p>The shower is closed.</p><p>The dump point is closed.</p></div>
</div>
"""
facility_found = check_parksvic.classify_html(facility_html, "The Gums Campground (Kinglake National Park)")
if facility_found["closed"]:
  bad.append(("check_parksvic", "facility " + repr(facility_found["closed"])))
kiata_html = """
<div class="change-of-conditions__item">
  <h3 class="change-of-conditions__title-text">Park Areas Closed - Little Desert NP</h3>
  <div class="change-of-conditions__content">
    <p>The Eastern Block of the Little Desert NP remains closed following the fire.</p>
    <p>Areas within the park that were not impacted by the fire and remain open are:</p>
    <ul><li>Kiata Sanctuary Picnic Ground</li></ul>
    <p>There are still some areas within the park which remain closed for recovery works such as:</p>
    <ul>
      <li>Eastern Block including Stringybark walk</li>
      <li>Kiata Campground</li>
      <li>Desert Discovery Walk</li>
    </ul>
    <p>Broughton's Waterhole and Stan's Camp have reopened.</p>
  </div>
</div>
"""
kiata_found = check_parksvic.classify_html(kiata_html, "Kiata Campground")
kiata_sentence = "There are still some areas within the park which remain closed for recovery works such as: Kiata Campground"
if kiata_found["closed"] != [kiata_sentence]:
  bad.append(("check_parksvic", "kiata list " + repr(kiata_found["closed"])))
for other_name in ("Yellow Gum Walkers Camp", "Broughton's Waterhole Camping Area (Little Desert National Park)", "Stan's Camp (Little Desert National Park)"):
  other_found = check_parksvic.classify_html(kiata_html, other_name)
  if other_found["closed"]:
    bad.append(("check_parksvic", "open list " + other_name + " " + repr(other_found["closed"])))
wrapped_html = """
<div class="change-of-conditions__item">
  <h3 class="change-of-conditions__title-text">Strachans Campground Closed for Upgrades</h3>
  <div class="change-of-conditions__content"><p>Strachans Campground will
be closed to visitors between 13 April and 29 October 2026 while major upgrade
works are completed.</p><p>Alternative campgrounds such as Buandik or Boreang Campgrounds can be booked.</p></div>
</div>
"""
wrapped_found = check_parksvic.classify_html(wrapped_html, "Strachans Campground (Grampians (Gariwerd) National Park)")
if wrapped_found["closed"] != ["Strachans Campground Closed for Upgrades"]:
  bad.append(("check_parksvic", "wrapped " + repr(wrapped_found["closed"])))
if check_parksvic.closure_end("between 13 April and 29 October 2026") != "2026-10-29":
  bad.append(("check_parksvic", "between end"))
if check_parksvic.closure_end("from August 31st until October 30th 2026") != "2026-10-30":
  bad.append(("check_parksvic", "until end"))
if check_parksvic.wording_closes_camp("Upper Teddington Reservoir - closed for maintenance", "Teddington Camping Area"):
  bad.append(("check_parksvic", "reservoir"))
buandik_found = check_parksvic.classify_html(wrapped_html, "Buandik Campground")
if buandik_found["closed"]:
  bad.append(("check_parksvic", "alternative camp " + repr(buandik_found["closed"])))
sample_camp = {"slug": "example-camp", "name": "Example Camp", "osm_id": "n316599357", "id": "n316599357", "status": "check"}
sample_page = {"error": "", "html": sample_html, "cached": True}
sample_dest = os.path.join(tempfile.mkdtemp(), "parksvic-flags.json")
sample_count = check_parksvic.write_flags([sample_camp], sample_dest, fetcher=lambda url: sample_page, sleeper=lambda _n: None, overall_seconds=5)
if sample_camp["status"] != "check" or sample_count != 1:
  bad.append(("check_parksvic", "status changed or flag count"))
else:
  sample_doc = json.load(open(sample_dest, encoding="utf-8"))
  sample_flag = sample_doc["flags"][0]
  if sample_flag.get("slug") != "example-camp" or "remains closed" not in sample_flag.get("sentence", "") or not sample_doc["seasonal"]:
    bad.append(("check_parksvic", "flags file"))
  if any(row.get("error") for row in sample_doc["errors"]):
    bad.append(("check_parksvic", "unexpected error"))
closed_camp = dict(sample_camp, status="closed")
closed_count = check_parksvic.write_flags([closed_camp], sample_dest, fetcher=lambda url: sample_page, sleeper=lambda _n: None, overall_seconds=5)
if closed_camp["status"] != "closed" or closed_count != 0:
  bad.append(("check_parksvic", "closed camp flagged"))
error_count = check_parksvic.write_flags([sample_camp], sample_dest, fetcher=lambda url: {"error": "403", "html": "", "cached": True}, sleeper=lambda _n: None, overall_seconds=5)
error_doc = json.load(open(sample_dest, encoding="utf-8"))
if error_count != 0 or not error_doc["errors"] or error_doc["errors"][0].get("error") != "403":
  bad.append(("check_parksvic", "403"))
# A Parks Victoria page that hangs: each attempt stops at the timeout, it is tried twice,
# then the last good cached page is kept so its flags stay the same. Nothing is blanked.
import time as _pv_time, urllib.request as _pv_req
from datetime import datetime as _pv_dt, timedelta as _pv_td
_pv_cache_dir, _pv_urlopen = check_parksvic.CACHE_DIR, _pv_req.urlopen
_pv_calls = []
def _pv_hang(*_a, **_k):
  _pv_calls.append(1)
  _pv_time.sleep(2)
  raise OSError("still hanging")
try:
  check_parksvic.CACHE_DIR = tempfile.mkdtemp()
  _pv_now = _pv_dt.now(check_parksvic.MELBOURNE)
  _pv_fields = json.load(open(check_parksvic.CORRECTIONS, encoding="utf-8"))[sample_camp["osm_id"]]
  _pv_urls = check_parksvic.urls_in(_pv_fields) or check_parksvic.urls_in(_pv_fields, check_parksvic.park_url)
  for _u in _pv_urls:
    check_parksvic._cache_put(_u, {"status": 200, "error": "", "html": sample_html}, _pv_now - _pv_td(hours=30))
  _pv_req.urlopen = _pv_hang
  _pv_start = _pv_time.monotonic()
  _pv_row = check_parksvic.fetch_page(_pv_urls[0], _pv_now, timeout=0.2)
  _pv_took = _pv_time.monotonic() - _pv_start
  if _pv_took > 1.5 or len(_pv_calls) != 2:
    bad.append(("check_parksvic", f"hang not cut off with one retry ({_pv_took:.1f}s, {len(_pv_calls)} attempts)"))
  if _pv_row.get("error") or _pv_row.get("html") != sample_html:
    bad.append(("check_parksvic", "hang did not keep the last good page"))
  if (check_parksvic._cache_get(_pv_urls[0], _pv_now, check_parksvic.STALE_TTL) or {}).get("html") != sample_html:
    bad.append(("check_parksvic", "hang overwrote the last good cached page"))
  _pv_dest = os.path.join(tempfile.mkdtemp(), "parksvic-flags.json")
  _pv_count = check_parksvic.write_flags([sample_camp], _pv_dest, fetcher=lambda u: check_parksvic.fetch_page(u, _pv_now, timeout=0.2), sleeper=lambda _n: None, overall_seconds=60)
  _pv_doc = json.load(open(_pv_dest, encoding="utf-8"))
  if _pv_count != sample_count or [f.get("sentence") for f in _pv_doc["flags"]] != [sample_flag.get("sentence")] or any(r.get("error") for r in _pv_doc["errors"]):
    bad.append(("check_parksvic", "hang changed the flags " + repr(_pv_doc["flags"])))
  # No last good copy: the page is listed as an error, nothing raises.
  _pv_none = check_parksvic.fetch_page("https://www.parks.vic.gov.au/example-no-cache", _pv_now, timeout=0.2)
  if not _pv_none.get("error") or _pv_none.get("html"):
    bad.append(("check_parksvic", "hang without cache"))
except Exception as _pv_exc:
  bad.append(("check_parksvic", "hang test raised " + repr(_pv_exc)))
finally:
  check_parksvic.CACHE_DIR, _pv_req.urlopen = _pv_cache_dir, _pv_urlopen
# Parks Victoria manual closures: clear only when the page was read successfully
# and the notice is gone; keep the closure on any failed, blocked, empty or broken read.
def _pv_page(title, body):
  filler = "<p>Visitor information about the park and its walking tracks, picnic areas and facilities.</p>" * 80
  return ("<!DOCTYPE html><html><head><title>" + title + "</title></head><body>"
          "<div class=\"hero-banner__quick-reference container\"></div><main>" + filler + body + "</main></body></html>")
_pv_kiata_wording = "There are still some areas within the park which remain closed for recovery works such as: Kiata Campground"
_pv_open_body = ("<div class=\"change-of-conditions intro\"><h3 class=\"change-of-conditions__title-text\">Wet Tracks</h3>"
  "<div class=\"change-of-conditions__content\"><p>Some tracks remain wet.</p><p>What's open:</p>"
  "<ul><li>Horseshoe Visitor Area</li><li>Kiata Campground and Keith Hately Nature Walk</li></ul></div></div>")
_pv_closed_body = ("<div class=\"change-of-conditions intro\"><h3 class=\"change-of-conditions__title-text\">Recovery works</h3>"
  "<div class=\"change-of-conditions__content\"><p>There are still some areas within the park which remain closed for recovery works such as:</p>"
  "<ul><li>Kiata Campground</li></ul></div></div>")
_pv_open_page = _pv_page("Kiata Camping Area (Little Desert National Park)", _pv_open_body)
_pv_closed_page = _pv_page("Kiata Camping Area (Little Desert National Park)", _pv_closed_body)
if check_parksvic.override_notice_gone({"status": 200, "html": _pv_open_page}, "Kiata Campground", _pv_kiata_wording)[0] is not True:
  bad.append(("parksvic override", "notice gone from a good page not cleared", check_parksvic.override_notice_gone({"status": 200, "html": _pv_open_page}, "Kiata Campground", _pv_kiata_wording)))
if check_parksvic.override_notice_gone({"status": 200, "html": _pv_closed_page}, "Kiata Campground", _pv_kiata_wording)[0]:
  bad.append(("parksvic override", "notice still on page cleared"))
for _label, _row in (
  ("fetch error", {"status": None, "error": "timed out", "html": ""}),
  ("http 403", {"status": 403, "error": "403", "html": _pv_open_page}),
  ("http 503", {"status": 503, "html": _pv_open_page}),
  ("empty", {"status": 200, "html": ""}),
  ("truncated", {"status": 200, "html": _pv_open_page.replace("</html>", "")}),
  ("not a place page", {"status": 200, "html": "<html><head><title>Parks Victoria</title></head><body>" + "x" * 6000 + "</body></html>"}),
  ("blocked", {"status": 200, "html": _pv_page("Access denied", "")}),
):
  if check_parksvic.override_notice_gone(_row, "Kiata Campground", _pv_kiata_wording)[0]:
    bad.append(("parksvic override", _label + " cleared the closure"))
_pv_track_body = ("<div class=\"change-of-conditions intro\"><div class=\"change-of-conditions__content\"><p>Due to flooding of the Ovens River, the following tracks are temporarily closed within the park.</p>"
  "<div>Loop Track and McQuade's Bend Track.</div></div></div>")
if check_parksvic.override_notice_gone({"status": 200, "html": _pv_page("Camping", _pv_track_body)}, "Mcquades Bend (Warby-Ovens National Park)", "Mcquades Bend: areas temporarily closed due to flood damage.")[0]:
  bad.append(("parksvic override", "track closure list cleared"))
if "review_manual_closure" not in build_src or "Closure override cleared, notice gone from Parks Victoria" not in build_src:
  bad.append(("parksvic override", "build does not re-check override pages"))
if "review_manual_closure" not in build_src or "parksvic_notice_gone" not in build_src or "parksvic_check_stale" not in build_src:
  bad.append(("parksvic override", "build does not apply the stale-notice guard"))
# Generic Parks Victoria template labels are not a camp closure notice.
_pv_template_body = (
  "<h1>Great South West Walk - Cubbys Camping Area (COBBOBOONEE FOREST PARK)</h1>"
  "<p>This area is closed</p>"
  "<p>This area has reported issues</p>"
  "<p>This area has additional visitor advice</p>"
  "<p>Before you go, take a look at our safety tips and check our changed conditions and closures information for a great visit.</p>"
)
_pv_template_page = _pv_page("Great South West Walk - Cubbys Camping Area (COBBOBOONEE FOREST PARK)", _pv_template_body)
_pv_template_gone = check_parksvic.override_notice_gone({"status": 200, "html": _pv_template_page}, "Cubby's Camp", cubby_note)
if _pv_template_gone[0] is not True:
  bad.append(("parksvic override", "template label kept the closure", _pv_template_gone))
_pv_review_gone = check_parksvic.review_manual_closure(
  {"status": 200, "html": _pv_template_page}, "Cubby's Camp", cubby_note, "2026-11-26", "2026-12-31")
if not _pv_review_gone.get("gone") or _pv_review_gone.get("keep") or _pv_review_gone.get("checked") != "2026-12-31":
  bad.append(("parksvic override", "gone notice did not move to check", _pv_review_gone))
if "may have ended" not in str(_pv_review_gone.get("note") or "") or "check with Parks Victoria" not in str(_pv_review_gone.get("note") or ""):
  bad.append(("parksvic override", "gone notice missing check wording", _pv_review_gone))
_pv_review_stale = check_parksvic.review_manual_closure(
  {"status": None, "error": "timed out", "html": ""}, "Cubby's Camp", cubby_note, "2026-11-26", "2026-12-31")
if _pv_review_stale.get("keep") is not True or _pv_review_stale.get("gone") or not _pv_review_stale.get("stale") or _pv_review_stale.get("checked") != "2026-11-26":
  bad.append(("parksvic override", "failed fetch did not keep a stale closure", _pv_review_stale))
_pv_review_recent = check_parksvic.review_manual_closure(
  {"status": 403, "error": "403", "html": ""}, "Cubby's Camp", cubby_note, "2026-12-20", "2026-12-31")
if _pv_review_recent.get("keep") is not True or _pv_review_recent.get("stale") or _pv_review_recent.get("checked") != "2026-12-20":
  bad.append(("parksvic override", "recent failed fetch flagged stale", _pv_review_recent))
_pv_review_kept = check_parksvic.review_manual_closure(
  {"status": 200, "html": _pv_closed_page}, "Kiata Campground", _pv_kiata_wording, "2026-10-26", "2026-12-31")
if _pv_review_kept.get("keep") is not True or _pv_review_kept.get("gone") or _pv_review_kept.get("checked") != "2026-12-31":
  bad.append(("parksvic override", "successful read did not refresh checked date", _pv_review_kept))
_pv_closed_parks_body = (
  "<h2>Closed parks</h2>"
  "<p>Catastrophic Fire Danger Rating Tuesday 29 December</p>"
  "<h1>Great South West Walk - Cubbys Camping Area (COBBOBOONEE FOREST PARK)</h1>"
  "<p>Camping Area</p>"
)
_pv_closed_parks_page = _pv_page("Great South West Walk - Cubbys Camping Area (COBBOBOONEE FOREST PARK)", _pv_closed_parks_body)
_pv_closed_parks_gone = check_parksvic.override_notice_gone({"status": 200, "html": _pv_closed_parks_page}, "Cubby's Camp", cubby_note)
if _pv_closed_parks_gone[0] is not True:
  bad.append(("parksvic override", "closed parks heading beside the page title kept the closure", _pv_closed_parks_gone))
if "max_age=None" not in open(os.path.join(root, "scripts", "check_parksvic.py"), encoding="utf-8").read():
  bad.append(("parksvic override", "manual closure re-check still uses a day-old cached page"))

# NPWS campground closure filed under a park name that is not an NPWS reserve:
# place it in the reserve that contains the campground point (Doon Goonge).
def _sq(lon, lat, d=0.05):
  return {"rings": [[[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]]}
_dg_api = json.dumps({"AlertsMeta": {"LocationAlerts": [{"ContentDataFeedItemId": "cg-dg", "ParentName": "Jilandi National Park"}]}, "Alerts": [{
  "AlertId": "dg", "Type": "Closure", "AlertStatus": "Active", "Title": "Closure due to safety risk",
  "Description": "Doon Goonge campground is closed for public safety.", "LocationDetail": "**Where:** All parts of Doon Goonge campground.",
  "LastModifiedDate": "2026-11-15T22:12:01",
  "Locations": [{"Name": "Doon Goonge campground", "Type": "Campground", "EntireArea": True,
    "LocationImpact": "**Impact on Doon Goonge campground:** All parts are closed.", "ContentDataFeedItemId": "cg-dg",
    "PointData": {"Lat": -29.90865, "Lng": 152.51003}}]}]})
_dg_items, _dg_newest = nswcond.parse_api(_dg_api)
_dg_chaelundi = dict(_reserve("Chaelundi National Park", "NP"), prep=nswcond._prepare(_sq(152.51003, -29.90865)["rings"]))
_dg_other = dict(_reserve("Other National Park", "NP"), prep=nswcond._prepare(_sq(150.0, -33.0)["rings"]))
_dg_found = nswcond.lookup_closure(nswcond.index_closures(_dg_items, [_dg_chaelundi, _dg_other]), _dg_chaelundi, "Doon Goonge camp")
if not _dg_found or _dg_found.get("kind") != "current":
  bad.append(("alerts api", "campground closure under a non-reserve park name not matched", _dg_found))
if nswcond.lookup_closure(nswcond.index_closures(_dg_items, [_dg_chaelundi, _dg_other]), _dg_other, "Doon Goonge camp"):
  bad.append(("alerts api", "campground closure spread to a reserve away from its point"))
if nswcond.lookup_closure(nswcond.index_closures(_dg_items, [_dg_chaelundi, _dg_other]), _dg_chaelundi, "Dalmorton campground"):
  bad.append(("alerts api", "campground closure spread to another camp in the reserve"))
if "20 18 * * 1" not in refresh: bad.append(("refresh-osm.yml", "weekly schedule"))
if "feature/more-sites" in wf or "17 */3 * * *" not in wf: bad.append(("build-deploy.yml", "production schedule"))
if "CAMPCONDITIONS_ENABLE" in wf: bad.append(("build-deploy.yml", "preview enable"))
# Security headers: _headers carries them for every path, the middleware sends the same list,
# and the CSP stays report-only (enforcing it needs Micky told first).
_hdr = open(os.path.join(D, "_headers"), encoding="utf-8").read()
if not _hdr.startswith("/*\n"): bad.append(("_headers", "security block must come first"))
for _name, _value in [("X-Frame-Options", "DENY"), ("Permissions-Policy", "camera=()"), ("Content-Security-Policy-Report-Only", "frame-ancestors 'none'")]:
  _line = [l for l in _hdr.split("\n\n")[0].splitlines() if l.strip().startswith(_name + ":")]
  if not _line or _value not in _line[0]: bad.append(("_headers", "missing " + _name))
if re.search(r"(?im)^\s*Content-Security-Policy:", _hdr): bad.append(("_headers", "CSP must stay report-only"))
_sec = subprocess.run(["node", "--input-type=module", "-e", """
import { SECURITY_HEADERS, headersToAdd } from "./functions/_middleware.js";
import { readFileSync } from "node:fs";
const block = readFileSync(process.argv[1], "utf8").split("\\n\\n")[0].split("\\n").slice(1);
for (const line of block) {
  const i = line.indexOf(":"); const name = line.slice(0, i).trim(); const value = line.slice(i + 1).trim();
  if (SECURITY_HEADERS[name] !== value) { console.error("middleware differs: " + name); process.exit(1); }
}
if (Object.keys(SECURITY_HEADERS).some((k) => k === "Content-Security-Policy")) { console.error("enforced CSP"); process.exit(1); }
const fn = headersToAdd("campconditions.au", new Headers());
if (fn["X-Frame-Options"] !== "DENY" || !fn["Content-Security-Policy-Report-Only"] || fn["X-Robots-Tag"]) { console.error("function page headers"); process.exit(1); }
const stat = headersToAdd("campconditions.au", new Headers(SECURITY_HEADERS));
if (Object.keys(stat).length) { console.error("must not duplicate existing headers"); process.exit(1); }
if (headersToAdd("x.campconditions.pages.dev", new Headers(SECURITY_HEADERS))["X-Robots-Tag"] !== "noindex, nofollow") { console.error("pages.dev noindex"); process.exit(1); }
""", os.path.join(D, "_headers")], cwd=root, capture_output=True, text=True)
if _sec.returncode != 0: bad.append(("security headers", (_sec.stderr or _sec.stdout)[-300:]))
# Build hardening: the Cloudflare token only reaches the deploy step; tools are pinned.
_deploy_at = wf.find("- name: Deploy to Cloudflare Pages")
if _deploy_at < 0 or "secrets.CLOUDFLARE_API_TOKEN" in wf[:_deploy_at]: bad.append(("build-deploy.yml", "Cloudflare token must be scoped to the deploy step"))
if "actions: write" in wf: bad.append(("build-deploy.yml", "actions: write is not needed"))
if not re.search(r"npx --yes wrangler@\d+\.\d+\.\d+ pages deploy", wf): bad.append(("build-deploy.yml", "wrangler must be pinned to an exact version"))
if not re.search(r'pip install "osmium==\d+\.\d+\.\d+"', refresh): bad.append(("refresh-osm.yml", "osmium must be pinned to an exact version"))
nsw_index = os.path.join(D, "nsw", "index.html")
if os.path.isfile(nsw_index):
  nsw_html = open(nsw_index, encoding="utf-8").read()
  if "NPWS Visitor Area" not in nsw_html or "CC BY" not in nsw_html: bad.append(("nsw", "attribution"))
  if home.count('class="banner-row') != 2 or nsw_html.count('class="banner-row') != 2 or vic.count('class="banner-row') != 2: bad.append(("nav", "header rows"))
  if 'id="state-jump"' in home or "<strong>VIC</strong>" in home or "<strong>NSW</strong>" in home: bad.append(("/", "state jump"))
  if 'class="state-pick"' not in home or 'aria-label="All states"' not in home or ">All <" not in home: bad.append(("/", "national header"))
  if '<p class="soon">' in home or '<p class="soon">' in vic or '<p class="soon">' in nsw_html: bad.append(("/", "soon bar"))
  if "html.filters-locked .leaflet-control-container" not in home or "html.filters-locked .leaflet-control-container" not in vic or "html.filters-locked .leaflet-control-container" not in nsw_html: bad.append(("filters", "cover"))
  signup_msg = "Choose at least one state so we know which digest to send."
  if 'name="states" value="vic"' not in home or 'name="states" value="nsw"' not in home or 'name="states" value="vic" checked' in home or 'name="states" value="nsw" checked' in home or 'name="choose_states" value="1"' not in home or signup_msg not in home or "Get the free weekly digest" not in home: bad.append(("/", "signup states"))
  for shared in ("about", "privacy", "terms", "report", "unsubscribe"):
    shared_html = open(os.path.join(D, shared, "index.html"), encoding="utf-8").read()
    if 'name="states" value="vic" checked' in shared_html or 'name="states" value="nsw" checked' in shared_html:
      bad.append((shared, "signup states"))
  if home.find('id="camp-map"') < 0 or home.find('id="newsletter"') < home.find('id="camp-map"'): bad.append(("/", "newsletter above the map"))
  if 'value="NPWS"' not in home or 'value="Parks Victoria"' not in home: bad.append(("/", "type filters"))
  if 'class="state-pick"' not in vic or 'aria-label="State: Victoria"' not in vic or ">VIC <" not in vic: bad.append(("/vic/", "state picker"))
  if 'property="og:title" content="Victorian camp conditions — ' not in vic or 'name="twitter:title" content="Victorian camp conditions — ' not in vic or "VIC and NSW" in vic.split("</head>", 1)[0].split('og:image:alt')[0]: bad.append(("/vic/", "share text"))
  _nsw_home = open(os.path.join(D, "nsw", "index.html"), encoding="utf-8").read()
  if 'property="og:title" content="New South Wales campground conditions — ' not in _nsw_home or "local council pages" not in _nsw_home.split("</head>", 1)[0]: bad.append(("/nsw/", "share text"))
  if 'href="/vic/" aria-current="page"' not in vic or 'href="/nsw/">New South Wales</a>' not in vic: bad.append(("/vic/", "state menu"))
  if 'name="states" value="vic" checked' not in vic or 'name="states" value="nsw" checked' in vic or signup_msg not in vic: bad.append(("/vic/", "signup states"))
  if 'name="states" value="nsw" checked' not in nsw_html or 'name="states" value="vic" checked' in nsw_html or signup_msg not in nsw_html: bad.append(("nsw", "signup states"))
  if 'href="/vic/">Victoria</a><a href="/nsw/">New South Wales</a>' not in home: bad.append(("/", "state menu"))
  if 'src="/map-home.js' in vic or 'src="/map.js?v=' not in vic: bad.append(("/vic/", "map script"))
  if 'class="state-pick"' not in nsw_html or 'aria-label="State: New South Wales"' not in nsw_html or ">NSW <" not in nsw_html: bad.append(("nsw", "state picker"))
  if 'href="/nsw/" aria-current="page"' not in nsw_html or 'href="/vic/">Victoria</a>' not in nsw_html: bad.append(("nsw", "state menu"))
  if 'src="/map-nsw.js?v=' not in nsw_html or 'src="/map.js"' in nsw_html or 'src="/map.js?v=' in nsw_html: bad.append(("nsw", "town script"))
  if "nsw-towns.json" in home or "map-nsw.js" in home: bad.append(("/", "nsw towns on the victoria page"))
  split = tempfile.mkdtemp(prefix="campconditions-digest-states-")
  split_env = os.environ.copy()
  split_env["CAMPCONDITIONS_ENABLE"] = "nsw,qld" if os.path.isdir(os.path.join(D, "qld")) else "nsw"
  split_run = subprocess.run([sys.executable, os.path.join(root, "scripts", "digest.py"), "--current", os.path.join(D, "status.json"), "--out", split], cwd=root, capture_output=True, text=True, env=split_env)
  if split_run.returncode != 0:
    bad.append(("digest states", (split_run.stderr or split_run.stdout)[-240:]))
  else:
    vic_draft = open(os.path.join(split, "digest.html"), encoding="utf-8").read()
    nsw_draft = open(os.path.join(split, "nsw", "digest.html"), encoding="utf-8").read()
    vic_meta = json.load(open(os.path.join(split, "meta.json"), encoding="utf-8"))
    nsw_meta = json.load(open(os.path.join(split, "nsw", "meta.json"), encoding="utf-8"))
    if vic_meta.get("state") != "vic" or nsw_meta.get("state") != "nsw": bad.append(("digest states", "meta state"))
    if "Brewery Flat" in vic_draft: bad.append(("digest states", "nsw camp in victoria"))
    if "Victoria" not in vic_draft or "New South Wales" not in nsw_draft: bad.append(("digest states", "copy"))
    def camp_count(blob):
      found = re.search(r"of (\d+) campgrounds are closed", blob)
      return int(found.group(1)) if found else -1
    qld_draft = open(os.path.join(split, "qld", "digest.html"), encoding="utf-8").read() if os.path.isdir(os.path.join(D, "qld")) else ""
    if qld_draft and ("Queensland" not in qld_draft or "Brewery Flat" in qld_draft): bad.append(("digest states", "qld copy"))
    tip_phrase = "If they’re useful and you want to chip in, a one-off tip helps with the running costs — coffee money is plenty."
    for label, blob in (("digest states vic", vic_draft), ("digest states nsw", nsw_draft), ("digest states qld", qld_draft)):
      if not blob: continue
      if blob.count(tip_phrase) != 1: bad.append((label, "tip once"))
      sub = {"digest states vic": "", "digest states nsw": "nsw", "digest states qld": "qld"}[label]
      tip_presentation(label, blob, open(os.path.join(split, sub, "digest.txt"), encoding="utf-8").read(), bad)
      if not (0 <= blob.find("Been somewhere lately?") < blob.find(tip_phrase) < blob.find("Not an official warning service")):
        bad.append((label, "tip placement"))
    digest_total = camp_count(vic_draft) + camp_count(nsw_draft) + (camp_count(qld_draft) if qld_draft else 0)
    held_digest_camps = 0
    for _c in feed["camps"]:
      _url = _c.get("url") or ""
      for _slug in ("sa", "tas", "nt", "wa"):
        if f"/{_slug}/" in _url and not states.digest_allowed(states.by_slug(_slug)):
          held_digest_camps += 1
          break
    for _slug in ("sa", "tas", "nt", "wa"):
      _extra = os.path.join(split, _slug, "digest.html")
      if states.digest_allowed(states.by_slug(_slug)) and os.path.isfile(_extra):
        digest_total += camp_count(open(_extra, encoding="utf-8").read())
    # South Australia and Tasmania are left out of the total while release.digest is off.
    if digest_total != len(feed["camps"]) - held_digest_camps:
      bad.append(("digest states", f"{digest_total}+held {held_digest_camps}!={len(feed['camps'])}"))
  if "Spatial Services" not in nsw_html or "Creative Commons Attribution 4.0" not in nsw_html: bad.append(("nsw", "town attribution"))
  nsw_map = open(os.path.join(D, "map-nsw.js"), encoding="utf-8").read()
  if 'fetch("/nsw-towns.json")' not in nsw_map or "vic-towns.json" in nsw_map: bad.append(("map-nsw.js", "town file"))
  if 'fetch("/nsw-place-points.json")' not in nsw_map or "bestTownD <= 40" not in nsw_map: bad.append(("map-nsw.js", "place labels"))
  if 'fetch("/vic-towns.json")' not in mj or "nsw-place-points.json" in mj or "bestTownD" in mj or "chunkedLoading" in mj or "camp.stateName" in mj: bad.append(("map.js", "victoria towns"))
  home_map = open(os.path.join(D, "map-home.js"), encoding="utf-8").read()
  if 'fetch("/vic-towns.json")' not in home_map or 'fetch("/nsw-towns.json")' not in home_map: bad.append(("map-home.js", "towns"))
  if "nsw-place-points.json" in home_map or "bestTownD" in home_map: bad.append(("map-home.js", "nsw places"))
  if "chunkedLoading: true" not in home_map or "camp.stateName || regionName" not in home_map or "addLayers" not in home_map: bad.append(("map-home.js", "cluster"))
  if "zoomSnap: 0.25" not in home_map or "[[-44, 112.5], [-10, 154]]" not in home_map: bad.append(("map-home.js", "australia fit"))
  if "zoomSnap" in mj or "[[-44, 112.5], [-10, 154]]" in mj: bad.append(("map.js", "national fit"))
  for name in os.listdir(D):
    if not (name.startswith("map-") and name.endswith(".js")) or name == "map-home.js":
      continue
    state_map = open(os.path.join(D, name), encoding="utf-8").read()
    if "zoomSnap" in state_map or "[[-44, 112.5], [-10, 154]]" in state_map:
      bad.append((name, "national fit"))
  home_map_pts = map_data("/", home, vic_only=False)
  if 'id="camp-map-data" data-url="/map-points/home.json?v=' not in home or "camp-map-data\">[" in home:
    bad.append(("/", "inline map json"))
  vic_n = sum(str(p.get("url", "")).startswith("/vic/camp/") for p in home_map_pts)
  nsw_n = sum(str(p.get("url", "")).startswith("/nsw/camp/") for p in home_map_pts)
  qld_n = sum(str(p.get("url", "")).startswith("/qld/camp/") for p in home_map_pts)
  sa_n = sum(str(p.get("url", "")).startswith("/sa/camp/") for p in home_map_pts)
  tas_n = sum(str(p.get("url", "")).startswith("/tas/camp/") for p in home_map_pts)
  nt_n = sum(str(p.get("url", "")).startswith("/nt/camp/") for p in home_map_pts)
  wa_n = sum(str(p.get("url", "")).startswith("/wa/camp/") for p in home_map_pts)
  # Map points must match the camp pages built for that state, and every enabled state must have some.
  # No exact numbers: each batch of camps changes them.
  for _slug, _n in (("nsw", nsw_n), ("qld", qld_n), ("sa", sa_n), ("tas", tas_n), ("nt", nt_n), ("wa", wa_n)):
    _camp_dir = os.path.join(D, _slug, "camp")
    _pages = len(os.listdir(_camp_dir)) if os.path.isdir(_camp_dir) else 0
    if _n != _pages: bad.append(("/", f"{_slug} map points {_n} but {_pages} camp pages"))
  for _state in states.enabled():
    if sum(str(p.get("url", "")).startswith("/%s/camp/" % _state["slug"]) for p in home_map_pts) < 1:
      bad.append(("/", f"enabled state {_state['slug']} has no map points"))
  if vic_n != len(vic_feed) or nsw_n < 1 or vic_n + nsw_n + qld_n + sa_n + tas_n + nt_n + wa_n != len(home_map_pts) or (qld_n > 0) != os.path.isdir(os.path.join(D, "qld")) or (sa_n > 0) != os.path.isdir(os.path.join(D, "sa")) or (tas_n > 0) != os.path.isdir(os.path.join(D, "tas")) or (wa_n > 0) != os.path.isdir(os.path.join(D, "wa")): bad.append(("/", f"national points {vic_n}+{nsw_n}+{qld_n}+{sa_n}+{tas_n}+{nt_n}+{wa_n}"))
  if any(p.get("stateName") not in ("Victoria", "New South Wales", "Queensland", "South Australia", "Tasmania", "Northern Territory", "Western Australia") for p in home_map_pts): bad.append(("/", "stateName"))
  if any(p.get("stateName") != "Victoria" for p in vic_pts): bad.append(("/vic/", "stateName on combined build"))
  nsw_towns = json.load(open(os.path.join(D, "nsw-towns.json"), encoding="utf-8"))
  town_names = {row.get("name", "").casefold() for row in nsw_towns}
  for required in ("Narrandera", "Dubbo", "Tumut", "Goulburn", "Gillenbah"):
    if required.casefold() not in town_names: bad.append(("nsw-towns.json", required))
  if any(row.get("lat") is None or row.get("lon") is None or not row.get("name") for row in nsw_towns): bad.append(("nsw-towns.json", "blank coordinate"))
  if any(row["name"] == "Canberra" for row in nsw_towns): bad.append(("nsw-towns.json", "Canberra"))
  places = json.load(open(os.path.join(D, "nsw-place-points.json"), encoding="utf-8"))
  place_by = {row["name"]: row for row in places}
  for required, kind in (("Goulburn", "city"), ("Wagga Wagga", "city"), ("Albury", "city"), ("Orange", "city"), ("Bathurst", "city"), ("Tamworth", "city"), ("Armidale", "city"), ("Broken Hill", "city"), ("Port Macquarie", "town"), ("Coffs Harbour", "city"), ("Narrandera", "town"), ("Gillenbah", "locality")):
    row = place_by.get(required)
    if not row or row.get("place") != kind: bad.append(("nsw-place-points.json", required))
    search = next((item for item in nsw_towns if item["name"] == required), None)
    if required != "Gillenbah" and (not search or search.get("place") != kind): bad.append(("nsw-towns.json", required + " class"))
  def town_km(lat1, lon1, lat2, lon2):
    radius = math.pi / 180
    dlat, dlon = (lat2 - lat1) * radius, (lon2 - lon1) * radius
    hav = math.sin(dlat / 2) ** 2 + math.cos(lat1 * radius) * math.cos(lat2 * radius) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.asin(min(1, math.sqrt(hav)))
  def nearest_town(lat, lon):
    return min(nsw_towns, key=lambda row: town_km(lat, lon, row["lat"], row["lon"]))
  nsw_camps = [c for c in feed["camps"] if "/nsw/camp/" in c.get("url", "")]
  def nearest_camps(place, limit=15):
    ranked = sorted(nsw_camps, key=lambda camp: town_km(place["lat"], place["lon"], camp["lat"], camp["lon"]))
    return ranked[:limit]
  narrandera = next(row for row in nsw_towns if row["name"] == "Narrandera")
  if not any(camp["name"].startswith("Brewery Flat") for camp in nearest_camps(narrandera)): bad.append(("Narrandera", "Brewery Flat"))
  brewery = next(camp for camp in nsw_camps if camp["name"].startswith("Brewery Flat"))
  import towns as town_mod
  brewery_label, brewery_km = town_mod.nearest_label(brewery["lat"], brewery["lon"], places)
  if brewery_label != "Narrandera": bad.append(("Brewery Flat", brewery_label))
  brewery_page = open(os.path.join(D, "nsw", "camp", brewery["slug"], "index.html"), encoding="utf-8").read()
  if "Near Narrandera" not in brewery_page or "Near Gillenbah" in brewery_page: bad.append(("Brewery Flat", "page label"))
  if 'href="https://www.livetraffic.com/"' not in brewery_page or "Check Live Traffic NSW" not in brewery_page or "traffic.transport.vic.gov.au" in brewery_page: bad.append(("Brewery Flat", "roads"))
  if "/nsw/nsw/" in brewery_page or ">New South Wales</a> › <a href=\"/nsw/nsw/\">" in brewery_page: bad.append(("Brewery Flat", "one region"))
  if "Riverina" not in brewery_page: bad.append(("Brewery Flat", "region"))
  redirects = open(os.path.join(D, "_redirects"), encoding="utf-8").read()
  for line in ("/contact /about/ 301", "/contact/ /about/ 301", "/nsw/nsw /nsw/ 301", "/nsw/nsw/ /nsw/ 301",
):
    if line not in redirects: bad.append(("_redirects", line))
  vic_redirects = json.load(open(os.path.join(os.path.dirname(D), "data", "vic-slug-redirects.json"), encoding="utf-8")).get("removed") or {}
  for old, target in vic_redirects.items():
    if os.path.isdir(os.path.join(D, "vic", "camp", old)): continue
    if f"/vic/camp/{old}/ /{target}/ 301" not in redirects or not os.path.isfile(os.path.join(D, target, "index.html")):
      bad.append(("_redirects", f"removed DataVic camp {old} must redirect to {target}"))
  qld_removed = json.load(open(os.path.join(os.path.dirname(D), "data", "qld-slug-redirects.json"), encoding="utf-8")).get("removed") or {}
  # The redirect file grows as caravan parks are removed. Each entry is checked in the loop below.
  if len(qld_removed) < 1: bad.append(("_redirects", "no removed QLD caravan parks recorded"))
  for old, target in qld_removed.items():
    if os.path.isdir(os.path.join(D, "qld", "camp", old)):
      bad.append(("qld removed", f"{old} page still built"))
    elif f"/qld/camp/{old}/ /{target}/ 301" not in redirects or not os.path.isfile(os.path.join(D, target, "index.html")):
      bad.append(("_redirects", f"removed QLD caravan park {old} must redirect to {target}"))
  if "/support" in redirects or "fZu4gs0Oafib8eX0QUfQI00" in redirects: bad.append(("_redirects", "old support redirect"))
  support = open(os.path.join(D, "support", "index.html"), encoding="utf-8").read()
  tips = {"Chip in A$5": "https://buy.stripe.com/4gM00cfJ40nh3YHeHKfQI04", "Chip in A$10": "https://buy.stripe.com/dRmaEQ8gCgmfbr98jmfQI05", "Chip in A$20": "https://buy.stripe.com/eVqfZadAW8TN0MvfLOfQI06"}
  for label, url in tips.items():
    if not re.search(r'class="tip-btn" href="' + re.escape(url) + r'"[^>]*>' + re.escape(label) + '</a>', support): bad.append(("support", label))
  sitemap_xml = _sitemap_all_text(D)
  if "<loc>https://campconditions.au/support/</loc>" not in sitemap_xml: bad.append(("sitemap", "/support/ missing"))
  if "<loc>https://campconditions.au/summer/</loc>" not in sitemap_xml: bad.append(("sitemap", "/summer/ missing"))
  summer_path = os.path.join(D, "summer", "index.html")
  summer = open(summer_path, encoding="utf-8").read() if os.path.isfile(summer_path) else ""
  if "Summer Camp Check Kit" not in summer or "Download the printable PDF" not in summer or 'href="/summer-camp-check-kit.pdf"' not in summer or 'href="/privacy/"' not in summer:
    bad.append(("/summer/", "kit page"))
  if "@media print" not in summer or ".screen-nav { display: none" not in summer:
    bad.append(("/summer/", "print nav"))
  if "DRAFT" in summer or "PREVIEW" in summer or 'href="http://' in summer:
    bad.append(("/summer/", "wording or insecure link"))
  if 'href="/fire-season/"' not in summer or "Fire season" not in summer:
    bad.append(("/summer/", "fire season link"))
  if 'data-s="WA"' not in summer or 'data-s="NT"' not in summer:
    bad.append(("/summer/", "WA and NT columns"))
  if "We have no live camp status for Western Australia" not in summer or "We have no live camp status for the Northern Territory" not in summer:
    bad.append(("/summer/", "no live camp status wording"))
  for _url in (
    "https://www.emergency.wa.gov.au/",
    "https://www.dfes.wa.gov.au/hazard-information/bushfire/total-fire-ban",
    "https://exploreparks.dbca.wa.gov.au/campfires-firewood-and-cooking-appliances",
    "https://alerts.dbca.wa.gov.au/",
    "https://www.mainroads.wa.gov.au/travelmap/",
    "https://parkstay.dbca.wa.gov.au/",
    "https://www.pfes.nt.gov.au/fire-and-rescue-service",
    "https://www.pfes.nt.gov.au/fire-and-rescue-service/fire-safety",
    "https://parkbookings.nt.gov.au/Web/",
    "https://roadreport.nt.gov.au/",
  ):
    if f'href="{_url}"' not in summer:
      bad.append(("/summer/", "missing official link", _url))
  if "5,100+" in summer or "QLD, SA and TAS," in summer:
    bad.append(("/summer/", "old five-state kit wording"))
  if os.path.isdir(os.path.join(D, "wa")) and os.path.isdir(os.path.join(D, "nt")):
    if "(The email covers VIC, NSW, NT, QLD, SA, TAS and WA.)" not in summer:
      bad.append(("/summer/", "email coverage should name all seven states"))
  fire_season_path = os.path.join(D, "fire-season", "index.html")
  fire_season = open(fire_season_path, encoding="utf-8").read() if os.path.isfile(fire_season_path) else ""
  if not fire_season:
    bad.append(("/fire-season/", "missing"))
  else:
    fire_head = fire_season.split("<main>", 1)[0]
    fire_main = fire_season.split("<main>", 1)[-1].split("</main>", 1)[0]
    if fire_season.count('class="banner-row') != 2 or 'href="/fire-season/"' in fire_head:
      bad.append(("/fire-season/", "header"))
    if '<link rel="canonical" href="https://campconditions.au/fire-season/"' not in fire_season:
      bad.append(("/fire-season/", "canonical"))
    if 'property="og:title"' not in fire_season or 'property="og:image"' not in fire_season:
      bad.append(("/fire-season/", "og"))
    if "<h1>Fire season</h1>" not in fire_main or "Not an official warning service." not in fire_main:
      bad.append(("/fire-season/", "disclaimer"))
    if "Check the official sources linked on each page before you travel." not in fire_main:
      bad.append(("/fire-season/", "check before travel"))
    if "No fire district mapped" not in fire_main or "That sentence is not a fire danger rating." not in fire_main:
      bad.append(("/fire-season/", "unmapped wording"))
    if "No Rating" not in fire_main:
      bad.append(("/fire-season/", "official No Rating level"))
    for link in (
      "https://www.afdrs.com.au/",
      "https://www.cfa.vic.gov.au/warnings-and-restrictions/fire-bans-ratings-and-restrictions/total-fire-bans-fire-danger-ratings",
      "https://www.cfa.vic.gov.au/warnings-and-restrictions/fire-bans-ratings-and-restrictions/can-i-or-cant-i",
      "https://emergency.vic.gov.au/respond/",
      "https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans",
      "https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans/total-fire-ban-rules",
      "https://www.nsw.gov.au/emergency/hazards-near-me-app",
      "https://www.fire.qld.gov.au/safety-education/using-fire-outdoors/fire-bans-and-restrictions",
      "https://reg.bom.gov.au/qld/forecasts/fire-danger-ratings.shtml",
      "https://www.bom.gov.au/resources/learn-and-explore/fire-weather-knowledge-centre/fire-weather-services",
      "https://www.cfs.sa.gov.au/warnings-restrictions/restrictions/total-fire-bans-ratings/",
      "https://www.cfs.sa.gov.au/warnings-restrictions/restrictions/what-can-i-do/",
      "https://www.fire.tas.gov.au/total-fire-bans-fire-permits-burn-registrations/",
      "https://www.fire.tas.gov.au/about/rules-during-fire-permit-periods-and-total-fire-bans/",
      "https://alert.tas.gov.au/",
    ):
      if f'href="{link}"' not in fire_main:
        bad.append(("/fire-season/", "missing link", link))
    if "<loc>https://campconditions.au/fire-season/</loc>" not in sitemap_xml:
      bad.append(("sitemap", "/fire-season/ missing"))
    if "/fire-season/*\n  Cache-Control: no-cache" not in open(os.path.join(D, "_headers"), encoding="utf-8").read():
      bad.append(("_headers", "/fire-season/"))
    _fs_ld = [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', fire_season, re.S)]
    _fs_types = [b.get("@type") for b in _fs_ld]
    if "WebPage" not in _fs_types or "BreadcrumbList" not in _fs_types:
      bad.append(("/fire-season/", "json-ld", _fs_types))
  pdf_path = os.path.join(D, "summer-camp-check-kit.pdf")
  pdf_bytes = open(pdf_path, "rb").read() if os.path.isfile(pdf_path) else b""
  if len(re.findall(rb"/Type\s*/Page(?!s)", pdf_bytes)) != 1:
    bad.append(("/summer-camp-check-kit.pdf", "expected one page"))
  if "/summer-camp-check-kit /summer/ 301" not in redirects or "/summer-camp-check-kit/ /summer/ 301" not in redirects:
    bad.append(("_redirects", "summer kit"))
  for st in ("vic", "nsw", "qld", "sa", "tas"):
    sp = os.path.join(D, st, "index.html")
    if os.path.isfile(sp):
      sh = open(sp, encoding="utf-8").read()
      if not re.search(r'<p class="head-counts"><span class="badge closed" id="count-closed">\d+ closed</span> <span class="badge check" id="count-check">\d+ to check</span></p>', sh): bad.append((st, "hero closed/to-check badges"))
  if support.count('class="tip-btn"') != 3 or support.count("buy.stripe.com") != 3 or support.count("donate.stripe.com") != 0: bad.append(("support", "three buttons"))
  if "fZu4gs0Oafib8eX0QUfQI00" in support or "plink_" in support: bad.append(("support", "old link"))
  if "<h1>Help keep CampConditions.au free for everyone</h1>" not in support: bad.append(("support", "heading"))
  if "The site and the weekly digests stay free, with no paywall and no logins." not in support: bad.append(("support", "intro free"))
  if "If we’ve saved you a wasted drive, a one-off tip of A$5, A$10 or A$20 is a genuine help. Thank you." not in support: bad.append(("support", "intro we’ve"))
  if "What a tip helps with" not in support or "the domain" not in support or "hosting and email, as the site and the list grow" not in support or "the time it takes to check camp conditions and add new states" not in support:
    bad.append(("support", "what a tip helps with"))
  if "Totally optional. The site and the digest stay free either way." not in support: bad.append(("support", "optional line"))
  if "Camp Conditions is a small Australian business, not a charity. Tips are voluntary and are not tax-deductible. The site and the digest stay free whether or not you chip in. The Supporter Pack is a thank-you: a planning checklist of official links and a blank logbook. It is not live conditions and not official advice. Always check the official source before you go. If something is wrong with the download, email us and we'll help or refund you.<br>Camp Conditions · ABN 35 589 319 392" not in support:
    bad.append(("support", "small print"))
  if "As a thank-you, supporters get the Supporter Pack — an All-Year Trip-Prep Kit and a printable Camp Logbook. It's our way of saying thanks." not in support or "You can download it straight after you chip in." not in support:
    bad.append(("support", "gift lines"))
  if "<title>Chip in | CampConditions.au</title>" not in support: bad.append(("support", "title"))
  if 'content="A one-off tip to help keep CampConditions.au free. The site and the weekly digests stay free either way."' not in support: bad.append(("support", "meta"))
  support_copy = re.sub(r"https://donate\.stripe\.com/\S+", "", support)
  if re.search(r"\bdonation\b|\bdonate\b|always free|forever free|\brecurring\b", support_copy, re.I):
    bad.append(("support", "donate, always/forever free or recurring wording"))
  support_footer = support.split("<footer>", 1)[-1].split("</footer>", 1)[0]
  support_main = support.split("<main>", 1)[-1].split("</main>", 1)[0]
  if support_footer.count("<p>") != 1 or "Site built" not in support_footer or "without warranty" not in support_footer: bad.append(("support", "standard footer"))
  for link in ('href="/about/"', 'href="/support/"', 'href="/faq/"', 'href="/about-the-data/"', 'href="/closures-this-weekend/"', 'href="/privacy/"', 'href="/terms/"', 'href="/status.json"', 'href="/llms.txt"'):
    if link not in support_footer: bad.append(("support", "footer " + link))
  for marker in ("DataVic", "Explore Outdoors", "Parks Victoria", "DEECA", "Vicmap", "cfa.vic.gov.au", "NPWS", "QSpatial", "Rural Fire Service", 'href="/about/#vic-sources"', 'href="/about/#nsw-sources"', 'href="/about/#qld-sources"'):
    if marker in support_footer or marker in support_main: bad.append(("support", "data attribution " + marker))
  if 'class="banner-row"' not in support or 'class="tip-btn"' not in support_main: bad.append(("support", "header or tips"))
  # Static unpaid fallback for /support/thanks/. No gift or download in the built HTML; the function adds those only after a paid session. Not in the sitemap.
  thanks_path = os.path.join(D, "support", "thanks", "index.html")
  thanks = open(thanks_path, encoding="utf-8").read() if os.path.isfile(thanks_path) else ""
  if not thanks: bad.append(("/support/thanks/", "missing"))
  else:
    thanks_head = thanks.split("<main>", 1)[0]
    thanks_main = thanks.split("<main>", 1)[-1].split("</main>", 1)[0]
    thanks_footer = thanks.split("<footer>", 1)[-1].split("</footer>", 1)[0] if "<footer>" in thanks else ""
    if "<title>Thanks | CampConditions.au</title>" not in thanks: bad.append(("/support/thanks/", "title"))
    if '<meta name="robots" content="noindex">' not in thanks_head: bad.append(("/support/thanks/", "noindex"))
    if "<h1>Thanks for chipping in</h1>" not in thanks_main: bad.append(("/support/thanks/", "heading"))
    if "Your tip helps keep CampConditions.au free for everyone. Thank you." not in thanks_main: bad.append(("/support/thanks/", "thanks line"))
    if "If something is wrong, email us at <a href=\"mailto:campconditions@outlook.com\">campconditions@outlook.com</a> and we'll help or refund you." not in thanks_main:
      bad.append(("/support/thanks/", "help line"))
    if '<a class="back-map" href="/">← Back to the camps</a>' not in thanks_main: bad.append(("/support/thanks/", "back to the camps"))
    if thanks_footer.count("<p>") != 1 or "Site built" not in thanks_footer or "© 2026 Camp Conditions · ABN 35 589 319 392 · CampConditions.au" not in thanks_footer:
      bad.append(("/support/thanks/", "ABN footer"))
    for link in ('href="/about/"', 'href="/support/"', 'href="/faq/"', 'href="/about-the-data/"', 'href="/closures-this-weekend/"', 'href="/privacy/"', 'href="/terms/"', 'href="/status.json"', 'href="/llms.txt"'):
      if link not in thanks_footer: bad.append(("/support/thanks/", "footer " + link))
    for marker_name in ("DataVic", "Explore Outdoors", "Parks Victoria", "DEECA", "Vicmap", "cfa.vic.gov.au", "NPWS", "QSpatial", "Rural Fire Service"):
      if marker_name in thanks_footer or marker_name in thanks_main: bad.append(("/support/thanks/", "data attribution " + marker_name))
    if re.search(r"supporter pack|thank-you gift|\bdonation\b|\bdonate\b|\balways\b|\bforever\b|recurring|download|session_id|URLSearchParams|location\.search", thanks_main, re.I):
      bad.append(("/support/thanks/", "gift, donate, session or download wording"))
    if "<script" in thanks_main: bad.append(("/support/thanks/", "must not include a page script"))
    if 'class="banner-row brand-row"' not in thanks_head or thanks.count('class="banner-row') != 2: bad.append(("/support/thanks/", "header rows"))
    if "<loc>https://campconditions.au/support/thanks/</loc>" in sitemap_xml: bad.append(("sitemap", "/support/thanks/ must be omitted"))
    if "https://campconditions.au/support/thanks/" in open(os.path.join(D, "llms.txt"), encoding="utf-8").read():
      bad.append(("llms.txt", "/support/thanks/ must be omitted"))
  thanks_fn = os.path.join(root, "functions", "support", "thanks", "index.js")
  pack_fn = os.path.join(root, "functions", "api", "supporter-pack.js")
  pack_bin = os.path.join(root, "functions", "_lib", "supporter-pack.bin")
  pack_lib = os.path.join(root, "functions", "_lib", "supporter-pack.js")
  if not os.path.isfile(thanks_fn) or not os.path.isfile(pack_fn) or not os.path.isfile(pack_lib):
    bad.append(("/support/thanks/", "pages function missing"))
  else:
    fn_src = open(thanks_fn, encoding="utf-8").read() + open(pack_fn, encoding="utf-8").read() + open(pack_lib, encoding="utf-8").read()
    if "customer_details" in fn_src and "publicSessionFacts" not in fn_src:
      bad.append(("/support/thanks/", "function must discard payer details"))
    if "console.log" in fn_src or "console.info" in fn_src or "console.debug" in fn_src:
      bad.append(("/support/thanks/", "function must not log"))
    if "resend" in fn_src.lower() or "mailto:" in fn_src and "campconditions@outlook.com" not in fn_src:
      bad.append(("/support/thanks/", "function must not send email"))
    if 'from "../_lib/supporter-pack.bin"' not in open(pack_fn, encoding="utf-8").read():
      bad.append(("/support/thanks/", "pack must be imported as a binary module"))
  pack_sha = "20431b3c2c5d465e2457fccb1b6a23c77dd2e39d7cd45fdea610b683fdbe307d"
  if not os.path.isfile(pack_bin):
    bad.append(("/support/thanks/", "pack binary missing from the function sources"))
  elif hashlib.sha256(open(pack_bin, "rb").read()).hexdigest() != pack_sha:
    bad.append(("/support/thanks/", "pack binary hash"))
  else:
    _pack_bytes = open(pack_bin, "rb").read()
    _pack_blob = [_pack_bytes]
    for _m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", _pack_bytes, re.S):
      for _cand in (_m.group(1), _m.group(1).strip()):
        try:
          _pack_blob.append(zlib.decompress(_cand))
          break
        except Exception:
          pass
    _pack_blob = b"".join(_pack_blob)
    for _url in (
      "https://alerts.dbca.wa.gov.au/",
      "https://parkstay.dbca.wa.gov.au/",
      "https://www.mainroads.wa.gov.au/travelmap/",
      "https://www.emergency.wa.gov.au/",
      "https://exploreparks.dbca.wa.gov.au/campfires-firewood-and-cooking-appliances",
      "https://www.dfes.wa.gov.au/hazard-information/bushfire/total-fire-ban",
      "https://www.fuelwatch.wa.gov.au/",
      "https://parkbookings.nt.gov.au/Web/",
      "https://roadreport.nt.gov.au/",
      "https://www.pfes.nt.gov.au/fire-and-rescue-service",
      "https://www.pfes.nt.gov.au/fire-and-rescue-service/fire-safety",
    ):
      if _url.encode() not in _pack_blob:
        bad.append(("/support/thanks/", "pack missing official link", _url))
  for rel in (
    "supporter-pack.pdf",
    "supporter-pack.bin",
    os.path.join("support", "thanks", "supporter-pack.pdf"),
    os.path.join("support", "thanks", "supporter-pack.bin"),
    os.path.join("_lib", "supporter-pack.pdf"),
    os.path.join("_lib", "supporter-pack.bin"),
    os.path.join("functions", "_lib", "supporter-pack.bin"),
  ):
    if os.path.isfile(os.path.join(D, rel)):
      bad.append(("/support/thanks/", "pack must not be a public static file"))
  # The Pages Function is unit-tested below with a mocked Stripe retrieve (no live key).
  pack_test = subprocess.run(["node", "--import", "./scripts/bin-hooks.js", "--input-type=module", "-e", r"""
import { readFileSync } from "node:fs";
import { PACK_TTL_SECONDS, isPaidSession, makeDownloadPath, paidThanksHtml, publicSessionFacts, readDownload, retrievePaidSession, sessionIdFromQuery, signDownload } from "./functions/_lib/supporter-pack.js";
import { onRequestGet as thanksGet } from "./functions/support/thanks/index.js";
import { onRequestGet as packGet } from "./functions/api/supporter-pack.js";

const sid = "cs_test_paidSessionExample0001";
const secret = "preview-signing-secret-not-used-live";
const envBase = { STRIPE_CHECKOUT_READ_KEY: "sk_test_preview", STRIPE_LIVEMODE: "false", PACK_SIGNING_SECRET: secret };

const facts = publicSessionFacts({
  id: sid, payment_status: "paid", status: "complete", livemode: false,
  amount_total: 500, currency: "aud",
  customer_details: { email: "payer@example.com" }, customer_email: "payer@example.com"
});
if (facts.customer_details || facts.customer_email || facts.email) { console.error("pii leaked into facts"); process.exit(1); }
if (!isPaidSession(facts, false) || isPaidSession(facts, true)) { console.error("livemode gate"); process.exit(1); }
if (sessionIdFromQuery("not-a-session") || sessionIdFromQuery("cs_live_;drop")) { console.error("session id"); process.exit(1); }

const path = await makeDownloadPath(secret, sid, Date.now());
const params = Object.fromEntries(new URL("https://campconditions.au" + path).searchParams);
const ok = await readDownload(secret, params);
if (!ok || ok.sessionId !== sid) { console.error("sign/read"); process.exit(1); }
const expired = await readDownload(secret, params, Date.now() + (PACK_TTL_SECONDS + 120) * 1000);
if (expired) { console.error("expiry"); process.exit(1); }
const bad = await readDownload(secret, { ...params, sig: "0".repeat(params.sig.length) });
if (bad) { console.error("bad sig"); process.exit(1); }

let seenEmail = false;
const paidFetch = async (url, init) => {
  if (String(init.headers.Authorization || "").includes("sk_test_preview") === false) process.exit(1);
  return new Response(JSON.stringify({
    id: sid, payment_status: "paid", status: "complete", livemode: false,
    customer_details: { email: "payer@example.com" }, customer_email: "payer@example.com"
  }), { status: 200 });
};
const retrieved = await retrievePaidSession({ ...envBase, }, sid, paidFetch);
if (!retrieved.paid || retrieved.facts.email || retrieved.facts.customer_details) { console.error("retrieve pii"); process.exit(1); }

const unpaidFetch = async () => new Response(JSON.stringify({ id: sid, payment_status: "unpaid", status: "open", livemode: false }), { status: 200 });
const unpaid = await retrievePaidSession(envBase, sid, unpaidFetch);
if (unpaid.paid) { console.error("unpaid treated paid"); process.exit(1); }

const shell = "<html><head><title>Thanks | CampConditions.au</title><meta name=\"robots\" content=\"noindex\"></head><body><header><div class=\"banner-row\"></div><div class=\"banner-row\"></div></header><main><h1>Thanks for chipping in</h1><p>Your tip helps keep CampConditions.au free for everyone. Thank you.</p></main><footer><p>ABN</p></footer></body></html>";
const paidPage = paidThanksHtml(shell, path);
if (!paidPage.includes("Download the Supporter Pack (PDF)") || !paidPage.includes(path.replaceAll("&", "&amp;")) || paidPage.includes("payer@example.com") || paidPage.includes("customer_details")) { console.error("paid html"); process.exit(1); }
if (!paidPage.includes("It genuinely helps keep CampConditions.au free for everyone.") || !paidPage.includes("with the download")) { console.error("paid copy"); process.exit(1); }

const plain = "<html><main><h1>Thanks for chipping in</h1><p>Your tip helps keep CampConditions.au free for everyone. Thank you.</p></main></html>";
const env = {
  ...envBase,
  STRIPE_FETCH: paidFetch,
  PACK_BYTES: new Uint8Array([37, 80, 68, 70]),
  ASSETS: { fetch: async () => new Response(plain, { status: 200, headers: { "content-type": "text/html" } }) }
};
const thanksPaid = await thanksGet({ request: new Request("https://campconditions.au/support/thanks/?session_id=" + sid), env });
const thanksPaidHtml = await thanksPaid.text();
if (thanksPaid.status !== 200 || !thanksPaidHtml.includes("Download the Supporter Pack") || thanksPaidHtml.includes("payer@example.com")) { console.error("thanks paid"); process.exit(1); }
const thanksPlain = await thanksGet({ request: new Request("https://campconditions.au/support/thanks/?session_id=cs_test_nope"), env: { ...env, STRIPE_FETCH: unpaidFetch } });
const thanksPlainHtml = await thanksPlain.text();
if (!thanksPlainHtml.includes("Your tip helps keep CampConditions.au free for everyone") || thanksPlainHtml.includes("Download the Supporter Pack")) { console.error("thanks unpaid"); process.exit(1); }

const packRes = await packGet({ request: new Request("https://campconditions.au" + path), env });
if (packRes.status !== 200 || packRes.headers.get("content-type") !== "application/pdf") { console.error("pack status " + packRes.status); process.exit(1); }
const packDenied = await packGet({ request: new Request("https://campconditions.au/api/supporter-pack?sid=" + sid + "&exp=1&sig=dead"), env });
if (packDenied.status !== 403) { console.error("pack must reject a bad token"); process.exit(1); }

const src = readFileSync("./functions/_lib/supporter-pack.js", "utf8") + readFileSync("./functions/support/thanks/index.js", "utf8") + readFileSync("./functions/api/supporter-pack.js", "utf8");
if (src.includes("console.log") || /resend/i.test(src)) { console.error("log or email send"); process.exit(1); }
"""], cwd=root, capture_output=True, text=True)
  if pack_test.returncode != 0:
    bad.append(("/support/thanks/", "function tests: " + (pack_test.stderr or pack_test.stdout)[-240:]))
  for line in ("/nsw/camp/bulahdelah-rest-area/ /nsw/camp/lions-park-bulahdelah/ 301", "/nsw/camp/red-devil-camping/ /nsw/camp/red-devils-campsite/ 301",
               "/tas/camp/new-pelion-hut-tas-list-cs-62194 /tas/camp/new-pelion-hut/ 301",
               "/tas/camp/waterfall-valley-hut-tas-list-cs-62192/ /tas/camp/waterfall-valley-hut/ 301",
               "/tas/camp/windermere-hut-tas-list-cs-62186 /tas/camp/windermere-hut/ 301",
               "/tas/camp/wild-dog-creek-campsite-tas-list-cs-62066/ /tas/camp/wild-dog-creek-campsite/ 301",
               "/nsw/camp/proposed-comeroo-camping-area/ /nsw/camp/comeroo-campground/ 301",
               "/qld/camp/carter-creek-camping-area-n8084810873/ /qld/camp/carter-creek-camping-area/ 301"):
    if line not in redirects: bad.append(("_redirects", line))
  if os.path.isdir(os.path.join(D, "nsw", "camp", "proposed-comeroo-camping-area")):
    bad.append(("comeroo", "old proposed slug still built"))
  if not os.path.isfile(os.path.join(D, "nsw", "camp", "comeroo-campground", "index.html")):
    bad.append(("comeroo", "renamed page missing"))
  if os.path.isdir(os.path.join(D, "qld", "camp", "carter-creek-camping-area-n8084810873")):
    bad.append(("carter creek", "osm duplicate still built"))
  if not os.path.isfile(os.path.join(D, "qld", "camp", "carter-creek-camping-area", "index.html")):
    bad.append(("carter creek", "qpws page missing"))
  terms = open(os.path.join(D, "terms", "index.html"), encoding="utf-8").read()
  if "Terms of use" not in terms or "as is, without warranty" not in terms or "Victoria." not in terms or "New South Wales." not in terms or "governing law" in terms.lower(): bad.append(("terms", "wording"))
  if "NPWS" not in about or "NSW Rural Fire Service" not in about or "Spatial Services" not in about or "livetraffic.com" not in about: bad.append(("about", "nsw credits"))
  if about.count("DataVic and Explore Outdoors") != 1: bad.append(("about", "datavic credit"))
  if 'id="vic-sources"' not in about or 'id="nsw-sources"' not in about: bad.append(("about", "source anchors"))
  home_footer = home.split("<footer>", 1)[-1].split("</footer>", 1)[0]
  vic_footer = vic.split("<footer>", 1)[-1].split("</footer>", 1)[0]
  nsw_footer = nsw_html.split("<footer>", 1)[-1].split("</footer>", 1)[0]
  _footer_p = 3 + (1 if os.path.isdir(os.path.join(D, "qld")) else 0) + (1 if os.path.isdir(os.path.join(D, "sa")) else 0) + (1 if os.path.isdir(os.path.join(D, "tas")) else 0) + (1 if os.path.isdir(os.path.join(D, "nt")) else 0) + (1 if os.path.isdir(os.path.join(D, "wa")) else 0)
  if home_footer.count("<p>") != _footer_p or 'href="/about/#vic-sources"' not in home_footer or 'href="/about/#nsw-sources"' not in home_footer:
    bad.append(("/", "footer lines"))
  if vic_footer.count("<p>") != 2 or 'href="/about/#vic-sources"' not in vic_footer or "nsw-sources" in vic_footer or "Victoria: DataVic, Explore Outdoors and Parks Victoria" not in vic_footer:
    bad.append(("/vic/", "footer lines"))
  if nsw_footer.count("<p>") != 2 or 'href="/about/#nsw-sources"' not in nsw_footer or "vic-sources" in nsw_footer or "NPWS camping areas" not in nsw_footer:
    bad.append(("/nsw/", "footer lines"))
  qld_index = os.path.join(D, "qld", "index.html")
  if os.path.isfile(qld_index):
    qld_footer = open(qld_index, encoding="utf-8").read().split("<footer>", 1)[-1].split("</footer>", 1)[0]
    if qld_footer.count("<p>") != 2 or "QPWS camping grounds" not in qld_footer or 'href="/about/#qld-sources"' not in qld_footer or "vic-sources" in qld_footer:
      bad.append(("/qld/", "footer attribution"))
  privacy_footer = open(os.path.join(D, "privacy", "index.html"), encoding="utf-8").read().split("<footer>", 1)[-1].split("</footer>", 1)[0]
  if "Victoria: DataVic, Explore Outdoors and Parks Victoria" not in privacy_footer or "NPWS camping areas" not in privacy_footer:
    bad.append(("privacy", "footer attribution"))
  if "Data and attribution" in home_footer or "Data and attribution" in vic_footer or "Data and attribution" in nsw_footer:
    bad.append(("footer", "long attribution"))
  home_map_file = open(os.path.join(D, "map-points", "home.json"), "rb").read()
  # Budget per build: two states 110 kB gzip, three states 140 kB.
  _map_budget = 220000 if os.path.isdir(os.path.join(D, "tas")) else (180000 if os.path.isdir(os.path.join(D, "sa")) else (140000 if os.path.isdir(os.path.join(D, "qld")) else 110000))
  if not home_map_file.startswith(b"[[") or len(gzip.compress(home_map_file)) > _map_budget:
    bad.append(("home.json", f"raw {len(home_map_file)} gzip {len(gzip.compress(home_map_file))}"))
  _region = "Victoria, New South Wales, Northern Territory, Queensland, South Australia, Tasmania and Western Australia, Australia" if os.path.isdir(os.path.join(D, "wa")) else "Victoria, New South Wales, Northern Territory, Queensland, South Australia and Tasmania, Australia" if os.path.isdir(os.path.join(D, "nt")) else "Victoria, New South Wales, Queensland, South Australia and Tasmania, Australia" if os.path.isdir(os.path.join(D, "tas")) else ("Victoria, New South Wales, Queensland and South Australia, Australia" if os.path.isdir(os.path.join(D, "sa")) else ("Victoria, New South Wales and Queensland, Australia" if os.path.isdir(os.path.join(D, "qld")) else "Victoria and New South Wales, Australia"))
  if feed.get("region") != _region: bad.append(("status.json", feed.get("region")))
  joined = " ".join(feed.get("attribution") or [])
  if "Victoria:" not in feed.get("disclaimer", "") or "New South Wales:" not in feed.get("disclaimer", ""): bad.append(("status.json", "disclaimer"))
  for credit in ("NPWS Visitor Area", "NSW Rural Fire Service", "Spatial Services", "livetraffic.com"):
    if credit not in joined and credit not in feed.get("disclaimer", ""): bad.append(("status.json", credit))
  if states.region_id(states.by_slug("nsw"), 151.2153, -33.8568) != "sydney": bad.append(("regions", "sydney"))
  if states.region_id(states.by_slug("nsw"), 146.550606, -34.753557) != "riverina": bad.append(("regions", "riverina"))
  if os.path.isdir(os.path.join(D, "nsw", "nsw")): bad.append(("/nsw/nsw/", "still built"))
  for place_name in ("Goulburn", "Wagga Wagga", "Albury", "Orange", "Bathurst", "Tamworth", "Armidale", "Broken Hill", "Port Macquarie", "Coffs Harbour"):
    place = next(row for row in nsw_towns if row["name"] == place_name)
    closest = nearest_camps(place, 1)[0]
    gap = town_km(place["lat"], place["lon"], closest["lat"], closest["lon"])
    if gap > 15: bad.append((place_name, closest["name"] + " " + str(round(gap, 1))))
  for place_name in ("Dubbo", "Tumut"):
    place = next(row for row in nsw_towns if row["name"] == place_name)
    closest = nearest_camps(place, 1)[0]
    if town_km(place["lat"], place["lon"], closest["lat"], closest["lon"]) > 40: bad.append((place_name, closest["name"]))
  for camp in nsw_camps:
    page = os.path.join(D, camp["url"].lstrip("/"), "index.html")
    if not os.path.isfile(page):
      continue
    heading = re.search(r"<h1>([^<]*)</h1>", open(page, encoding="utf-8").read())
    if not heading or ", near " not in heading.group(1):
      continue
    place = heading.group(1).split(", near ", 1)[1].split(",")[0].strip()
    place = re.sub(r" \((?:south|north|\d+)\)$", "", place)
    if place.casefold() not in town_names: bad.append((camp["slug"], "near " + place)); break
  nsw_fix = json.load(open(os.path.join(root, "data", "manual-corrections-nsw.json"), encoding="utf-8"))
  if not nsw_fix.get("n1811163531", {}).get("exclude") or "new:lions-park-bulahdelah" not in nsw_fix: bad.append(("nsw corrections", "bulahdelah"))
  nsw_names = {c.get("name") for c in nsw_camps}
  if "Bulahdelah Rest Area" in nsw_names: bad.append(("nsw corrections", "bulahdelah rest area still built"))
  lions = next((c for c in nsw_camps if c.get("name") == "Lions Park, Bulahdelah"), None)
  if not lions or lions.get("region") != "north-coast-nsw": bad.append(("nsw corrections", "lions park bulahdelah"))
  if "Lions Park, Numurkah" in nsw_names or "Gloryvale Reserve Campgrounds" in {c.get("name") for c in vic_feed}: bad.append(("corrections", "state crossover"))
  npws = [c for c in nsw_camps if c.get("source") == "npws"]
  if len(npws) < 700: bad.append(("nsw", "npws count " + str(len(npws))))
  ratings = ("None", "No Rating", "Moderate", "High", "Extreme", "Catastrophic")
  closed_npws = []
  for camp in npws:
    closure = camp.get("closure") or {}
    if camp.get("status") == "closed":
      if not str(closure.get("desc") or "").strip() or not str(closure.get("source_url") or "").startswith("https://www.nationalparks.nsw.gov.au/"):
        bad.append((camp.get("slug"), "closed without alert")); break
      closed_npws.append(camp)
    elif camp.get("status") != "check" or closure:
      bad.append((camp.get("slug"), "npws status")); break
  if len(closed_npws) < 1:
    print("SKIPPED: nsw no alert closure - no closed NPWS camp in this build")
  fire_pages = 0
  for camp in nsw_camps:
    page = os.path.join(D, "nsw", "camp", camp["slug"], "index.html")
    if not os.path.isfile(page):
      continue
    html_page = open(page, encoding="utf-8").read()
    if 'name="states" value="nsw" checked' not in html_page or 'name="states" value="vic" checked' in html_page:
      bad.append((camp["slug"], "signup states")); break
    main = html_page.split("<main>", 1)[-1]
    if html_page.count('class="banner-row') != 2: bad.append((camp["slug"], "header rows")); break
    if "Total fire ban:" in html_page.split("<main>", 1)[0]: bad.append((camp["slug"], "fire in header")); break
    if "Total fire ban:" not in main:
      continue
    fire_pages += 1
    if '<h2 class="fire-head"' not in main or ">Fire Ratings</h2>" not in main: bad.append((camp["slug"], "fire heading")); break
    if ">NSW RFS</a>" in main: bad.append((camp["slug"], "inline rfs link")); break
    if "https://www.rfs.nsw.gov.au/feeds/fdrToban.xml" not in html_page: bad.append((camp["slug"], "fire source")); break
    if "© State of New South Wales (NSW Rural Fire Service)." not in html_page: bad.append((camp["slug"], "rfs attribution")); break
    loc = re.search(r"Location: (-?\d+(?:\.\d+)?), (-?\d+(?:\.\d+)?)", main)
    link = re.search(r'href="(https://www.rfs.nsw.gov.au/fire-information/fdr-and-tobans\?[^"]+)"', main)
    href = html.unescape(link.group(1)) if link else ""
    query = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
    same = loc and query.get("lat") and query.get("lng") and abs(float(query["lat"][0]) - float(loc.group(1))) < 1e-6 and abs(float(query["lng"][0]) - float(loc.group(2))) < 1e-6
    if not same or "fullAddress" not in query or not query.get("placeId"):
      bad.append((camp["slug"], "rfs deep link")); break
    if not any(token in main for token in ratings): bad.append((camp["slug"], "fire rating")); break
    if main.count('class="banner-row"'): bad.append((camp["slug"], "banner in page")); break
  if fire_pages < 1: bad.append(("nsw", "no fire danger line"))
  districts = ("Central", "East Gippsland", "Mallee", "North Central", "North East", "Northern Country", "South West", "West and South Gippsland", "Wimmera")
  cfa_pages = 0
  for camp in vic_feed:
    page = os.path.join(D, "vic", "camp", camp["slug"], "index.html")
    if not os.path.isfile(page):
      continue
    html_page = open(page, encoding="utf-8").read()
    main = html_page.split("<main>", 1)[-1]
    if html_page.count('class="banner-row') != 2: bad.append((camp["slug"], "header rows")); break
    if "Check CFA fire danger" not in main:
      continue
    cfa_pages += 1
    if '<h2 class="fire-head"' not in main or ">Fire Ratings</h2>" not in main or "Total fire ban:" not in main:
      bad.append((camp["slug"], "cfa heading")); break
    if "fdrToban.xml" in main or "Check Live Traffic NSW" in main:
      bad.append((camp["slug"], "nsw fire on victoria")); break
    link = re.search(r'href="(https://www.cfa.vic.gov.au/warnings-and-restrictions/fire-bans-ratings-and-restrictions/total-fire-bans-fire-danger-ratings/[a-z-]+-fire-district)"', main)
    if not link: bad.append((camp["slug"], "cfa deep link")); break
    if not any(name + ":" in main for name in districts): bad.append((camp["slug"], "cfa district")); break
    if "https://www.cfa.vic.gov.au/cfa/rssfeed/tfbfdrforecast_rss.xml" not in html_page or "CC BY 4.0" not in html_page:
      bad.append((camp["slug"], "cfa attribution")); break
    if "Issued " not in main and "Fetched " not in main: bad.append((camp["slug"], "cfa issued")); break
  cfa_src = (feed.get("sources") or {}).get("cfa_fdr") or {}
  cfa_ok = cfa_src.get("ok")
  if not cfa_src.get("url") or "ok" not in cfa_src: bad.append(("status.json", "cfa source"))
  if not cfa_ok and not (cfa_src.get("error") or cfa_src.get("fallback")): bad.append(("status.json", "cfa failure hidden"))
  if cfa_pages < 1200 and (cfa_ok or cfa_src.get("fallback")): bad.append(("vic", f"cfa fire lines {cfa_pages}"))
  if cfa_pages < 1200 and not cfa_ok and not cfa_src.get("fallback"): warnings.append(("vic", f"cfa feed unavailable; fire lines {cfa_pages}"))
  import cfa_conditions
  sample_rss = """<?xml version="1.0"?><rss version="2.0"><channel><item><title>Day</title><link>https://www.cfa.vic.gov.au/example</link><description>&lt;p&gt;Today, example is not currently a day of Total Fire Ban.&lt;/p&gt;&lt;p&gt;Mallee: NO - RESTRICTIONS MAY APPLY&lt;/p&gt;&lt;p&gt;Fire Danger Ratings&lt;/p&gt;&lt;p&gt;Mallee: MODERATE&lt;/p&gt;</description></item><item><title>Next</title><link>https://www.cfa.vic.gov.au/example</link><description>&lt;p&gt;Tomorrow, example.&lt;/p&gt;&lt;p&gt;Mallee: YES&lt;/p&gt;&lt;p&gt;Fire Danger Ratings&lt;/p&gt;&lt;p&gt;Mallee: HIGH&lt;/p&gt;</description></item><item><title>Skip</title><link>https://www.cfa.vic.gov.au/example</link><description>&lt;p&gt;Fri, example is not currently a day of Total Fire Ban.&lt;/p&gt;&lt;p&gt;Mallee: YES&lt;/p&gt;&lt;p&gt;Fire Danger Ratings&lt;/p&gt;&lt;p&gt;Mallee: EXTREME&lt;/p&gt;</description></item></channel></rss>"""
  sample_parsed = cfa_conditions.parse_cfa(sample_rss)
  sample_today = sample_parsed["today"].get("mallee") or {}
  if sample_today.get("today") != "Moderate" or sample_today.get("ban_today") != "No - restrictions may apply":
    bad.append(("cfa parse", str(sample_today)))
  if (sample_parsed["tomorrow"].get("mallee") or {}).get("today") != "High" or "extreme" in json.dumps(sample_parsed).lower():
    bad.append(("cfa parse", "day window"))
  dated_rss = """<?xml version="1.0"?><rss version="2.0"><channel><item><title>Day</title><link>https://www.cfa.vic.gov.au/example</link><description>&lt;p&gt;Today, Wed, 28 Oct 2026 is not currently a day of Total Fire Ban.&lt;/p&gt;&lt;p&gt;Mallee: NO - RESTRICTIONS MAY APPLY&lt;/p&gt;&lt;p&gt;Fire Danger Ratings&lt;br/&gt;Bureau of Meteorology forecast issued at: Wednesday, 28 October 2026 05:30 AM&lt;/p&gt;&lt;p&gt;Mallee: MODERATE&lt;/p&gt;</description></item><item><title>Next</title><link>https://www.cfa.vic.gov.au/example</link><description>&lt;p&gt;Tomorrow, Thu, 29 Oct 2026.&lt;/p&gt;&lt;p&gt;Mallee: NO - RESTRICTIONS MAY APPLY&lt;/p&gt;&lt;p&gt;Fire Danger Ratings&lt;/p&gt;&lt;p&gt;Mallee: HIGH&lt;/p&gt;</description></item></channel></rss>"""
  dated = cfa_conditions.forecast_days(dated_rss)
  if (dated.get("2026-10-28") or {}).get("issued") != "Wednesday, 28 October 2026 05:30 AM": bad.append(("cfa parse", "issued"))
  if ((dated.get("2026-10-28") or {}).get("districts") or {}).get("mallee", {}).get("rating") != "Moderate": bad.append(("cfa parse", "dated today"))
  if ((dated.get("2026-10-29") or {}).get("districts") or {}).get("mallee", {}).get("rating") != "High": bad.append(("cfa parse", "dated tomorrow"))
  fresh_now = __import__("datetime").datetime(2026, 10, 28, 18, 0, tzinfo=facts.MELBOURNE)
  fresh = {"fetched": "2026-10-28T08:39:00+11:00", "days": dated}
  fresh_window = cfa_conditions.cache_window(fresh, fresh_now)
  if not fresh_window or not fresh_window[0] or not fresh_window[1]: bad.append(("cfa cache", "fresh window"))
  old = {"fetched": "2026-10-27T08:00:00+11:00", "days": dated}
  if cfa_conditions.cache_window(old, fresh_now) is not None: bad.append(("cfa cache", "over 24 hours"))
  other_day = {"fetched": "2026-10-28T08:39:00+11:00", "days": {"2026-10-11": dated["2026-10-28"]}}
  if cfa_conditions.cache_window(other_day, fresh_now) is not None: bad.append(("cfa cache", "other day"))
  if cfa_conditions.fetched_phrase("2026-10-28T08:39:00+11:00") != "28 October 2026, 8:39 AM AEDT": bad.append(("cfa cache", "fetched phrase"))
  if "Country Fire Authority" not in " ".join(feed.get("attribution") or []): bad.append(("status.json", "cfa credit"))
  home_visible = re.sub(r"<script[\s\S]*?</script>", "", home)
  if "Total fire ban:" in home_visible or "NPWS alerts:" in home_visible or "Official NPWS wording" in home_visible:
    bad.append(("/", "nsw conditions on victoria"))
  if npws:
    sample = os.path.join(D, "nsw", "camp", npws[0]["slug"], "index.html")
    if os.path.isfile(sample):
      sample_html = open(sample, encoding="utf-8").read()
      if "no road or track closures were found" in sample_html or "<h2>Facilities</h2>" in sample_html:
        bad.append((npws[0]["slug"], "invented detail"))
  if closed_npws:
    closed_html = open(os.path.join(D, "nsw", "camp", closed_npws[0]["slug"], "index.html"), encoding="utf-8").read()
    if "NPWS alert" not in closed_html or "badge closed" not in closed_html or "Official NPWS wording" not in closed_html or "Alert dated" not in closed_html: bad.append((closed_npws[0]["slug"], "closed page"))
  import contacts as _contacts
  _npws_line = _npws_pages = _npws_web = 0
  _nsw_rest = [c for c in nsw_camps if c.get("category") == "Rest area"]
  _nsw_rest_ok = 0
  for camp in nsw_camps:
    page = os.path.join(D, "nsw", "camp", camp["slug"], "index.html")
    if not os.path.isfile(page):
      continue
    html_page = open(page, encoding="utf-8").read()
    if camp.get("source") == "npws":
      _npws_pages += 1
      _npws_site = re.findall(r'<a class="btn" href="([^"]+)"[^>]*>Website</a>', html_page)
      if _npws_site:
        if all(_u.startswith("https://www.nationalparks.nsw.gov.au/") for _u in _npws_site):
          _npws_web += 1
        else:
          bad.append((camp["slug"], "npws website is not an official NPWS page")); break
      if 'href="tel:1300072757"' in html_page and _contacts.NPWS_LABEL in html_page and not re.search(r'href="tel:1300072757">Call 1300 072 757</a>(?! NSW National Parks info line)', html_page):
        _npws_line += 1
      else:
        bad.append((camp["slug"], "npws info line")); break
    elif _contacts.NPWS_LABEL in html_page or "1300 072 757" in html_page:
      bad.append((camp["slug"], "npws line on a camp that is not NPWS")); break
    if camp.get("category") == "Rest area":
      if (_contacts.TFNSW_WEBSITE in html_page and 'href="tel:132213"' in html_page and _contacts.TFNSW_LABEL in html_page
          and "not camping" in html_page and "20 hours" not in html_page
          and "Overnight stays are not confirmed" not in html_page and "Max stay: ask operator" not in html_page):
        _nsw_rest_ok += 1
      else:
        bad.append((camp["slug"], "nsw rest area contact"))
  if _npws_web < 280:
    bad.append(("nsw", "official NPWS park Website buttons %s, expected at least 280" % _npws_web))
  if _npws_line != _npws_pages or _npws_line < 700:
    bad.append(("nsw", "info line %s of %s" % (_npws_line, _npws_pages)))
  if _nsw_rest_ok != len(_nsw_rest):
    bad.append(("nsw", "rest contacts %s of %s" % (_nsw_rest_ok, len(_nsw_rest))))
by_slug = {c["slug"]: c for c in vic_feed}
for slug, region in (
    ("parkers-pines", "high-country"), ("ewarts-flat", "high-country"), ("taylors", "high-country"),
    ("the-island", "high-country"), ("wentworths", "high-country"), ("ingrams", "gippsland"),
):
    camp = by_slug.get(slug)
    if not camp or camp.get("region") != region: bad.append((slug, (camp or {}).get("region")))
for name, region in (
    ("Jerusalem Creek Campground", "high-country"),
    ("Mountaineer Creek Camping Area (Lake Eildon National Park)", "high-country"),
    ("Candlebark Campground", "high-country"),
    ("Lakeside Campground", "high-country"),
    ("Devils Cove Campground", "high-country"),
    ("Barnewall Plains Camping Area", "high-country"),
    ("O'Tooles Flat", "high-country"),
    ("Running Creek Track", "high-country"),
):
    camp = next((c for c in feed["camps"] if c.get("name") == name), None)
    if camp and camp.get("region") != region: bad.append((name, camp.get("region")))
for slug in ("kendalls", "tin-hut", "coopers-creek-camping-area-two", "strachans-campground-grampians-gariwerd-national-park", "teddington-camping-area-kara-kara-national-park"):
    row = next((c for c in feed["camps"] if c.get("slug") == slug), None)
    if not row or row.get("status") == "closed" or row.get("closure"):
        bad.append((slug, "still closed", (row or {}).get("status")))
for slug, reopen in DATED_REOPEN.items():
    if MEL_TODAY >= reopen: continue
    row = next((c for c in feed["camps"] if c.get("slug") == slug), {})
    if row.get("status") != "closed" or (row.get("closure") or {}).get("reopen") != reopen:
        bad.append((slug, row.get("status"), (row.get("closure") or {}).get("reopen")))
thredbo = next((c for c in feed["camps"] if c.get("slug") == "thredbo-diggings-campground"), {})
if MEL_TODAY < "2026-11-01" and (thredbo.get("status") != "closed" or (thredbo.get("closure") or {}).get("reopen") != "2026-11-01"):
    bad.append(("thredbo-diggings-campground", thredbo.get("status"), (thredbo.get("closure") or {}).get("reopen")))
# Peacock Creek (Richmond Range, wet conditions) and Flea Creek (weekday
# closures from 2 Nov) are now closed by NPWS, so they left this list on 30 Oct 2026.
for slug in ("washpools-campground", "cooleman-mountain-campground", "freemans-campground", "willows-campground"):
    row = next((c for c in feed["camps"] if c.get("slug") == slug), None)
    if row and (row.get("status") == "closed" or row.get("closure")):
        bad.append((slug, "false closure"))
paradise_here = [c for c in feed["camps"] if "paradise beach" in (c.get("name") or "").lower() and abs(c.get("lat") + 35.85) < 0.02 and abs(c.get("lon") - 145.28) < 0.02]
if len(paradise_here) != 1:
    bad.append(("paradise beach", [c.get("slug") for c in paradise_here]))
parkers = by_slug.get("parkers-pines") or {}
if parkers.get("status") != "closed" or (parkers.get("closure") or {}).get("reopen") != "2026-12-18":
    bad.append(("parkers-pines", parkers.get("status"), (parkers.get("closure") or {}).get("reopen")))
if parkers.get("upcoming_closure"): bad.append(("parkers-pines", "upcoming"))
ingrams = by_slug.get("ingrams") or {}
if ingrams.get("status") != "closed" or (ingrams.get("closure") or {}).get("reopen") != "2026-12-24":
    bad.append(("ingrams", ingrams.get("status"), (ingrams.get("closure") or {}).get("reopen")))
for slug, reopen in (("ewarts-flat", "2027-05-28"), ("taylors", "2027-05-28"), ("wentworths", "2027-05-28"), ("the-island", "2027-03-05")):
    camp = by_slug.get(slug) or {}
    upcoming = camp.get("upcoming_closure") or {}
    if camp.get("status") == "closed" or camp.get("closure") or upcoming.get("start") != "2027-02-01" or upcoming.get("reopen") != reopen:
        bad.append((slug, camp.get("status"), upcoming.get("start"), upcoming.get("reopen")))
for camp in feed["camps"]:
    upcoming = camp.get("upcoming_closure") or None
    closure = camp.get("closure") or {}
    if upcoming and camp.get("status") == "closed": bad.append((camp.get("slug"), "future closure still closed"))
    if upcoming and upcoming.get("upcoming") is not True: bad.append((camp.get("slug"), "upcoming flag missing"))
_barokee_feed = next((c for c in feed["camps"] if c.get("slug") == "barokee-campground"), None)
if _barokee_feed:
    _barokee_up = _barokee_feed.get("upcoming_closure") or {}
    if _barokee_feed.get("status") == "closed" or _barokee_feed.get("closure") or _barokee_up.get("upcoming") is not True or _barokee_up.get("start") != "2027-04-13":
        bad.append(("barokee-campground", _barokee_feed.get("status"), _barokee_up.get("start"), _barokee_feed.get("closure")))
_otoole_feed = next((c for c in feed["camps"] if c.get("slug") == "o-tooles-flat"), None)
if not _otoole_feed or _otoole_feed.get("status") == "closed" or _otoole_feed.get("closure"):
    bad.append(("o-tooles-flat", "still closed", (_otoole_feed or {}).get("status")))
_otoole_html = ""
_otoole_path = os.path.join(D, "vic", "camp", "o-tooles-flat", "index.html")
if os.path.isfile(_otoole_path):
    _otoole_html = open(_otoole_path, encoding="utf-8").read()
if "This closure may have ended. Parks Victoria expected the works to finish by mid-December; check with Parks Victoria before you go." not in _otoole_html:
    bad.append(("o-tooles-flat", "missing unclear wording"))
if "closed right now" in _otoole_html.lower():
    bad.append(("o-tooles-flat", "still says closed right now"))
_cubby_feed = next((c for c in feed["camps"] if c.get("slug") == "cubby-s-camp"), None)
if not _cubby_feed or _cubby_feed.get("status") != "check" or _cubby_feed.get("closure"):
    bad.append(("status.json", "cubby-s-camp still closed", (_cubby_feed or {}).get("status")))
_cubby_html = ""
_cubby_path = os.path.join(D, "vic", "camp", "cubby-s-camp", "index.html")
if os.path.isfile(_cubby_path):
    _cubby_html = open(_cubby_path, encoding="utf-8").read()
if "This closure may have ended" not in _cubby_html or "check with Parks Victoria before you go." not in _cubby_html:
    bad.append(("status.json", "cubby-s-camp missing unclear wording"))
if "closed right now" in _cubby_html.lower():
    bad.append(("status.json", "cubby-s-camp still says closed right now"))
_cubby_warn = [w for w in (feed.get("closure_warnings") or []) if w.get("slug") == "cubby-s-camp"]
if not any(w.get("kind") == "parksvic_notice_gone" for w in _cubby_warn):
    bad.append(("status.json", "cubby-s-camp missing notice-gone warning", _cubby_warn))
_barokee_html = ""
_barokee_path = os.path.join(D, "nsw", "camp", "barokee-campground", "index.html")
if os.path.isfile(_barokee_path):
    _barokee_html = open(_barokee_path, encoding="utf-8").read()
if _barokee_html and ("closed right now" in _barokee_html.lower() or "Upcoming closure" not in _barokee_html):
    bad.append(("barokee-campground", "page still closed or missing upcoming note"))
if _barokee_html:
    _barokee_quote = "Barokee Campground will be closed from 10am Monday 13 April to 10am Wednesday 30 June 2027 for maintenance."
    _barokee_note = "(NPWS says Monday, but 13 April 2027 is a Tuesday.)"
    if _barokee_quote not in _barokee_html:
        bad.append(("barokee-campground", "official quote changed"))
    if _barokee_quote + " " + _barokee_note not in _barokee_html and html.escape(_barokee_quote) + " " + html.escape(_barokee_note) not in _barokee_html:
        bad.append(("barokee-campground", "missing weekday mismatch note after the official quote"))
if "closure_warnings" not in feed:
    bad.append(("status.json", "closure_warnings missing"))
else:
    for _warn in feed.get("closure_warnings") or []:
        warnings.append(("closure guard", _warn.get("kind"), _warn.get("state"), _warn.get("slug"), _warn.get("start") or _warn.get("expected_finish") or _warn.get("checked")))
    for record in (upcoming, closure):
        if not record: continue
        for key in ("start", "reopen"):
            value = record.get(key) or ""
            if isinstance(value, str) and "T" in value: bad.append((camp.get("slug"), key, value))
def camp_html(slug):
    path = os.path.join(D, "vic", "camp", slug, "index.html")
    return open(path, encoding="utf-8").read() if os.path.isfile(path) else ""
ingrams_html = camp_html("ingrams")
ingrams_block = ingrams_html.split('id="camp-closure"', 1)[-1][:900] if ingrams_html else ""
ingrams_line = re.search(r'<p class="status-line" data-camp="ingrams">(.*?)</p>', ingrams_html or "")
if "Reopens 2026-12-24" not in ingrams_block or "2026-12-23" in ingrams_block or "Upcoming closure" in ingrams_block:
    bad.append(("ingrams", "page date"))
if not ingrams_line or "badge closed" not in ingrams_line.group(1) or 'href="/vic/gippsland/"' not in ingrams_html:
    bad.append(("ingrams", "page status"))
parkers_html = camp_html("parkers-pines")
parkers_block = parkers_html.split('id="camp-closure"', 1)[-1][:900] if parkers_html else ""
if "Reopens 2026-12-18" not in parkers_block or "2026-12-17" in parkers_block or 'href="/vic/high-country/"' not in parkers_html:
    bad.append(("parkers-pines", "page"))
for slug, reopen in (("ewarts-flat", "2027-05-28"), ("taylors", "2027-05-28"), ("wentworths", "2027-05-28"), ("the-island", "2027-03-05")):
    page_html = camp_html(slug)
    block = page_html.split('id="camp-closure"', 1)[-1][:1100] if page_html else ""
    line = re.search(r'<p class="status-line" data-camp="%s">(.*?)</p>' % re.escape(slug), page_html or "")
    if "Upcoming closure" not in block or "Starts 2027-02-01" not in block or "Reopens " + reopen not in block:
        bad.append((slug, "upcoming notice"))
    if not line or "badge closed" in line.group(1) or 'href="/vic/high-country/"' not in page_html:
        bad.append((slug, "still listed closed"))
    if "function melbourneDay" not in page_html or "upcoming_closure" not in page_html:
        bad.append((slug, "refresh script"))
# FAQ, About the data and Closures this weekend: built, linked from every footer,
# in the sitemap with valid lastmod dates, and listed in llms.txt for both states.
def _ld_blocks(text):
    return [json.loads(m) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)]
_info = {"/faq/": "FAQPage", "/about-the-data/": "Dataset", "/closures-this-weekend/": "ItemList"}
for _path, _type in _info.items():
    _fp = os.path.join(D, _path.strip("/"), "index.html")
    if not os.path.isfile(_fp):
        bad.append((_path, "missing")); continue
    _html = open(_fp, encoding="utf-8").read()
    _blocks = _ld_blocks(_html)
    _types = [b.get("@type") for b in _blocks]
    if _type not in _types or "BreadcrumbList" not in _types: bad.append((_path, "json-ld types", _types))
    for _b in _blocks:
        if _b.get("@context") != "https://schema.org": bad.append((_path, "json-ld context"))
    if f'<link rel="canonical" href="https://campconditions.au{_path}"' not in _html: bad.append((_path, "canonical"))
    if national and ("/vic/" not in _html or "/nsw/" not in _html): bad.append((_path, "both states"))
_faq_html = open(os.path.join(D, "faq", "index.html"), encoding="utf-8").read() if os.path.isfile(os.path.join(D, "faq", "index.html")) else ""
for _b in _ld_blocks(_faq_html):
    if _b.get("@type") == "FAQPage":
        _qs = _b.get("mainEntity") or []
        if len(_qs) < 5 or any(not q.get("name") or not (q.get("acceptedAnswer") or {}).get("text") for q in _qs): bad.append(("/faq/", "faq entities"))
        for _q in _qs:
            if html.escape(_q["name"], quote=False) not in _faq_html: bad.append(("/faq/", "question not on page", _q["name"]))
# Every page's JSON-LD names a schema.org context and type.
for r, _, fs in os.walk(D):
    if draft_dir(r): continue
    for f in fs:
        if not f.endswith(".html"): continue
        for _b in _ld_blocks(open(os.path.join(r, f), encoding="utf-8").read()):
            if _b.get("@context") != "https://schema.org" or not _b.get("@type"):
                bad.append((os.path.join(r, f)[len(D):], "json-ld context/type")); break
_home_html = open(os.path.join(D, "index.html"), encoding="utf-8").read()
for _path in _info:
    if f'href="{_path}"' not in _home_html: bad.append(("/", "footer link", _path))
if _home_html.split("<main", 1)[0].count('href="/faq/"') != 1: bad.append(("/", "faq link in header nav"))
_sm_text = _sitemap_all_text(D)
_sm_rows = re.findall(r"<url><loc>https://campconditions.au(.*?)</loc><lastmod>(.*?)</lastmod></url>", _sm_text)
if len(_sm_rows) != len(sm) or len(set(sm)) != len(sm): bad.append(("sitemap", "duplicate or malformed rows"))
for _u, _lm in _sm_rows:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", _lm) or _lm > MEL_TODAY: bad.append(("sitemap", "lastmod", _u, _lm)); break
for _path in _info:
    if _path not in sm: bad.append(("sitemap", "missing", _path))
_llms = open(os.path.join(D, "llms.txt"), encoding="utf-8").read()
if "preview" in _llms.lower(): bad.append(("llms.txt", "preview wording"))
for _path in _info:
    if "https://campconditions.au" + _path not in _llms: bad.append(("llms.txt", "missing", _path))
if national:
    for _name in ("## Victoria", "## New South Wales", "### Victoria regions", "### New South Wales regions"):
        if _name not in _llms: bad.append(("llms.txt", "section", _name))
    _attr_states = 2 + int(os.path.isfile(os.path.join(D, "qld", "index.html"))) + int(os.path.isfile(os.path.join(D, "sa", "index.html"))) + int(os.path.isfile(os.path.join(D, "tas", "index.html"))) + int(os.path.isfile(os.path.join(D, "nt", "index.html"))) + int(os.path.isfile(os.path.join(D, "wa", "index.html")))
    if _llms.count("- Attribution: ") != _attr_states: bad.append(("llms.txt", "attribution per state"))
_headers = open(os.path.join(D, "_headers"), encoding="utf-8").read()
for _path in _info:
    if _path + "*\n  Cache-Control: no-cache" not in _headers: bad.append(("_headers", _path))
# Closures this weekend lists every camp the feed has closed into the weekend.
_wk = open(os.path.join(D, "closures-this-weekend", "index.html"), encoding="utf-8").read() if os.path.isfile(os.path.join(D, "closures-this-weekend", "index.html")) else ""
for _c in feed["camps"]:
    _rec = _c.get("closure") or {}
    if _c.get("status") == "closed" and not _rec.get("reopen"):
        _href = urllib.parse.urlparse(_c.get("url") or "").path
        if _href and f'href="{_href}"' not in _wk: bad.append(("/closures-this-weekend/", "missing closed camp", _c.get("slug")))
# Closures that finish before the weekend, or start after it, must not be listed. This follows
# weekend_rows() in scripts/build.py: a reopen at Saturday 00:00 has ended before the weekend
# window and counts as Friday-ending; a closure that runs past Saturday 00:00 must stay listed.
import datetime as _dtm
try:
  _gen = _dtm.datetime.fromisoformat(feed["generated"])
except (OSError, ValueError):
  _gen = _dtm.datetime.now(_dtm.timezone(_dtm.timedelta(hours=11)))
_today = _gen.date()
_sat = _today - _dtm.timedelta(days=_today.weekday() - 5) if _today.weekday() >= 5 else _today + _dtm.timedelta(days=5 - _today.weekday())
_mon = _sat + _dtm.timedelta(days=2)
_win_start = max(_dtm.datetime.combine(_sat, _dtm.time(0, 0), tzinfo=_gen.tzinfo), _gen)
def _day(value):
  try:
    return _dtm.date.fromisoformat(str(value or "")[:10])
  except ValueError:
    return None
def _record_at(day, clock, instant=None):
  if instant:
    try:
      when = _dtm.datetime.fromisoformat(str(instant))
    except ValueError:
      when = None
    if when is not None:
      if when.tzinfo is None:
        when = when.replace(tzinfo=_gen.tzinfo)
      return when
  try:
    when = _dtm.date.fromisoformat(str(day or "")[:10])
  except ValueError:
    return None
  hour, minute = 0, 0
  match = re.fullmatch(r"(\d{2}):(\d{2})", str(clock or ""))
  if match:
    hour, minute = int(match.group(1)), int(match.group(2))
  return _dtm.datetime.combine(when, _dtm.time(hour, minute), tzinfo=_gen.tzinfo)
# A reopen at Saturday 00:00 is Friday-ending; a Saturday 10:00 reopen runs past the window start.
_sat_midnight = _dtm.datetime.combine(_sat, _dtm.time(0, 0), tzinfo=_gen.tzinfo)
if not (_record_at(_sat.isoformat(), None) <= _sat_midnight):
  bad.append(("/closures-this-weekend/", "saturday midnight reopen should be friday-ending"))
if not (_record_at(_sat.isoformat(), "10:00") > _sat_midnight):
  bad.append(("/closures-this-weekend/", "saturday late reopen should run into the weekend"))
_listed = set(re.findall(r'href="/[a-z]{2,3}/camp/([^/"]+)/"', _wk))
_listed_past_start = 0
for _c in feed["camps"]:
  _slug = _c.get("slug")
  _closed = _c.get("status") == "closed"
  _rec = (_c.get("closure") if _closed else _c.get("upcoming_closure")) or {}
  _start, _end = _day(_rec.get("start")), _day(_rec.get("reopen"))
  _ends = _record_at(_rec.get("reopen"), _rec.get("reopen_time"), _rec.get("reopen_instant"))
  _outdated = bool(_rec.get("outdated"))
  if _slug in _listed and not _closed and not _c.get("upcoming_closure"):
    bad.append(("/closures-this-weekend/", "listed with no closure", _slug))
  if _slug in _listed and _ends is not None and _ends <= _win_start and not _outdated:
    bad.append(("/closures-this-weekend/", "weekday or friday-ending still listed", _slug, str(_ends)))
  if _slug in _listed and not _closed and _start is not None and _start >= _mon:
    bad.append(("/closures-this-weekend/", "starts after the weekend but listed", _slug, str(_start)))
  if _slug in _listed and _ends is not None and _ends > _win_start:
    _listed_past_start += 1
  if _slug not in _listed and _closed and (_ends is None or _ends > _win_start or _outdated):
    # Closed with no end, outdated, or ending after Saturday 00:00: must be listed
    # (no-reopen closures are already checked above).
    if _ends is not None and not _outdated: bad.append(("/closures-this-weekend/", "closed into the weekend but missing", _slug, str(_ends)))
if _listed_past_start < 1:
  bad.append(("/closures-this-weekend/", "no listed closure running past Saturday 00:00"))
# NPWS clock times are kept beside the ISO dates and spoken on the camp page.
if (_b1 or {}).get("start_time") != "14:00" or (_b1 or {}).get("reopen_time") != "10:00":
    bad.append(("alerts", "berlang clock", _b1))
if (_thredbo_hit or {}).get("start_time") or (_thredbo_hit or {}).get("reopen_time"):
    bad.append(("alerts", "thredbo clock", _thredbo_hit))
# Berlang: NPWS closes it from 2pm Sunday 1 November until 10am Saturday 7 November 2026.
_berlang_row = next((c for c in feed["camps"] if (c.get("name") or "").lower().startswith("berlang") and "/nsw/" in (c.get("url") or "")), None)
if _berlang_row and MEL_TODAY <= "2026-11-06":
    _rec = _berlang_row.get("closure") or _berlang_row.get("upcoming_closure") or {}
    if _rec and (_rec.get("reopen") != "2026-11-07" or _rec.get("reopen_time") != "10:00"):
        bad.append(("berlang feed", _rec.get("reopen"), _rec.get("reopen_time")))
    _bp = os.path.join(D, urllib.parse.urlparse(_berlang_row["url"]).path.strip("/"), "index.html")
    _bhtml = open(_bp, encoding="utf-8").read() if os.path.isfile(_bp) else ""
    if _rec and "Reopens 10am Saturday 7 November 2026" not in _bhtml: bad.append(("berlang page", "spoken reopen"))
    if _rec and f'href="{urllib.parse.urlparse(_berlang_row["url"]).path}"' not in _wk: bad.append(("berlang", "not on weekend page"))
# Queensland unit tests: fixtures only, so they run whether or not Queensland is enabled.
import datetime as _qdt
import qld_conditions as qldc
_sq = lambda x, y, d=0.1: [[[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]]
_q_estates = qldc.estate_records({"estates": [
    {"name": "Testa National Park", "type": "National Park", "rings": _sq(150.0, -25.0)},
    {"name": "Paluma Range National Park", "type": "National Park", "rings": _sq(146.0, -19.0)},
    {"name": "Danbulla State Forest", "type": "State Forest", "rings": _sq(145.6, -17.2)},
]})
def _q_rss(items):
    body = "".join(f"<item><title>{t}</title><link>https://parks.qld.gov.au/park-alerts/{i}</link><pubDate>Mon, 02 Nov 2026 09:00:00 +1000</pubDate>"
                   f"<description>{html.escape(d)} Affected parks: {p}</description></item>" for i, (t, d, p) in enumerate(items))
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>QPWS</title>{body}</channel></rss>'.encode()
_q_items = qldc.parse_rss(_q_rss([
    ("Testa National Park closed", "Due to flooding, Testa National Park is closed until further notice.", "Testa National Park"),
    ("Section closed", "Due to damage, the Jourama Falls section, Paluma Range National Park is closed.", "Paluma Range National Park"),
    ("Fong-On Bay camping area closure", "Fong-On Bay camping area will close on 20 November 2026 and reopen on 7 December 2026.", "Danbulla State Forest 1"),
]))
if len(_q_items) != 3 or _q_items[2]["park_loose"] != {qldc.loose_key("Danbulla State Forest")}: bad.append(("qld", "rss parse", len(_q_items)))
_q_now = _qdt.datetime(2026, 11, 2, 12, 0, tzinfo=qldc.BRISBANE)
_q_camps = [
    {"name": "Testa Creek camping area", "lat": -24.95, "lon": 150.05, "status": "check", "source": "qpws"},
    {"name": "Big Crystal Creek camping area", "lat": -18.95, "lon": 146.05, "status": "check", "source": "qpws"},
    {"name": "Fong-On Bay camping area", "lat": -17.15, "lon": 145.65, "status": "check", "source": "qpws"},
    {"name": "Lake Tinaroo camping area", "lat": -17.15, "lon": 145.62, "status": "check", "source": "qpws"},
]
_q_sum = qldc.apply_alert_items(_q_camps, _q_estates, _q_items, _q_now)
if _q_camps[0]["status"] != "closed" or not (_q_camps[0].get("closure") or {}).get("source_url", "").startswith("https://parks.qld.gov.au/"): bad.append(("qld", "whole park closure"))
if _q_camps[1]["status"] != "check" or not _q_camps[1].get("alerts"): bad.append(("qld", "section is not the whole park", _q_camps[1].get("closure")))
_q_up = _q_camps[2].get("upcoming_closure") or {}
if _q_camps[2]["status"] != "check" or _q_up.get("start") != "2026-11-20": bad.append(("qld", "upcoming named camp", _q_up))
if _q_camps[3].get("closure") or _q_camps[3].get("upcoming_closure"): bad.append(("qld", "other camp in park closed"))
if _q_sum["closed"] != 1 or _q_sum["upcoming"] != 1: bad.append(("qld", "summary", _q_sum))
# 'up to and including' is inclusive, and ordinals are read.
_q_t = qldc.timing("The camping area is closed from 1 November up to and including 29th of November 2026.", _q_now)
if _q_t.get("reopen") != "2026-11-30": bad.append(("qld", "inclusive end", _q_t))
_q_soft = qldc.timing(
    "Halifax Bay Wetlands National Park will close for the wet season on Tuesday 1 December 2026. "
    "It is anticipated to reopen on Thursday 1 April 2027.",
    _qdt.datetime(2027, 1, 2, 9, 0, tzinfo=qldc.BRISBANE))
if _q_soft.get("reopen") != "2027-04-01" or not _q_soft.get("reopen_expected"):
    bad.append(("qld", "anticipated reopen date", _q_soft))
_q_noah_t = qldc.timing(
    "Noah Beach camping area will close for the wet season on Friday 18 December 2026. "
    "It is anticipated to reopen Friday 26 March 2027, subject to weather and road conditions.",
    _qdt.datetime(2027, 1, 2, 9, 0, tzinfo=qldc.BRISBANE))
if _q_noah_t.get("reopen") != "2027-03-26" or not _q_noah_t.get("reopen_expected"):
    bad.append(("qld", "anticipated reopen without on", _q_noah_t))
_q_firm = qldc.timing("The camping area will reopen at 11am on Thursday 17 December 2026.",
                      _qdt.datetime(2026, 12, 16, 9, 0, tzinfo=qldc.BRISBANE))
if _q_firm.get("reopen") != "2026-12-17" or _q_firm.get("reopen_expected"):
    bad.append(("qld", "firm reopen stays firm", _q_firm))
# Listed camping areas, including OSM name variants, and camps kept open.
_q_riny_estates = qldc.estate_records({"estates": [
    {"name": "Rinyirru (Lakefield) National Park (CYPAL)", "type": "National Park", "rings": _sq(144.0, -14.8)},
]})
_q_riny_desc = (
    "Queensland Parks and Wildlife Service will close the following camping and day-use areas in "
    "Rinyirru (Lakefield) National Park (CYPAL) from 1 November 2026 until the start of the annual "
    "wet season closure on 1 December 2026 for management purposes.\n"
    "Visitors are advised that there will be no access for camping, day-use or fishing at these areas during this period:\n"
    "Welcome Waterhole camping area\nSix Mile Lagoon camping area\nTwelve Mile Lagoon camping area\n"
    "The following camping areas will remain open up to and including 30 November 2026 "
    "(closed from 1 December 2026 for the annual wet season closure):\n"
    "Kalpowar crossing camping area\nOld Laura camping area"
)
_q_riny_items = qldc.parse_rss(_q_rss([
    ("Temporary closure of listed camping and day-use areas: Rinyirru (Lakefield) National Park (CYPAL)",
     _q_riny_desc, "Rinyirru (Lakefield) National Park (CYPAL)"),
]))
# The fixture already has the list in the description, as after a page enrich.
_q_riny_items[0]["desc"] = _q_riny_desc
_q_riny_now = _qdt.datetime(2026, 11, 26, 8, 0, tzinfo=qldc.BRISBANE)
_q_riny_camps = [
    {"name": "Welcome Waterhole Camping Area", "lat": -14.75, "lon": 144.05, "status": "check", "source": "osm"},
    {"name": "Six Mile Waterhole Camping Area", "lat": -14.76, "lon": 144.06, "status": "check", "source": "osm"},
    {"name": "Twelve Mile Lagoon Camping Area", "lat": -14.77, "lon": 144.07, "status": "check", "source": "osm"},
    {"name": "Kalpowar Crossing", "lat": -14.78, "lon": 144.08, "status": "check", "source": "osm"},
]
qldc.apply_alert_items(_q_riny_camps, _q_riny_estates, _q_riny_items, _q_riny_now)
for _c in _q_riny_camps[:3]:
    if _c["status"] != "closed" or (_c.get("closure") or {}).get("reopen") != "2026-12-01":
        bad.append(("qld", "listed rinyirru", _c["name"], _c.get("status"), _c.get("closure")))
if _q_riny_camps[3]["status"] != "check" or _q_riny_camps[3].get("closure"):
    bad.append(("qld", "kalpowar remains open", _q_riny_camps[3].get("status"), _q_riny_camps[3].get("closure")))
# Halifax camping area 2 is named in the sentence "Camping area 2 at ... is closed".
_q_hal_estates = qldc.estate_records({"estates": [
    {"name": "Halifax Bay Wetlands National Park", "type": "National Park", "rings": _sq(146.5, -18.8)},
]})
_q_hal_items = qldc.parse_rss(_q_rss([
    ("Camping area closure: Camping area 2, Halifax Bay Wetlands National Park",
     "Camping area 2 at Halifax Bay Wetlands National Park is closed.",
     "Halifax Bay Wetlands National Park"),
]))
_q_hal_camps = [
    {"name": "Halifax Bay Wetland National Park camping area 1", "lat": -18.75, "lon": 146.55, "status": "check", "source": "osm"},
    {"name": "Halifax Bay Wetland National Park camping area 2", "lat": -18.76, "lon": 146.56, "status": "check", "source": "osm"},
]
qldc.apply_alert_items(_q_hal_camps, _q_hal_estates, _q_hal_items, _q_riny_now)
if _q_hal_camps[0]["status"] != "check" or _q_hal_camps[0].get("closure"):
    bad.append(("qld", "halifax area 1 closed"))
if _q_hal_camps[1]["status"] != "closed":
    bad.append(("qld", "halifax area 2 not closed", _q_hal_camps[1].get("status")))
# Middle Creek and Broadwater: list / entire-park wording as on the official pages.
_q_eur_estates = qldc.estate_records({"estates": [
    {"name": "Eurimbula National Park", "type": "National Park", "rings": _sq(151.5, -24.1)},
]})
_q_mid_desc = (
    "Due to recent rainfall, sections of Middle Creek Road have deteriorated and become impassable. "
    "As a result, the following areas will be closed between the 20th October and the 16th December 2026:\n"
    "Middle Creek Campground\nMiddle Creek Road\nTanti Road"
)
_q_mid_items = qldc.parse_rss(_q_rss([
    ("Closure of Middle Creek Road until further notice.", _q_mid_desc, "Eurimbula National Park"),
]))
_q_mid_items[0]["desc"] = _q_mid_desc
_q_mid_camps = [{"name": "Middle Creek Camping Area", "lat": -24.05, "lon": 151.55, "status": "check", "source": "qpws"}]
qldc.apply_alert_items(_q_mid_camps, _q_eur_estates, _q_mid_items, _q_riny_now)
if _q_mid_camps[0]["status"] != "closed":
    bad.append(("qld", "middle creek not closed", _q_mid_camps[0].get("status"), _q_mid_camps[0].get("closure")))
_q_aber_estates = qldc.estate_records({"estates": [
    {"name": "Broadwater, Abergowrie State Forest", "type": "State Forest", "rings": _sq(145.9, -18.4)},
]})
_q_aber_desc = (
    "Closure status: Entire park is closed to the public\n"
    "Entire park closure due to vandalism\n"
    "Broadwater camping and day-use area is currently closed due significant vandalism in July 2026. "
    "This closure includes:\nBroadwater day-use area\nBroadwater camping area."
)
_q_aber_items = qldc.parse_rss(_q_rss([
    ("Temporary park closure: Broadwater, Abergowrie State Forest",
     "Please see below update for current information:",
     "Broadwater, Abergowrie State Forest"),
]))
_q_aber_items[0]["desc"] = _q_aber_desc
_q_aber_camps = [{"name": "Broadwater Camping Area", "lat": -18.35, "lon": 145.95, "status": "check", "source": "qpws"}]
qldc.apply_alert_items(_q_aber_camps, _q_aber_estates, _q_aber_items, _q_riny_now)
if _q_aber_camps[0]["status"] != "closed":
    bad.append(("qld", "abergowrie broadwater not closed", _q_aber_camps[0].get("status")))
# Short RSS wording needs the official page; a page fetch fills the list.
_q_short = qldc.parse_rss(_q_rss([
    ("Temporary closure of listed camping and day-use areas: Rinyirru (Lakefield) National Park (CYPAL)",
     "Queensland Parks and Wildlife Service will close the following camping and day-use areas in "
     "Rinyirru (Lakefield) National Park (CYPAL) from 1 November 2026 until the start of the annual "
     "wet season closure on 1 December 2026 for management purposes.",
     "Rinyirru (Lakefield) National Park (CYPAL)"),
]))[0]
if not qldc.alert_needs_page(_q_short):
    bad.append(("qld", "short listed alert should need the page"))
_q_page = (
    "<html><body><p>This alert applies to the following park: Rinyirru (Lakefield) National Park (CYPAL)</p>"
    "<p>Queensland Parks and Wildlife Service will close the following camping and day-use areas "
    "from 1 November 2026 until the start of the annual wet season closure on 1 December 2026.</p>"
    "<ul><li>Welcome Waterhole camping area</li><li>Six Mile Lagoon camping area</li></ul>"
    "<p>The following camping areas will remain open up to and including 30 November 2026:</p>"
    "<ul><li>Kalpowar crossing camping area</li></ul>"
    "<p>Important information about maps</p></body></html>"
)
if "Welcome Waterhole camping area" not in qldc.alert_page_text(_q_page):
    bad.append(("qld", "alert page text missed list"))
_q_fetched = []
def _q_fetch(name, url, headers=None):
    _q_fetched.append(url)
    return _q_page
qldc.enrich_alert_pages([_q_short], _q_fetch)
if not _q_short.get("page_enriched") or "Welcome Waterhole camping area" not in _q_short["desc"]:
    bad.append(("qld", "enrich did not fill listed camps"))
# 17 Dec 2026 QLD closure matching: facility-only alerts, reopen times, shared
# camp names, island camp names, and a closure that is current today.
def _q_page(body, status="", applies=""):
    head = ""
    if status:
        head = (f"<p>Closure status:</p><p>{status}</p><p>Category:</p><p>Park or facility closure</p>"
                f"<p>Applies:</p><p>{applies}</p><p>Published:</p><p>24 February 2026 1:58pm</p><p>ID: 1</p>")
    return f"<html><body>{head}{body}<p>Important information about maps</p></body></html>"
_q_dec17 = _qdt.datetime(2026, 12, 17, 7, 0, tzinfo=qldc.BRISBANE)
_q_pages = {}
def _q_page_fetch(name, url, headers=None):
    _q_pages.setdefault("urls", []).append(url)
    return _q_pages.get(url, "")

# Goldsborough Valley: 'A facility or feature within the park is closed' is about tap water.
_q_gold_url = "https://parks.qld.gov.au/park-alerts/0"
_q_pages[_q_gold_url] = _q_page(
    "<p>This alert applies to the following parks:</p><p>Goldsborough Valley, Wooroonooran National Park</p>"
    "<p>Visitors are advised that there is currently no access to tap water in the following areas in Goldsborough Valley:</p>"
    "<p>Goldsborough Valley day-use area</p><p>Goldsborough Valley camping area</p><p>Goldsborough Valley Bora Ground camping area.</p>"
    "<p>The toilet facility located at the Bora Ground camping area remains open.</p>",
    "A facility or feature within the park is closed", "24 February 2026 to 31 January 2027")
_q_gold_items = qldc.parse_rss(_q_rss([
    ("No access to tap water: Goldsborough Valley, Wooroonooran National Park (update 15 Oct)",
     "Visitors are advised that there is currently no access to tap water in the following areas in Goldsborough Valley:",
     "Goldsborough Valley, Wooroonooran National Park"),
]))
qldc.enrich_alert_pages(_q_gold_items, _q_page_fetch)
_q_gold_estates = qldc.estate_records({"estates": [
    {"name": "Wooroonooran National Park", "type": "National Park", "rings": _sq(145.7, -17.3)},
]})
_q_gold_camps = [
    {"name": "Goldsborough Valley Camping Area", "lat": -17.25, "lon": 145.75, "status": "check", "source": "qpws"},
    {"name": "Goldsborough Valley Bora Ground Camping Area", "lat": -17.25, "lon": 145.75, "status": "check", "source": "qpws"},
]
qldc.apply_alert_items(_q_gold_camps, _q_gold_estates, _q_gold_items, _q_dec17)
for _c in _q_gold_camps:
    if _c["status"] != "check" or _c.get("closure"):
        bad.append(("qld", "facility-only tap water alert closed camp", _c["name"], _c.get("status")))
    if not any(a.get("url") == _q_gold_url for a in _c.get("alerts") or []):
        bad.append(("qld", "facility-only alert not kept as a notice", _c["name"], _c.get("alerts")))

# Carter Creek: facility-only status, but the RSS title names the camping areas as closed.
_q_cart_items = qldc.parse_rss(_q_rss([
    ("Temporary closures: southern section of Koolmoon Creek track, including Elizabeth Grant Falls; and part of "
     "Cannabullen Creek track, including Carter Creek and Cochable Creek camping areas",
     "Cassowary Coast Regional Council have closed the access road (H-Road) to Cochable Creek camping and day-use areas.",
     "Tully Gorge National Park"),
]))
_q_cart_items[0]["page_status"] = "A facility or feature within the park is closed"
_q_cart_items[0]["page_body"] = "For your safety, please note the following closures due to access issues:\nCarter Creek camping area."
_q_cart_items[0]["page_enriched"] = True
_q_cart_estates = qldc.estate_records({"estates": [
    {"name": "Tully Gorge National Park", "type": "National Park", "rings": _sq(145.6, -17.8)},
]})
_q_cart_camps = [{"name": "Carter Creek Camping Area", "lat": -17.75, "lon": 145.65, "status": "check", "source": "qpws"}]
qldc.apply_alert_items(_q_cart_camps, _q_cart_estates, _q_cart_items, _q_dec17)
if _q_cart_camps[0]["status"] != "closed":
    bad.append(("qld", "carter creek facility-status closure lost", _q_cart_camps[0].get("status")))

# Kauri Creek: closed from 2pm 16 Dec, reopens 11am 17 Dec (Queensland time).
_q_kauri_items = qldc.parse_rss(_q_rss([
    ("Temporary closure for HQ plantations planned burning: Kauri Creek camping area, Danbulla State Forest",
     "HQ Plantations will be conducting planned burning operations (weather permitting) on Wednesday 16 December 2026 "
     "within the section of Danbulla State Forest known as Ridings Hill, in close proximity to the Kauri Creek camping area.",
     "Danbulla National Park and State Forest"),
]))
_q_kauri_url = _q_kauri_items[0]["link"]
_q_pages[_q_kauri_url] = _q_page(
    "<p>This alert applies to the following park:</p><p>Danbulla National Park and State Forest</p>"
    "<p>HQ Plantations will be conducting planned burning operations (weather permitting) on Wednesday 16 December 2026 "
    "within the section of Danbulla State Forest known as Ridings Hill, in close proximity to the Kauri Creek camping area.</p>"
    "<p>Due to the expected impacts from smoke, the Kauri Creek camping area will be closed to the public while the burn is in progress. "
    "The camping area will be closed from 2pm Wednesday 16 December and will reopen at 11am on Thursday 17 December 2026.</p>")
qldc.enrich_alert_pages(_q_kauri_items, _q_page_fetch)
if not _q_kauri_items[0].get("page_body"):
    bad.append(("qld", "kauri alert page not read for its dates"))
_q_dan_estates = qldc.estate_records({"estates": [
    {"name": "Danbulla State Forest", "type": "State Forest", "rings": _sq(145.6, -17.2)},
]})
for _when, _want in ((_qdt.datetime(2026, 12, 16, 15, 0, tzinfo=qldc.BRISBANE), "closed"),
                     (_qdt.datetime(2026, 12, 17, 7, 0, tzinfo=qldc.BRISBANE), "closed"),
                     (_qdt.datetime(2026, 12, 17, 10, 59, tzinfo=qldc.BRISBANE), "closed"),
                     (_qdt.datetime(2026, 12, 17, 11, 0, tzinfo=qldc.BRISBANE), "check"),
                     (_qdt.datetime(2026, 12, 17, 14, 0, tzinfo=qldc.BRISBANE), "check")):
    _c = [{"name": "Kauri Creek Camping Area", "lat": -17.15, "lon": 145.65, "status": "check", "source": "qpws"}]
    qldc.apply_alert_items(_c, _q_dan_estates, [dict(_q_kauri_items[0])], _when)
    if _c[0]["status"] != _want:
        bad.append(("qld", "kauri creek reopen 11am", _when.isoformat(), _c[0]["status"]))

# Little Boomerang: Welford National Park closed until Friday 18 December inclusive, so closed on 17 Dec.
_q_welf_items = qldc.parse_rss(_q_rss([
    ("Temporary closure : Welford National Park",
     "Welford National Park is temporarily closed due to wet conditions until Friday 18 December 2026 inclusive when conditions will be reviewed.",
     "Welford National Park"),
]))
_q_welf_estates = qldc.estate_records({"estates": [
    {"name": "Welford National Park", "type": "National Park", "rings": _sq(143.1, -25.2)},
]})
_q_welf = [{"name": "Little Boomerang Waterhole Camping Area", "lat": -25.15, "lon": 143.15, "status": "check", "source": "qpws"}]
qldc.apply_alert_items(_q_welf, _q_welf_estates, _q_welf_items, _q_dec17)
if _q_welf[0]["status"] != "closed":
    bad.append(("qld", "little boomerang closed today", _q_welf[0]["status"]))

# Rum Jungle: one alert names two camps that share 'remote bush camps'.
_q_rum_items = qldc.parse_rss(_q_rss([
    ("Seasonal Closure – Rum Jungle and Old Hut Site remote bush camps.",
     "Seasonal Closure – Rum Jungle and Old Hut Site remote bush camps.",
     "Mount Barney National Park"),
]))
_q_rum_url = _q_rum_items[0]["link"]
_q_pages[_q_rum_url] = _q_page(
    "<p>This alert applies to the following park:</p><p>Mount Barney National Park</p>"
    "<p>Seasonal Closure – Rum Jungle and Old Hut Site remote bush camps.</p>"
    "<p>Rum Jungle and Old Hut Site remote bush camps will be seasonally closed from 1 December 2026 to 31 January 2027.</p>")
qldc.enrich_alert_pages(_q_rum_items, _q_page_fetch)
_q_barney_estates = qldc.estate_records({"estates": [
    {"name": "Mount Barney National Park", "type": "National Park", "rings": _sq(152.6, -28.3)},
]})
_q_rum_camps = [
    {"name": "Rum Jungle remote bush camp", "lat": -28.25, "lon": 152.65, "status": "check", "source": "qpws"},
    {"name": "Old Hut Site remote bush camp", "lat": -28.25, "lon": 152.66, "status": "check", "source": "qpws"},
    {"name": "Jungle remote bush camp", "lat": -28.25, "lon": 152.67, "status": "check", "source": "qpws"},
]
qldc.apply_alert_items(_q_rum_camps, _q_barney_estates, _q_rum_items, _q_dec17)
for _c in _q_rum_camps[:2]:
    if _c["status"] != "closed":
        bad.append(("qld", "shared-name seasonal closure missed", _c["name"], _c["status"]))
if _q_rum_camps[2]["status"] != "check":
    bad.append(("qld", "shared-name closure matched a different camp", _q_rum_camps[2]["status"]))

# Sandy Bay: 'partially closed' alert; the page says the campground is closed to visitors.
_q_sandy_items = qldc.parse_rss(_q_rss([
    ("Park Alert: Partial Closure - Sandy Bay Campground and Public Toilet",
     "Visitors are advised that Sandy Bay Campground and the public toilet at Sandy Bay, South Molle Island, "
     "are partially closed until 31 January 2027 due to maintenance and upgrade works.",
     "Molle Islands National Park"),
]))
_q_pages[_q_sandy_items[0]["link"]] = _q_page(
    "<p>This alert applies to the following park:</p><p>Molle Islands National Park</p>"
    "<p>Visitors are advised that Sandy Bay Campground and the public toilet at Sandy Bay, South Molle Island, "
    "are partially closed until 31 January 2027 due to maintenance and upgrade works.</p>"
    "<p>During this period:</p><p>Sandy Bay Campground is closed to visitors.</p>"
    "<p>The public toilet facility at Sandy Bay is unavailable.</p>"
    "<p>Sandy Bay day use area remains open with the closest toilet facilities at Paddle Bay.</p>"
    "<p>Closure period: 09 December 2026 until 31 January 2027 (inclusive)</p>")
qldc.enrich_alert_pages(_q_sandy_items, _q_page_fetch)
_q_molle_estates = qldc.estate_records({"estates": [
    {"name": "Molle Islands National Park", "type": "National Park", "rings": _sq(148.8, -20.3)},
]})
_q_sandy_camps = [
    {"name": "Sandy Bay South Molle Island", "lat": -20.25, "lon": 148.85, "status": "check", "source": "qpws"},
    {"name": "Sandy Bay, Long Island", "lat": -20.25, "lon": 148.86, "status": "check", "source": "qpws"},
    {"name": "Paddle Bay South Molle Island", "lat": -20.25, "lon": 148.87, "status": "check", "source": "qpws"},
]
qldc.apply_alert_items(_q_sandy_camps, _q_molle_estates, _q_sandy_items, _q_dec17)
if _q_sandy_camps[0]["status"] != "closed":
    bad.append(("qld", "sandy bay south molle not closed", _q_sandy_camps[0]["status"]))
for _c in _q_sandy_camps[1:]:
    if _c["status"] != "check" or _c.get("closure"):
        bad.append(("qld", "sandy bay closure spread to another camp", _c["name"], _c["status"]))

# Noah Beach starts 18 Dec, so on 17 Dec it is an upcoming notice, not closed.
_q_noah_items = qldc.parse_rss(_q_rss([
    ("Wet season closure: Noah Beach camping area, Cape Tribulation, Daintree National Park (CYPAL)",
     "Noah Beach camping area will close for the wet season on Friday 18 December 2026. It is anticipated to reopen Friday 26 March 2027.",
     "Daintree National Park (CYPAL)"),
]))
_q_dain_estates = qldc.estate_records({"estates": [
    {"name": "Daintree National Park (CYPAL)", "type": "National Park", "rings": _sq(145.4, -16.2)},
]})
_q_noah = [{"name": "Noah Beach Camping Area", "lat": -16.15, "lon": 145.45, "status": "check", "source": "qpws"}]
qldc.apply_alert_items(_q_noah, _q_dain_estates, _q_noah_items, _q_dec17)
_q_noah_up = _q_noah[0].get("upcoming_closure") or {}
if _q_noah[0]["status"] != "check" or _q_noah_up.get("start") != "2026-12-18" or _q_noah_up.get("reopen") != "2027-03-26" or not _q_noah_up.get("reopen_expected"):
    bad.append(("qld", "noah beach upcoming", _q_noah[0]["status"], _q_noah_up))

# Applies dates on the alert page bound the closure.
_q_applies = {"applies": "14—18 December 2026"}
_q_t = qldc._apply_window(_q_applies, {"kind": "current", "start": None, "reopen": None},
                          _qdt.datetime(2026, 12, 20, 9, 0, tzinfo=qldc.BRISBANE))
if _q_t["kind"] != "expired":
    bad.append(("qld", "applies window ended", _q_t))
_q_t = qldc._apply_window({"applies": "21 December 2026 to 9 December 2027"}, {"kind": "current", "start": None, "reopen": None}, _q_dec17)
if _q_t["kind"] != "upcoming":
    bad.append(("qld", "applies window not started", _q_t))
# 17 Dec 2026: Lamington annual closure list on the alert page (QPWS 27286).
_q_lam_items = qldc.parse_rss(_q_rss([
    ("Annual closure period for all Lamington bush camping areas",
     "Due to the annual closure period, all remote bush camping sites are closed from 1 December 2026 to 31 January 2027, "
     "to enable natural regeneration of the sites.",
     "Gold Coast Hinterland Great Walk; Lamington National Park"),
]))
_q_lam_body = (
    "<p>Closure status:</p><p>A facility or feature within the park is closed</p><p>Category:</p><p>Park or facility closure</p>"
    "<p>Applies:</p><p>26 November 2026 to 31 January 2027</p><p>Published:</p><p>26 November 2026 9:45am</p><p>ID: 27286</p>"
    "<p>This alert applies to the following parks:</p><p>Lamington National Park Brisbane; Gold Coast</p>"
    "<p>Due to the annual closure period, all remote bush camping sites are closed from 1 December 2026 to 31 January 2027, "
    "to enable natural regeneration of the sites.</p>"
    "<p>As a result, the following camping areas are temporarily closed for the duration of the annual closure period:</p>"
    "<p>Bush camping—on-track sites</p><p>Mount Bithongabel bush camp site</p><p>Echo Point bush camp site; and</p><p>Illinbah bush camp site</p>"
    "<p>Bush camping—off-track remote sites</p><p>Point lookout remote bush camp site</p><p>Rat-a-Tat remote bush camp site</p>"
    "<p>Stinson remote bush camp site</p><p>Lost World—Creek remote bush camp site</p><p>Lost World—Saddle remote bush camp site</p>"
    "<p>Running Creek remote bush camp site; and</p><p>Darlington remote bush camp site</p>"
    "<p>Camping permits for all closed areas are not available for the duration of the closure.</p>"
    "<p>Please note this closure does not apply to the Binna Burra Lodge and O'Reilly's Campgrounds and they continue to operate as normal.</p>"
    "<p>Important information about maps</p>")
_q_pages[_q_lam_items[0]["link"]] = _q_lam_body
qldc.enrich_alert_pages(_q_lam_items, _q_page_fetch)
_q_lam_names = qldc.closed_list_names(_q_lam_items[0].get("page_body") or "")
if len(_q_lam_names) != 10 or _q_lam_names[0] != "Mount Bithongabel bush camp site" or _q_lam_names[-1] != "Darlington remote bush camp site":
    bad.append(("qld", "lamington list names", _q_lam_names))
_q_lam_estates = qldc.estate_records({"estates": [
    {"name": "Lamington National Park", "type": "National Park", "rings": _sq(153.1, -28.3)},
    {"name": "Other Range National Park", "type": "National Park", "rings": _sq(150.0, -26.0)},
]})
_q_lam_camps = [
    {"name": "Mount Bithongabel bush camp", "lat": -28.25, "lon": 153.15, "status": "check", "source": "qpws"},
    {"name": "Echo Point bush camp", "lat": -28.25, "lon": 153.16, "status": "check", "source": "qpws"},
    {"name": "Illinbah bush camp", "lat": -28.25, "lon": 153.17, "status": "check", "source": "qpws"},
    {"name": "Point Lookout remote bush camp", "lat": -28.26, "lon": 153.15, "status": "check", "source": "qpws"},
    {"name": "Rat-a-tat remote bush camp", "lat": -28.26, "lon": 153.16, "status": "check", "source": "qpws"},
    {"name": "Stinson remote bush camp", "lat": -28.26, "lon": 153.17, "status": "check", "source": "qpws"},
    {"name": "Lost World—Creek remote bush camp", "lat": -28.27, "lon": 153.15, "status": "check", "source": "qpws"},
    {"name": "Lost World—Saddle remote bush camp", "lat": -28.27, "lon": 153.16, "status": "check", "source": "qpws"},
    {"name": "Running Creek remote bush camp", "lat": -28.27, "lon": 153.17, "status": "check", "source": "qpws"},
    {"name": "Darlington remote bush camp", "lat": -28.24, "lon": 153.15, "status": "check", "source": "qpws"},
    {"name": "Green Mountains Camping Area", "lat": -28.24, "lon": 153.16, "status": "check", "source": "qpws"},
    # Same name in another park, and a same-name OSM camp outside any park.
    {"name": "Darlington remote bush camp", "lat": -25.95, "lon": 150.05, "status": "check", "source": "qpws"},
    {"name": "Running Creek Beach Camping", "lat": -28.10, "lon": 153.45, "status": "check", "source": "osm"},
]
qldc.apply_alert_items(_q_lam_camps, _q_lam_estates, _q_lam_items, _q_dec17)
for _c in _q_lam_camps[:10]:
    _cl = _c.get("closure") or {}
    if _c["status"] != "closed" or _cl.get("start") != "2026-12-01" or _cl.get("reopen") != "2027-02-01":
        bad.append(("qld", "lamington listed camp not closed", _c["name"], _c["status"], _cl.get("start"), _cl.get("reopen")))
for _c in _q_lam_camps[10:]:
    if _c["status"] != "check" or _c.get("closure"):
        bad.append(("qld", "lamington closure spread", _c["name"], _c["status"]))
# After 31 January 2027 the listed closure has ended.
_q_lam_after = [{"name": "Darlington remote bush camp", "lat": -28.24, "lon": 153.15, "status": "check", "source": "qpws"}]
qldc.apply_alert_items(_q_lam_after, _q_lam_estates, [dict(_q_lam_items[0])], _qdt.datetime(2027, 2, 1, 9, 0, tzinfo=qldc.BRISBANE))
if _q_lam_after[0]["status"] != "check":
    bad.append(("qld", "lamington closure ended", _q_lam_after[0]["status"]))
# Permit-only council areas are excluded by default and kept only by the flag.
_q_state = {"permit_only_areas": {"include_permit_only_areas": False, "lgas": ["Testshire Aboriginal Shire"]}}
_q_lga = {"regions": [{"name": "Testshire Aboriginal Shire", "rings": _sq(142.0, -12.0)}, {"name": "Open Regional", "rings": _sq(150.0, -25.0)}]}
_q_pc = [{"name": "A", "lat": -11.95, "lon": 142.05, "source": "osm"}, {"name": "B", "lat": -24.95, "lon": 150.05, "source": "qpws"}]
_q_kept, _q_drop = qldc.exclude_permit_only([dict(c) for c in _q_pc], _q_state, _q_lga)
if [c["name"] for c in _q_kept] != ["B"] or [c["name"] for c in _q_drop] != ["A"]: bad.append(("qld", "permit-only exclusion"))
_q_state["permit_only_areas"]["include_permit_only_areas"] = True
if len(qldc.exclude_permit_only([dict(c) for c in _q_pc], _q_state, _q_lga)[0]) != 2: bad.append(("qld", "permit-only flag"))
_q_cfg = json.load(open(os.path.join(root, "config", "states", "qld.json"), encoding="utf-8"))
if (_q_cfg.get("permit_only_areas") or {}).get("include_permit_only_areas") is not False: bad.append(("qld", "permit-only default"))
# BoM fire danger: district ratings by Queensland date.
_q_fdr = qldc.parse_fdr(b'<?xml version="1.0"?><product><amoc><issue-time-utc>2026-11-02T06:00:00Z</issue-time-utc></amoc><forecast>'
    b'<area aac="QLD_FW001" description="Testa" type="fire-district"><forecast-period start-time-local="2026-11-02T00:00:00+10:00"><text type="fire_danger">High</text></forecast-period>'
    b'<forecast-period start-time-local="2026-11-03T00:00:00+10:00"><text type="fire_danger">Extreme</text></forecast-period></area></forecast></product>')
_q_fc = [{"name": "X", "lat": -24.95, "lon": 150.05}]
qldc.apply_fire(_q_fc, qldc.area_records([{"name": "Testa", "rings": _sq(150.0, -25.0)}]), _q_fdr[0], _q_fdr[1], "https://www.bom.gov.au/fwo/IDQ13016.xml",
                {"fire_bans": "https://www.fire.qld.gov.au/", "fire_bans_button": "Check local fire bans (QFD)"}, _q_now)
_q_f = _q_fc[0].get("fire") or {}
if _q_f.get("today") != "High" or _q_f.get("tomorrow") != "Extreme" or _q_f.get("ban_today") or not _q_f.get("ban_note"): bad.append(("qld", "fire danger", _q_f))
if "AEDT" not in (_q_f.get("issued") or ""): bad.append(("qld", "fire issued AEDT", _q_f.get("issued")))
# QLD fallback: a shore camp 200 m outside the coastline-clipped district takes it; an island 5 km out does not.
_q_fb = [{"name": "Shore", "lat": -24.95, "lon": 150.102}, {"name": "Island", "lat": -24.95, "lon": 150.15}]
qldc.apply_fire(_q_fb, qldc.area_records([{"name": "Testa", "rings": _sq(150.0, -25.0)}]), _q_fdr[0], _q_fdr[1], "https://www.bom.gov.au/fwo/IDQ13016.xml",
                {"fire_bans": "https://www.fire.qld.gov.au/", "fire_bans_button": "Check local fire bans (QFD)"}, _q_now)
if (_q_fb[0].get("fire") or {}).get("today") != "High" or (_q_fb[0].get("fire") or {}).get("district") != "Testa" or "fallback_km" not in _q_fb[0]["fire"]:
  bad.append(("qld", "shore fallback", _q_fb[0]))
if _q_fb[1].get("fire") or (_q_fb[1].get("fire_unmapped") or {}).get("label") != "No fire district mapped" or (_q_fb[1]["fire_unmapped"].get("page_url") or "") != "https://www.bom.gov.au/qld/forecasts/fire-danger-ratings.shtml":
  bad.append(("qld", "island unmapped", _q_fb[1]))
# Live QLD camps whose QPWS notice gives an anticipated reopening date.
for _slug, _reopen, _spoken in (
    ("halifax-bay-wetland-national-park-camping-area-1", "2027-04-01", "Expected to reopen Thursday 1 April 2027"),
    ("halifax-bay-wetland-national-park-camping-area-2", "2027-04-01", "Expected to reopen Thursday 1 April 2027"),
    ("noah-beach-camping-area", "2027-03-26", "Expected to reopen Friday 26 March 2027"),
):
    _row = next((c for c in feed["camps"] if c.get("slug") == _slug), None)
    if not _row:
        continue
    _rec = _row.get("closure") or _row.get("upcoming_closure") or {}
    if _rec.get("reopen") != _reopen or not _rec.get("reopen_expected"):
        bad.append((_slug, "anticipated reopen", _rec.get("reopen"), _rec.get("reopen_expected")))
    _page = os.path.join(D, urllib.parse.urlparse(_row.get("url") or "").path.strip("/"), "index.html")
    _html = open(_page, encoding="utf-8").read() if os.path.isfile(_page) else ""
    if _spoken not in _html:
        bad.append((_slug, "camp page missing expected reopen line"))
    if _row.get("status") == "closed" and _spoken not in _wk:
        bad.append((_slug, "weekend page missing expected reopen line"))
# QLDTraffic: skipped without the key; with a key the key never reaches the source log.
_q_log = {}
if qldc.apply_traffic(_q_fc, {"url": "https://api.qldtraffic.qld.gov.au/v2/events", "key_env": "QLDTRAFFIC_API_KEY"}, lambda *a, **k: b"", _q_log, env={}) is not None: bad.append(("qld", "traffic without key"))
if (_q_log.get("qldtraffic") or {}).get("ok") is not False: bad.append(("qld", "traffic skip logged"))
def _q_fetch(name, url, headers=None):
  _q_log[name] = {"ok": False, "url": url, "error": "HTTP 401 for " + url}
  return b""
qldc.apply_traffic(_q_fc, {"url": "https://api.qldtraffic.qld.gov.au/v2/events"}, _q_fetch, _q_log, env={"QLDTRAFFIC_API_KEY": "SECRETKEY123"})
if "SECRETKEY123" in json.dumps(_q_log): bad.append(("qld", "traffic key leaked to source log"))
_q_urls = []
qldc.apply_traffic([], {"url": "https://api.qldtraffic.qld.gov.au/v2/events", "public_key": "PUBKEY"}, lambda name, url, *a, **k: _q_urls.append(url) or b'{"features": []}', {}, env={})
if len(_q_urls) != 1 or "apikey=PUBKEY" not in _q_urls[0]: bad.append(("qld", "traffic public key fallback", _q_urls))
_q_urls = []
qldc.apply_traffic([], {"url": "https://api.qldtraffic.qld.gov.au/v2/events", "public_key": "PUBKEY"}, lambda name, url, *a, **k: _q_urls.append(url) or b'{"features": []}', {}, env={"QLDTRAFFIC_API_KEY": "OWNKEY"})
if len(_q_urls) != 1 or "apikey=OWNKEY" not in _q_urls[0]: bad.append(("qld", "traffic own key first", _q_urls))
_q_ev = qldc.traffic_events({"features": [
  {"geometry": {"type": "Point", "coordinates": [150.06, -24.95]}, "properties": {"event_type": "Flooding", "road_summary": {"road_name": "Test Rd", "locality": "Testa"}, "description": "Water over road"}},
  {"geometry": {"type": "Point", "coordinates": [150.06, -24.95]}, "properties": {"event_type": "Roadworks", "impact": {"impact_type": "Lane narrowing"}}}]})
if len(_q_ev) != 1 or qldc.apply_traffic_events(_q_fc, _q_ev, 5) != 1: bad.append(("qld", "traffic events"))
# Park names: distinctive phrase, whole words, and generic words on their own.
if qldc.park_distinctive("Girraween National Park") != "girraween": bad.append(("qld", "girraween phrase"))
if qldc.park_distinctive("Great Sandy National Park") != "great sandy": bad.append(("qld", "great sandy phrase"))
if qldc.park_distinctive("Main Range National Park") != "main range": bad.append(("qld", "main range phrase"))
if qldc.park_distinctive("Main Range Conservation Park") != "main range": bad.append(("qld", "main range cp phrase"))
if qldc.park_distinctive("Hinchinbrook Island National Park") != "hinchinbrook island": bad.append(("qld", "hinchinbrook phrase"))
if qldc.park_distinctive("Danbulla State Forest 1") != "danbulla": bad.append(("qld", "state forest number"))
if qldc.park_distinctive("Apudthama National Park (Cape York Peninsula Aboriginal Land)") != "apudthama": bad.append(("qld", "cypal phrase"))
if qldc.park_distinctive("Girramay National Park") != "girramay" or qldc.park_distinctive("Girringun National Park") != "girringun": bad.append(("qld", "girra neighbours"))
if qldc.park_search_key(["Conondale National Park", "Imbil State Forest 1"]) != "conondale|imbil": bad.append(("qld", "two parks"))
_phrase_cases = (
    (["girraween"], "girraween", True),
    (["girraween"], "girra", False),
    (["girraween"], "Girraween", True),
    (["girramay"], "girraween", False),
    (["girringun"], "girraween", False),
    (["great sandy"], "great sandy", True),
    (["great sandy"], "sandy great", False),
    (["main range"], "main range", True),
    (["main range"], "range", False),
    (["hinchinbrook island"], "hinchinbrook", True),
    (["hinchinbrook island"], "island", False),
    (["hinchinbrook island"], "islands", False),
    (["girraween"], "national", False),
    (["girraween"], "park", False),
    (["girraween"], "national park", False),
    (["mount barney"], "mount", False),
    (["mount barney"], "barney", True),
    (["mount barney"], "mount barney", True),
)
for _phrases, _query, _want in _phrase_cases:
    if qldc.park_query_match(_phrases, _query) != _want: bad.append(("qld", "park query", _query, _want))
if qldc.park_display_name(["Imbil State Forest 1", "Conondale National Park"], "Lake Borumba") != "Conondale National Park": bad.append(("qld", "prefer national park"))
if qldc.park_display_name(["Girraween National Park"], "Girraween camping area") != "": bad.append(("qld", "name already has the park"))
_castle_title = "Castle Rock Camp Area | CampConditions.au"
_castle_desc = "Castle Rock Camp Area in Southern Queensland Country, Queensland. QPWS camping ground in the QSpatial tourist points layer. Closed only where a QPWS park alert applies. Fees and facilities are not in this layer."
_castle_new = qldc.park_title_and_description(_castle_title, _castle_desc, "Castle Rock Camp Area", "Castle Rock Camp Area", ["Girraween National Park"])
if _castle_new[0] != "Castle Rock Camp Area, Girraween National Park | CampConditions.au": bad.append(("qld", "castle title", _castle_new[0]))
if not _castle_new[1].startswith("Castle Rock Camp Area, Girraween National Park in Southern Queensland Country, Queensland. "): bad.append(("qld", "castle meta", _castle_new[1]))
if "Closed only where a QPWS park alert applies." not in _castle_new[1] or "QPWS camping ground in the QSpatial tourist points layer." not in _castle_new[1]: bad.append(("qld", "castle meta wording"))
if qldc.park_title_and_description(_castle_title, _castle_desc, "Castle Rock Camp Area", "Castle Rock Camp Area", None) != (_castle_title, _castle_desc): bad.append(("qld", "no parks is a no-op"))
_closed_title = "Some Camp — closed | CampConditions.au"
_closed_desc = "Some Camp in Region, Queensland. Status: closed. Type: Rest area."
_closed_new = qldc.park_title_and_description(_closed_title, _closed_desc, "Some Camp", "Some Camp", ["Girraween National Park"])
if _closed_new[0] != "Some Camp, Girraween National Park — closed | CampConditions.au" or "Status: closed." not in _closed_new[1]: bad.append(("qld", "status wording kept", _closed_new))
_long_name = "A" * 90
_long_title = _long_name + " | CampConditions.au"
_long_desc = _long_name + " in Region, Queensland."
_long_new = qldc.park_title_and_description(_long_title, _long_desc, _long_name, _long_name, ["Girraween National Park"])
if _long_new[0] != _long_title or not _long_new[1].startswith(_long_name + ", Girraween National Park in Region"): bad.append(("qld", "long title drops the park", _long_new))
_js_generic = re.search(r"var PARK_GENERIC = \{([^}]+)\}", build_src)
if not _js_generic or set(re.findall(r'"([a-z]+)"', _js_generic.group(1))) != set(qldc.PARK_GENERIC_WORDS): bad.append(("build.py", "park generic words"))
if "pWords[at + k] !== qWords[k]" not in build_src or "nWords[j].indexOf(qWords[i]) === 0" not in build_src or "viaPark" not in build_src: bad.append(("build.py", "park search matching"))
# Queensland pages, when the preview build includes them.
if os.path.isfile(os.path.join(D, "qld", "index.html")):
  _q_feed = [c for c in feed["camps"] if "/qld/camp/" in (c.get("url") or "")]
  if len(_q_feed) < 500: bad.append(("qld", "feed camps", len(_q_feed)))
  _q_closed = [c for c in _q_feed if c.get("status") == "closed"]
  for _c in _q_closed:
    _cl_url = str(((_c.get("closure") or {}).get("source_url")) or "")
    # QPWS camps must link the QPWS notice. Council and operator camps (OSM source) may link their own official or operator page.
    if not _cl_url.startswith("https://parks.qld.gov.au/") and not (_c.get("source") == "osm" and _cl_url.startswith("https://")):
      bad.append(("qld", "closure without QPWS link", _c.get("slug")))
  for _c in _q_feed[:2000]:
    if _c.get("source") == "qpws":
      _p = os.path.join(D, "qld", "camp", _c["slug"], "index.html")
      # Visible text only: the shared closure script names NPWS for NSW estimated end dates.
      _t = re.sub(r"<script.*?</script>", "", open(_p, encoding="utf-8").read() if os.path.isfile(_p) else "", flags=re.S)
      if "NPWS" in _t.replace("QPWS", ""): bad.append(("qld", "NPWS wording on QPWS page", _c["slug"])); break
  # /qld/ search also matches the distinctive park name. Camp names and towns stay as they were.
  def _fold_q(value):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", (value or "").lower())).strip()
  def _name_score(label, query):
    folded_name, folded_query = _fold_q(label), _fold_q(query)
    if len(folded_query) < 2 or not folded_name: return -1
    if folded_name == folded_query: return 0
    query_words, name_words = folded_query.split(" "), folded_name.split(" ")
    partial = False
    for word in query_words:
      if any(part.startswith(word) for part in name_words):
        continue
      if word in folded_name:
        partial = True
        continue
      return -1
    if folded_name.startswith(folded_query): return 1
    return 3 if partial else 2
  _qld_pts = [expand_map_point(p) for p in json.load(open(os.path.join(D, "map-points", "qld.json"), encoding="utf-8"))]
  _qld_towns = json.load(open(os.path.join(D, "qld-towns.json"), encoding="utf-8"))
  def _park_line(slug):
    _page = os.path.join(D, "qld", "camp", slug, "index.html")
    if not os.path.isfile(_page): return ""
    _match = re.search(r"<p>Park: (.*?)</p>", open(_page, encoding="utf-8").read())
    return html.unescape(_match.group(1)) if _match else ""
  def _shown_parks(slug, allowed):
    """Park names on the page. QPWS pages have a Park line. Other camps name the park in the description."""
    _line = _park_line(slug)
    if _line:
      return [part.strip() for part in _line.split(";") if part.strip()]
    _page = os.path.join(D, "qld", "camp", slug, "index.html")
    _html = open(_page, encoding="utf-8").read() if os.path.isfile(_page) else ""
    _title_m = re.search(r"<title>(.*?)</title>", _html)
    _title = html.unescape(_title_m.group(1)) if _title_m else ""
    _meta_m = re.search(r'<meta name="description" content="([^"]*)"', _html)
    _meta = html.unescape(_meta_m.group(1)) if _meta_m else ""
    return [name for name in allowed if name in _title or name in _meta]
  def _camp_hits(query, use_park):
    found = []
    for _camp in _qld_pts:
      if _name_score(_camp.get("name") or "", query) >= 0:
        found.append(_camp)
      elif use_park and qldc.park_query_match((_camp.get("park") or "").split("|"), query):
        found.append(_camp)
    return found
  def _expect_park(query, allowed, exact=None):
    _before = _camp_hits(query, False)
    _after = _camp_hits(query, True)
    _slugs = [c["slug"] for c in _after]
    if len(_slugs) != len(set(_slugs)): bad.append(("qld search", query, "duplicate"))
    if exact is not None and len(_after) != exact: bad.append(("qld search", query, "count", len(_after), "before", len(_before)))
    for _camp in _after:
      _parts = _shown_parks(_camp["slug"], allowed)
      if not _parts or any(part not in allowed for part in _parts):
        bad.append(("qld search", query, _camp["slug"], _parts))
        break
    _covered = {c["slug"] for c in _after}
    for _camp in _qld_pts:
      _phrase = _camp.get("park") or ""
      if _phrase and qldc.park_query_match(_phrase.split("|"), query) and _camp["slug"] not in _covered:
        bad.append(("qld search", query, "missed", _camp["slug"]))
        break
  _expect_park("girraween", {"Girraween National Park"}, 13)
  _expect_park("great sandy", {"Great Sandy National Park"})
  _expect_park("main range", {"Main Range National Park", "Main Range Conservation Park"})
  # Glen Rock is in Main Range Conservation Park. The distinctive name is the same phrase.
  _mr_cp = [c["slug"] for c in _camp_hits("main range", True) if _park_line(c["slug"]) == "Main Range Conservation Park"]
  if _mr_cp != ["glen-rock-camping-area"]: bad.append(("qld search", "main range conservation park", _mr_cp))
  _expect_park("hinchinbrook", {"Hinchinbrook Island National Park"})
  if _camp_hits("girraween", False) or _camp_hits("great sandy", False) or _camp_hits("main range", False) or _camp_hits("hinchinbrook", False):
    bad.append(("qld search", "park queries already matched camp names"))
  _girra_towns = [t["name"] for t in _qld_towns if _name_score(t.get("name") or "", "girraween") >= 0]
  if "Girraween" not in _girra_towns: bad.append(("qld search", "Girraween town"))
  if not any(_name_score(t.get("name") or "", "girra") >= 0 and t.get("name") == "Girraween" for t in _qld_towns):
    bad.append(("qld search", "girra still matches the Girraween town"))
  for _generic in ("national", "park", "island", "girra"):
    _before_slugs = [c["slug"] for c in _camp_hits(_generic, False)]
    _after_slugs = [c["slug"] for c in _camp_hits(_generic, True)]
    if _before_slugs != _after_slugs: bad.append(("qld search", _generic, "park matches added", len(_after_slugs) - len(_before_slugs)))
  _girr_after = {c["slug"] for c in _camp_hits("girraween", True)}
  if any("girramay" in (_park_line(s) + s).lower() or "girringun" in (_park_line(s) + s).lower() for s in _girr_after):
    bad.append(("qld search", "girraween mixed with girramay or girringun"))
  _castle = open(os.path.join(D, "qld", "camp", "castle-rock-camp-area", "index.html"), encoding="utf-8").read()
  _castle_title = html.unescape(re.search(r"<title>(.*?)</title>", _castle).group(1)) if re.search(r"<title>", _castle) else ""
  if not re.fullmatch(r"Castle Rock Camp Area, (near .+|Southern Queensland Country) QLD \| CampConditions.au", _castle_title):
    bad.append(("castle-rock-camp-area", "title", _castle_title))
  if "<h1>Castle Rock Camp Area</h1>" not in _castle: bad.append(("castle-rock-camp-area", "h1-kept"))
  if '<meta name="description" content="Castle Rock Camp Area, Girraween National Park in Southern Queensland Country, Queensland. QPWS camping ground in the QSpatial tourist points layer. Closed only where a QPWS park alert applies. Fees and facilities are not in this layer.">' not in _castle:
    bad.append(("castle-rock-camp-area", "meta"))
  if "<h1>Castle Rock Camp Area</h1>" not in _castle: bad.append(("castle-rock-camp-area", "h1"))
  if "No QPWS closure alert names this camping area or closes its park." not in _castle: bad.append(("castle-rock-camp-area", "closure wording"))
  if '"containedInPlace": {"@type": "AdministrativeArea", "name": "Southern Queensland Country, Queensland"}' not in _castle: bad.append(("castle-rock-camp-area", "json-ld place"))
  for _camp in _qld_pts:
    _page = os.path.join(D, "qld", "camp", _camp["slug"], "index.html")
    if not os.path.isfile(_page):
      continue
    _html_page = open(_page, encoding="utf-8").read()
    _title = html.unescape(re.search(r"<title>(.*?)</title>", _html_page).group(1))
    _h1 = html.unescape(re.search(r"<h1>(.*?)</h1>", _html_page).group(1))
    if _title.startswith(_h1 + ", ") and len(_title) > qldc.TITLE_PARK_LIMIT:
      bad.append(("qld title length", _camp["slug"], len(_title)))
      break
  for _state_map in ("vic", "nsw", "sa", "tas"):
    _raw_path = os.path.join(D, "map-points", _state_map + ".json")
    if not os.path.isfile(_raw_path):
      continue
    _raw_pts = json.load(open(_raw_path, encoding="utf-8"))
    if any(len(p) > 14 and p[14] for p in _raw_pts): bad.append((_state_map, "park field on a camp without parks"))
  _qld_map_js = open(os.path.join(D, "map-qld.js"), encoding="utf-8").read()
  if "function parkScore" not in _qld_map_js or "PARK_GENERIC" not in _qld_map_js: bad.append(("map-qld.js", "park search"))
  # QLD digest sign-up: home offers QLD unticked; QLD pages carry the form with QLD ticked and both digest links stay on the page.
  if 'name="states" value="qld"' not in home or 'name="states" value="qld" checked' in home: bad.append(("/", "qld signup state"))
  _q_pages = [os.path.join(D, "qld", "index.html")]
  _q_first = next((c for c in _q_feed if c.get("source") == "qpws"), None)
  if _q_first: _q_pages.append(os.path.join(D, "qld", "camp", _q_first["slug"], "index.html"))
  for _qp in _q_pages:
    _qh = open(_qp, encoding="utf-8").read() if os.path.isfile(_qp) else ""
    if 'id="digest-form"' not in _qh or 'name="states" value="qld" checked' not in _qh or 'name="states" value="vic" checked' in _qh or 'name="states" value="nsw" checked' in _qh: bad.append((_qp[len(D):], "qld signup form"))
    if 'class="digest-cta" href="#newsletter"' not in _qh or '<a href="#newsletter">Free digest</a>' not in _qh or _qh.count('class="banner-row') != 2: bad.append((_qp[len(D):], "qld digest links"))
  _priv = open(os.path.join(D, "privacy", "index.html"), encoding="utf-8").read()
  if _priv_states not in _priv or "Queensland" not in _priv: bad.append(("/privacy/", "qld digest"))
  _q_src = open(os.path.join(D, "status.json"), encoding="utf-8").read()
  if "apikey" in _q_src.lower(): bad.append(("qld", "api key in status.json"))
  import contacts as _q_contacts
  _qgov_pages = _qpws_web = 0
  _qld_rest = [c for c in _q_feed if c.get("category") == "Rest area"]
  _qld_rest_ok = 0
  for _c in _q_feed:
    _p = os.path.join(D, "qld", "camp", _c["slug"], "index.html")
    if not os.path.isfile(_p):
      continue
    _t = open(_p, encoding="utf-8").read()
    if _q_contacts.QGOV_LABEL in _t:
      _qgov_pages += 1
      if 'href="tel:137468"' not in _t:
        bad.append((_c["slug"], "13 QGOV label without the call button"))
    if _c.get("category") == "Rest area":
      if (_q_contacts.TMR_WEBSITE in _t and 'href="tel:132380"' in _t and _q_contacts.TMR_LABEL in _t
          and "20 hours" in _t and "not camping" in _t and _q_contacts.QGOV_LABEL not in _t
          and "Overnight stays are not confirmed" not in _t and "Max stay: ask operator" not in _t):
        _qld_rest_ok += 1
      else:
        bad.append((_c["slug"], "qld rest area contact"))
    if _c.get("source") == "qpws":
      _q_site = re.findall(r'<a class="btn" href="([^"]+)"[^>]*>Website</a>', _t)
      if _q_site:
        if all(_u.startswith("https://parks.qld.gov.au/") for _u in _q_site):
          _qpws_web += 1
        else:
          bad.append((_c["slug"], "qpws website is not an official QPWS page")); break
    if _c.get("source") == "qpws" and _q_contacts.QGOV_LABEL not in _t and not (_c.get("category") == "Rest area"):
      bad.append((_c["slug"], "QPWS page missing 13 QGOV")); break
  if _qld_rest_ok != len(_qld_rest):
    bad.append(("qld", "rest contacts %s of %s" % (_qld_rest_ok, len(_qld_rest))))
  if _qgov_pages < 1:
    bad.append(("qld", "no 13 QGOV pages"))
  if _qpws_web < 310:
    bad.append(("qld", "official QPWS park Website buttons %s, expected at least 310" % _qpws_web))
  print("QLD contact pages: %s show 13 QGOV, %s rest areas gained road contacts, %s QPWS official park Website buttons" % (_qgov_pages, _qld_rest_ok, _qpws_web))
  print("NSW contact pages: %s show the NPWS info line, %s rest areas gained road contacts, %s NPWS official park Website buttons" % (_npws_line, _nsw_rest_ok, _npws_web))
# Built pages: an unmapped camp says "No fire district mapped" (never "No Rating" for that),
# and a fallback camp shows its district's official rating plus the boundary note.
_unmapped_pages = _fallback_pages = 0
for _st in ("vic", "nsw", "qld"):
  _cdir = os.path.join(D, _st, "camp")
  if not os.path.isdir(_cdir): continue
  for _slug in os.listdir(_cdir):
    _fp = os.path.join(_cdir, _slug, "index.html")
    if not os.path.isfile(_fp): continue
    _t = open(_fp, encoding="utf-8").read()
    if "fire-unmapped" in _t:
      _unmapped_pages += 1
      _para = re.search(r'<p class="muted fire-line fire-unmapped"[^>]*>(.*?)</p>', _t, re.S)
      if not _para or "No fire district mapped" not in _para.group(1) or "no rating" in _para.group(1).lower():
        bad.append((_slug, "unmapped fire wording")); continue
      if _t.count('class="banner-row') != 2: bad.append((_slug, "header rows"))
    if "Nearest official district:" in _t:
      _fallback_pages += 1
      _line = re.search(r'<p class="muted fire-line"[^>]*>(.*?)</p>', _t, re.S)
      if not _line or not re.search(r": [A-Z][A-Za-z ]+ (today|tomorrow)", _line.group(1)):
        bad.append((_slug, "fallback without official rating"))
print(f"fire fallback: {_fallback_pages} camp pages use the nearest district, {_unmapped_pages} show No fire district mapped")
# Town landing pages. Counts and distances come from the camp coordinates.
import town_pages as _towns
def _tcamps(*rows):
  return [{"name": n, "lat": la, "lon": lo, "slug": n, "status": "open"} for n, la, lo in rows]
def _north(lat, kilometres):
  return lat + kilometres / 111.0
_rows = [(f"a{i}", _north(0, 1 + i), 0.01) for i in range(6)]
_rows += [(f"g{i}", _north(2.0, i * 0.01), 0.0) for i in range(6)]
_rows += [("solo", 5.0, 5.0)]
_idx = _towns.CampIndex(_tcamps(*_rows))
_chosen, _skipped = _towns.choose_named(
  [{"name": "Alpha", "lat": 0, "lon": 0, "place": "town"},
   {"name": "Beta", "lat": 0, "lon": 5 / 111.0, "place": "town"},
   {"name": "Gamma", "lat": 2, "lon": 0, "place": "town"},
   {"name": "Thin", "lat": 5, "lon": 5, "place": "town"}],
  _idx, lambda lon, lat: "west",
  ["Alpha", "Beta", "Thin", "Gamma", "Missing"])
if {c["name"] for c in _chosen} != {"Alpha", "Gamma"}: bad.append(("towns", "chosen", [c["name"] for c in _chosen]))
if _chosen and any(c["count"] < _towns.MIN_CAMPS for c in _chosen): bad.append(("towns", "minimum"))
_why = {row["name"]: row["why"] for row in _skipped}
if "Beta" not in _why or "Thin" not in _why or "Missing" not in _why: bad.append(("towns", "skipped", _why))
def _at(lat, lon, kilometres):
  # Scale a northward step so the haversine distance matches kilometres.
  guess = lat + kilometres / 100.0
  dist = _towns.km(lat, lon, guess, lon) or 1
  return lat + (guess - lat) * (kilometres / dist)
_base_lat, _base_lon = -37.0, 145.0
_rim = _at(_base_lat, _base_lon, _towns.RADIUS_KM)
while _towns.km(_base_lat, _base_lon, _rim, _base_lon) > _towns.RADIUS_KM:
  _rim -= 1e-7
_edge = _towns.CampIndex([{"name": "here", "lat": _base_lat, "lon": _base_lon, "slug": "here", "status": "open"},
                          {"name": "rim", "lat": _rim, "lon": _base_lon, "slug": "rim", "status": "open"}])
if len(_edge.within(_base_lat, _base_lon, _towns.RADIUS_KM)) != 2: bad.append(("towns", "radius edge"))
_over = _towns.CampIndex([{"name": "here", "lat": _base_lat, "lon": _base_lon, "slug": "here", "status": "open"},
                          {"name": "out", "lat": _at(_base_lat, _base_lon, _towns.RADIUS_KM + 1), "lon": _base_lon, "slug": "out", "status": "open"}])
if len(_over.within(_base_lat, _base_lon, _towns.RADIUS_KM)) != 1: bad.append(("towns", "radius over"))
_town_states = ("vic", "nsw", "qld", "sa", "tas")
_town_pages = []
_town_by_state = { _st: set() for _st in _town_states }
for _st in _town_states:
  _dir = os.path.join(D, _st, "near")
  if not os.path.isdir(_dir):
    bad.append((_st, "town dir")); continue
  for _slug in sorted(os.listdir(_dir)):
    _fp = os.path.join(_dir, _slug, "index.html")
    if os.path.isfile(_fp):
      _town_pages.append((_st, _slug, _fp))
      _town_by_state[_st].add(_slug)
# Fifty pages from Victoria, New South Wales and Queensland, plus the South
# Australian and Tasmanian touring towns that clear the same threshold.
if not (70 <= len(_town_pages) <= 85): bad.append(("towns", "count", len(_town_pages)))
for _st, _need in (
  ("sa", {"port-lincoln", "normanville", "cape-jervis", "yorketown", "wilpena-chalet", "marion-bay", "penneshaw"}),
  ("tas", {"coles-bay", "swansea", "bicheno", "st-helens", "dover", "derwent-bridge", "adventure-bay"}),
):
  _missing = _need - _town_by_state[_st]
  if _missing: bad.append((_st, "town pages", sorted(_missing)))
_feed_by = {}
for _c in feed["camps"]:
  _feed_by[_c["url"].replace("https://campconditions.au", "")] = _c
# Place points for every town page, so a camp can be checked against the nearest town.
# The closest camp on a page can sit nearer another chosen town when the 30 km circles overlap.
_town_points = {}
for _st, _slug, _fp in _town_pages:
  _blocks = _ld_blocks(open(_fp, encoding="utf-8").read())
  _place = next((b for b in _blocks if b.get("@type") == "Place"), {})
  _geo = _place.get("geo") or {}
  _town_points[f"/{_st}/near/{_slug}/"] = (_geo.get("latitude"), _geo.get("longitude"), _st)
for _st, _slug, _fp in _town_pages:
  _html = open(_fp, encoding="utf-8").read()
  _path = f"/{_st}/near/{_slug}/"
  if 'class="town-v2' in _html or "town-v2-summary" in _html:
    # B3 v2 town pages (TOWN_PAGES_V2=1) are checked by scripts/test_town_pages_v2.py.
    continue
  if _path not in sm: bad.append((_path, "sitemap")); break
  if f"<h1>Camping near " not in _html or "in a straight line" not in _html or "not by road" not in _html:
    bad.append((_path, "wording")); break
  if _st in ("sa", "tas") and not states.signup_allowed(states.by_slug(_st)):
    # Signup stays off until release.signup is on. The page shows the
    # coming-soon line and does not post to /api/subscribe.
    _soon = "SA weekly email coming soon" if _st == "sa" else "Tas weekly email coming soon"
    if _soon not in _html or 'action="/api/subscribe"' in _html or 'name="states"' in _html:
      bad.append((_path, "signup held")); break
  elif f'name="states" value="{_st}" checked' not in _html:
    bad.append((_path, "signup")); break
  for _other in _town_states:
    if _other != _st and f'name="states" value="{_other}" checked' in _html:
      bad.append((_path, "other state ticked")); break
  _blocks = _ld_blocks(_html)
  _types = [b.get("@type") for b in _blocks]
  if "ItemList" not in _types or "BreadcrumbList" not in _types or "Place" not in _types:
    bad.append((_path, "json-ld", _types)); break
  _place = next(b for b in _blocks if b.get("@type") == "Place")
  _geo = _place.get("geo") or {}
  _item = next(b for b in _blocks if b.get("@type") == "ItemList")
  _camp_hrefs = re.findall(r'href="(/%s/camp/[^"]+/)"' % _st, _html)
  if len(_camp_hrefs) != len(set(_camp_hrefs)) or len(_camp_hrefs) != _item.get("numberOfItems") or len(_camp_hrefs) < _towns.MIN_CAMPS:
    bad.append((_path, "camp count", len(_camp_hrefs), _item.get("numberOfItems"))); break
  if str(len(_camp_hrefs)) not in _html.split("<h1>", 1)[-1][:400]:
    bad.append((_path, "count not in intro")); break
  _far = None
  for _href in _camp_hrefs:
    _camp = _feed_by.get(_href)
    if not _camp:
      bad.append((_path, "unknown camp", _href)); _far = True; break
    if _towns.km(_geo.get("latitude"), _geo.get("longitude"), _camp["lat"], _camp["lon"]) > _towns.RADIUS_KM + 0.05:
      bad.append((_path, "outside radius", _camp.get("name"))); _far = True; break
  if _far: break
  _sample = None
  for _href in _camp_hrefs:
    _camp = _feed_by[_href]
    _best, _best_d = None, None
    for _tpath, (_tlat, _tlon, _tst) in _town_points.items():
      if _tst != _st or _tlat is None or _tlon is None:
        continue
      _d = _towns.km(_camp["lat"], _camp["lon"], _tlat, _tlon)
      if _d <= _towns.RADIUS_KM + 0.05 and (_best is None or _d < _best_d):
        _best, _best_d = _tpath, _d
    if _best == _path:
      _sample = _href
      break
  if not _sample:
    bad.append((_path, "no listed camp has this town as its nearest")); break
  _camp_html = open(os.path.join(D, _sample.strip("/"), "index.html"), encoding="utf-8").read()
  if _path not in _camp_html:
    bad.append((_sample, "camp does not link to its town")); break
  if "Nearby camps" not in _camp_html or "in a straight line" not in _camp_html:
    bad.append((_sample, "nearby camps")); break
  _region = re.search(r'href="(/%s/[a-z0-9-]+/)"' % _st, _html.split("<h1>", 1)[0])
  if _region and _path not in open(os.path.join(D, _region.group(1).strip("/"), "index.html"), encoding="utf-8").read():
    bad.append((_path, "region does not link back")); break
if os.path.isdir(os.path.join(D, "act")) or os.path.isdir(os.path.join(D, "act", "near")):
  bad.append(("towns", "act built"))
# A dated notice carries its start and end so the browser can move upcoming,
# closed and ended without waiting for the next build. The build-time label stays.
# Pins follow whichever SA camp has a current notice window in this build.
import notice_phase as _notice
_sa_notice_camps = []
for _camp in feed["camps"]:
  if "/sa/camp/" not in (_camp.get("url") or ""):
    continue
  _window = _notice.notice_window(_camp)
  if _window:
    _sa_notice_camps.append((_camp, _window))
_sa_home = os.path.join(D, "sa", "index.html")
if not _sa_notice_camps:
  print("SKIPPED: box-flat notice tests - no current SA notice window")
else:
  _sa_home_html = open(_sa_home, encoding="utf-8").read() if os.path.isfile(_sa_home) else ""
  for _camp, (_start, _end, _built) in _sa_notice_camps:
    _slug = _camp.get("slug") or ""
    _page = os.path.join(D, "sa", "camp", _slug, "index.html")
    if not os.path.isfile(_page):
      bad.append((_slug, "notice instants"))
      continue
    _notice_html = open(_page, encoding="utf-8").read()
    if (_start is not None and f'data-notice-start="{_start.isoformat()}"' not in _notice_html) or (_end is not None and f'data-notice-end="{_end.isoformat()}"' not in _notice_html):
      bad.append((_slug, "notice instants"))
    if "function noticePhase" not in _notice_html or "campApplyNoticePhase" not in _notice_html:
      bad.append((_slug, "view-time script"))
    _built_phase = re.search(r'data-notice-built="(upcoming|closed)"', _notice_html)
    _line = re.search(r'<p class="status-line"[^>]*>(.*?)</p>', _notice_html)
    _badge = re.search(r'<span class="badge [^"]+"[^>]*>([^<]+)</span>', _line.group(1) if _line else "")
    if not _built_phase or not _badge or _badge.group(1) not in ("Upcoming closure", "Closed"):
      bad.append((_slug, "build label", _built_phase.group(1) if _built_phase else "", _badge.group(1) if _badge else ""))
    elif (_built_phase.group(1) == "upcoming" and _badge.group(1) != "Upcoming closure") or (_built_phase.group(1) == "closed" and _badge.group(1) != "Closed"):
      bad.append((_slug, "label disagrees with data-notice-built", _built_phase.group(1), _badge.group(1)))
    elif _built_phase.group(1) != _built:
      bad.append((_slug, "label disagrees with data-notice-built", _built_phase.group(1), _built))
    if _slug not in _sa_home_html:
      bad.append(("/sa/", "notice windows"))
_tas_page = os.path.join(D, "tas", "index.html")
if os.path.isfile(_tas_page):
  _tas_html = open(_tas_page, encoding="utf-8").read()
  if "Park alerts checked " not in _tas_html or "Park alerts updated " in _tas_html:
    bad.append(("/tas/", "checked wording"))
  if "The feed was checked at " not in _tas_html or "last reviewed more than 2 days ago" not in _tas_html:
    bad.append(("/tas/", "newest alert wording"))
  if "may be out of date: the newest" in _tas_html:
    bad.append(("/tas/", "old stale wording"))
_parks_sa = (feed.get("sources") or {}).get("parks_sa") or {}
if not str(_parks_sa.get("url") or "").startswith("https://www.parks.sa.gov.au/know-before-you-go/closures-and-alerts"):
  bad.append(("status.json", "parks_sa url", _parks_sa.get("url")))
if _parks_sa.get("snapshot"):
  bad.append(("status.json", "parks_sa still a snapshot"))
if not _parks_sa.get("fetched"):
  bad.append(("status.json", "parks_sa fetched missing"))
elif _parks_sa.get("ok") is True and _parks_sa.get("fetched") != feed.get("generated"):
  bad.append(("status.json", "parks_sa fetched", _parks_sa.get("fetched"), feed.get("generated")))
elif _parks_sa.get("ok") is not True and _parks_sa.get("fetched") == feed.get("generated"):
  bad.append(("status.json", "parks_sa fallback fetched matches the build"))
_about_data = open(os.path.join(D, "about-the-data", "index.html"), encoding="utf-8").read() if os.path.isfile(os.path.join(D, "about-the-data", "index.html")) else ""
if "saved snapshot" in _about_data:
  bad.append(("/about-the-data/", "snapshot label"))
if "parks_sa" not in _about_data:
  bad.append(("/about-the-data/", "parks_sa row"))
_sa_checked = open(os.path.join(D, "sa", "index.html"), encoding="utf-8").read() if os.path.isfile(os.path.join(D, "sa", "index.html")) else ""
if "Parks SA closures checked " not in _sa_checked:
  bad.append(("/sa/", "checked wording"))
# NPWS reserve-boundary fetch: 3-minute budget, then the last-good layer, no per-page retry.
def check_npws_reserves_budget(bad):
  import contextlib, hashlib, io, json, os, tempfile, urllib.parse
  import nsw_conditions as nsw
  base = "https://example.test/npws-reserves"
  page1 = {"features": [{"attributes": {"reservename": "Live Park"}, "geometry": {}}], "exceededTransferLimit": True}
  saved = [{"attributes": {"reservename": "Saved Park"}, "geometry": {}}]
  class Clock:
    def __init__(self):
      self.t = 0
    def __call__(self):
      return self.t
  def calls_of(fn):
    log = []
    def wrap(name, url, timeout=90):
      log.append((name, url, timeout))
      return fn(name, url, timeout)
    wrap.log = log
    return wrap
  with tempfile.TemporaryDirectory() as cache:
    nsw._save_npws_reserves_copy(base, saved, "2026-11-18T03:07:16+11:00", cache)
    clock = Clock()
    def first_page(name, url, timeout=90):
      clock.t += 200
      return page1
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf):
      got = nsw._query_npws_reserves(calls_of(first_page), base, "reservename,reservetype", budget_seconds=180, clock=clock, cache_dir=cache)
    if got != saved:
      bad.append(("npws_reserves", "budget fallback", got))
    if "FALLBACK: npws_reserves exceeded 180s, using saved copy from 2026-11-18T03:07:16+11:00" not in buf.getvalue():
      bad.append(("npws_reserves", "budget fallback log", buf.getvalue()))
    clock = Clock()
    def fail_once(name, url, timeout=90):
      return None
    fetcher = calls_of(fail_once)
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf):
      got = nsw._query_npws_reserves(fetcher, base, "reservename,reservetype", budget_seconds=180, clock=clock, cache_dir=cache)
    if got != saved or len(fetcher.log) != 1:
      bad.append(("npws_reserves", "timeout fallback", got, len(fetcher.log)))
    if "FALLBACK: npws_reserves 503/timeout, using saved copy from 2026-11-18T03:07:16+11:00" not in buf.getvalue():
      bad.append(("npws_reserves", "timeout fallback log", buf.getvalue()))
  with tempfile.TemporaryDirectory() as cache:
    def one_page(name, url, timeout=90):
      return {"features": [{"attributes": {"reservename": "Fresh Park"}}], "exceededTransferLimit": False}
    got = nsw._query_npws_reserves(one_page, base, "reservename,reservetype", budget_seconds=180, clock=Clock(), cache_dir=cache)
    if not got or got[0]["attributes"]["reservename"] != "Fresh Park":
      bad.append(("npws_reserves", "live save", got))
    loaded, fetched = nsw._load_npws_reserves_copy(base, cache)
    if loaded != got or not fetched:
      bad.append(("npws_reserves", "complete copy not saved", loaded, fetched))
    def boom(name, url, timeout=90):
      return None
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf):
      again = nsw._query_npws_reserves(boom, base, "reservename,reservetype", budget_seconds=180, clock=Clock(), cache_dir=cache)
    if again != got:
      bad.append(("npws_reserves", "reuse complete copy", again))
  with tempfile.TemporaryDirectory() as cache:
    prefix = base + "/query?"
    for offset, count, exceeded in ((0, 25, True), (25, 24, False)):
      params = urllib.parse.urlencode({
        "where": "1=1", "outFields": "reservename,reservetype", "returnGeometry": "true",
        "outSR": "4326", "f": "json", "resultOffset": str(offset), "resultRecordCount": "25",
      })
      url = prefix + params
      doc = {"features": [{"attributes": {"reservename": "P%s" % i}} for i in range(count)], "exceededTransferLimit": exceeded}
      path = os.path.join(cache, hashlib.sha256(url.encode("utf-8")).hexdigest() + ".json")
      with open(path, "w", encoding="utf-8") as handle:
        json.dump({"url": url, "fetched": "2026-11-18T03:07:16+11:00", "doc": doc}, handle)
    def fail(name, url, timeout=90):
      return None
    buf = io.StringIO()
    with contextlib.redirect_stderr(buf):
      got = nsw._query_npws_reserves(fail, base, "reservename,reservetype", budget_seconds=180, clock=Clock(), cache_dir=cache)
    if not got or len(got) != 49:
      bad.append(("npws_reserves", "rebuild from page copies", None if got is None else len(got)))
    if "using saved copy from 2026-11-18T03:07:16+11:00" not in buf.getvalue():
      bad.append(("npws_reserves", "page-copy fallback log", buf.getvalue()))
  def dead(name, url):
    return None
  if nsw._query(dead, "rfs_fire_areas", "https://example.test/rfs", "firearea") is not None:
    bad.append(("rfs_fire_areas", "query still retries or falls back"))

def _check_crumbs(path, html_text, bad):
  for block in _ld_blocks(html_text):
    if block.get("@type") != "BreadcrumbList":
      continue
    elements = block.get("itemListElement") or []
    if not elements:
      bad.append(("seo", path, "empty breadcrumbs"))
      return
    if not str(block.get("name") or "").strip() or str(block.get("name") or "").strip().lower() == "unnamed item":
      bad.append(("seo", path, "unnamed breadcrumb list"))
      return
    for item in elements:
      name = str(item.get("name") or "").strip()
      node = item.get("item")
      url = node_name = ""
      if isinstance(node, dict):
        url = str(node.get("url") or node.get("@id") or "")
        node_name = str(node.get("name") or "").strip()
      elif isinstance(node, str):
        url = node
        node_name = name
      if not name or name.lower() == "unnamed item" or not node_name or node_name.lower() == "unnamed item":
        bad.append(("seo", path, "unnamed breadcrumb", item.get("position"), name))
        return
      if not url.startswith("https://campconditions.au/"):
        bad.append(("seo", path, "breadcrumb url", url))
        return
      if isinstance(node, dict) and node_name != name:
        bad.append(("seo", path, "breadcrumb name mismatch", name, node_name))
        return
_home_title = re.search(r"<title>(.*?)</title>", home)
_home_want = seo_drop_brand(f"Camp conditions and closures for {_codes} | CampConditions.au")
if not _home_title or html.unescape(_home_title.group(1)) != _home_want:
  bad.append(("seo", "home title", _home_title.group(1) if _home_title else ""))
_home_main_early = home.split("<main>", 1)[-1].split("</main>", 1)[0]
_intro_m = re.search(r"<p><a href=\"/closures-this-weekend/\">Closures</a> and camp conditions for <strong>\d+</strong> campgrounds in (.*?)</p>", _home_main_early)
if not _intro_m:
  bad.append(("seo", "home intro links"))
else:
  for _slug, _name in (("vic", "Victoria"), ("nsw", "New South Wales"), ("qld", "Queensland"), ("sa", "South Australia"), ("tas", "Tasmania")):
    if f'<a href="/{_slug}/">{_name}</a>' not in _intro_m.group(1):
      bad.append(("seo", "home state link", _slug))
_about_plain = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", re.search(r"<h1>(.*?)</h1>", about, re.S).group(1)))).strip() if re.search(r"<h1>", about) else ""
_about_title = html.unescape(re.search(r"<title>(.*?)</title>", about).group(1)) if re.search(r"<title>", about) else ""
_about_desc = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', about).group(1)) if re.search(r'name="description"', about) else ""
_about_head = about.split("</head>", 1)[0]
_about_og = html.unescape(re.search(r'property="og:title" content="([^"]*)"', _about_head).group(1)) if re.search(r'property="og:title"', _about_head) else ""
_about_tw = html.unescape(re.search(r'name="twitter:title" content="([^"]*)"', _about_head).group(1)) if re.search(r'name="twitter:title"', _about_head) else ""
_about_og_desc = html.unescape(re.search(r'property="og:description" content="([^"]*)"', _about_head).group(1)) if re.search(r'property="og:description"', _about_head) else ""
_about_want = "CampConditions.au is a free digest of campground conditions in Victoria, New South Wales, Queensland, South Australia, Tasmania, the Northern Territory and Western Australia"
if not _about_plain.startswith(_about_want):
  bad.append(("seo", "about h1", _about_plain[:180]))
if _about_desc != _about_plain or _about_og_desc != _about_plain:
  bad.append(("seo", "about description", _about_desc[:120]))
if _about_title != _about_want or _about_og != _about_want or _about_tw != _about_want or _about_title.endswith("| CampConditions.au"):
  bad.append(("seo", "about title", _about_title, _about_og, _about_tw))
if "Who we are and where our data comes from." in about:
  bad.append(("seo", "about old description"))
for _url in ("https://www.youtube.com/@OptimumQuestforBigThings", "https://x.com/CampConditions", "https://www.facebook.com/profile.php?id=61595649879828"):
  if _url not in home or _url not in about:
    bad.append(("seo", "sameAs", _url))
def _dataset_blocks(text):
  return [b for b in _ld_blocks(text) if b.get("@type") == "Dataset" and b.get("url") == "https://campconditions.au/status.json"]
for _label, _text in (("home", home), ("about", about)):
  _sets = _dataset_blocks(_text)
  if len(_sets) != 1 or _sets[0].get("license") != "https://campconditions.au/terms/" or "about-the-data" not in str(_sets[0].get("usageInfo") or "") or "every three hours" not in _sets[0].get("description", ""):
    bad.append(("seo", "status dataset", _label))
if "/llms.txt" in sm:
  bad.append(("sitemap", "llms.txt listed"))
_sa_hub = open(os.path.join(D, "sa", "index.html"), encoding="utf-8").read() if os.path.isfile(os.path.join(D, "sa", "index.html")) else ""
_hub = re.search(r'<p class="muted hub-links">(.*?)</p>', _sa_hub)
if not _hub or 'href="/closures-this-weekend/"' not in _hub.group(1) or 'href="/tas/"' not in _hub.group(1) or ">TAS</a>" not in _hub.group(1) or 'href="/sa/"' in _hub.group(1):
  bad.append(("seo", "sa hub links", None if not _hub else _hub.group(1)[:240]))
_wk_states = open(os.path.join(D, "closures-this-weekend", "index.html"), encoding="utf-8").read() if os.path.isfile(os.path.join(D, "closures-this-weekend", "index.html")) else ""
for _slug, _name in (("nsw", "New South Wales"), ("qld", "Queensland"), ("sa", "South Australia"), ("tas", "Tasmania")):
  if f'<a href="/{_slug}/">{_name}</a>' not in _wk_states:
    bad.append(("seo", "closures state", _slug))
if "noindex" in home.split("</head>", 1)[0].lower():
  bad.append(("seo", "home noindex"))
if 'id="camp-map"' not in home or 'id="newsletter"' not in home or 'id="digest-form"' not in home:
  bad.append(("seo", "home map or digest"))
_home_browse = re.search(r'<section class="browse-by-state".*?</section>', home, re.S)
if not _home_browse:
  bad.append(("seo", "home browse by state"))
else:
  _browse_html = _home_browse.group(0)
  if '<h2 id="browse-by-state">Browse by state</h2>' not in _browse_html:
    bad.append(("seo", "home browse heading"))
  if "/camp/" in _browse_html or 'data-static-camps="home"' in home:
    bad.append(("seo", "home browse lists camps"))
  # Each state's own line, without the region and town links nested under it.
  _lines = re.findall(r'<li>(.*?)</li>', re.sub(r'<ul class="browse-by-state-more">.*?</ul>', "", _browse_html, flags=re.S), re.S)
  # Region and town links under each state: existing pages only, existing labels only.
  _more = re.findall(r'<ul class="browse-by-state-more">(.*?)</ul>', _browse_html, re.S)
  if len(_more) != len(list(states.enabled())):
    bad.append(("seo", "home region links per state", len(_more)))
  _region_links = 0
  _town_links = 0
  for _block in _more:
    for _href, _label in re.findall(r'<a href="([^"]+)">([^<]*)</a>', _block):
      _target = os.path.join(D, _href.strip("/"), "index.html")
      if not os.path.isfile(_target):
        bad.append(("seo", "home region link missing page", _href))
      if "/camp/" in _href:
        bad.append(("seo", "home browse lists camps", _href))
      if "/near/" in _href:
        _town_links += 1
        if not html.unescape(_label).startswith("Camping near "):
          bad.append(("seo", "home town link label", _href, _label))
      else:
        _region_links += 1
  if _region_links < 30 or _town_links < 10:
    bad.append(("seo", "home region/town link counts", _region_links, _town_links))
  for _href in ("/vic/high-country/", "/nsw/blue-mountains/"):
    if f'href="{_href}"' not in _browse_html:
      bad.append(("seo", "home missing region/town link", _href))
  _expected = []
  for _state in states.enabled():
    _slug = _state["slug"]
    _hub = open(os.path.join(D, _slug, "index.html"), encoding="utf-8").read()
    _count = re.search(r'id="count-closed">(\d+) closed</span>', _hub)
    if not _count:
      bad.append(("seo", "home browse missing state count", _slug))
      continue
    _label = f'{_state["name"]}: {_count.group(1)} closed, view all ›'
    _expected.append(f'<a href="/{_slug}/">{html.escape(_label)}</a>')
  if _lines != _expected:
    bad.append(("seo", "home browse lines", _lines, _expected))
  for _hidden in ("act",):
    if f'href="/{_hidden}/"' in _browse_html:
      bad.append(("seo", "home browse hidden", _hidden))
_home_main = home.split("<main>", 1)[-1].split("</main>", 1)[0]
_national = seo.national_disclaimer()
_home_warns = re.findall(r'<div class="warn"[^>]*>.*?</div>', _home_main, re.S)
_national_at = _home_main.find(_national)
if _home_warns != [_national] or not (0 <= _home_main.find('id="camp-map"') < _national_at < _home_main.find('id="newsletter"')):
  bad.append(("seo", "home disclaimer", _home_warns))
for _state in states.enabled():
  if _warning_kept(home, _state.get("safety_html") or ""):
    bad.append(("seo", "home stacked disclaimer", _state.get("slug")))
_about_main = about.split("<main>", 1)[-1].split("</main>", 1)[0]
if seo.national_disclaimer() in about or _about_main.count('<div class="warn">') != len(states.enabled()):
  bad.append(("seo", "about disclaimer count", _about_main.count('<div class="warn">')))
for _state in states.enabled():
  _labelled = seo.about_warning(_state)
  if not _warning_kept(about, _labelled):
    bad.append(("seo", "about disclaimer", _state.get("slug")))
  for _href in re.findall(r'href="([^"]+)"', _state.get("safety_html") or ""):
    if ('href="%s"' % _href) not in about:
      bad.append(("seo", "about warning link", _state.get("slug"), _href))
  for _href in re.findall(r'href="(https://[^"]+)"', (_state.get("copy") or {}).get("about_sources") or ""):
    if ('href="%s"' % _href) not in about:
      bad.append(("seo", "about source link", _state.get("slug"), _href))
for _labelled_box in (
  '<div class="warn"><strong>South Australia.</strong> No current notice does not mean the camp is open, so check before you travel.</div>',
  '<div class="warn"><strong>Tasmania.</strong> No current alert does not mean the camp is open, so check before you travel.</div>',
):
  if _labelled_box not in _about_main:
    bad.append(("seo", "about state label", _labelled_box[:48]))
if '<div class="warn">No current notice does not mean the camp is open, so check before you travel.</div>' in about or '<div class="warn">No current alert does not mean the camp is open, so check before you travel.</div>' in about:
  bad.append(("seo", "about unlabelled sa/tas"))
_DISCLAIMER = "This is not a confirmation the camp is open"
for _slug in ("vic", "nsw", "qld", "sa", "tas"):
  _hub = open(os.path.join(D, _slug, "index.html"), encoding="utf-8").read()
  if not _warning_kept(_hub, states.by_slug(_slug).get("safety_html") or "") or seo.national_disclaimer() in _hub:
    bad.append(("seo", _slug, "state disclaimer"))
  _section = re.search(r'<section class="static-camps" data-static-camps="(closed|sample)".*?</section>', _hub, re.S)
  if not _section:
    bad.append(("seo", _slug, "static section"))
    continue
  _hrefs = re.findall(r'<a href="(/%s/camp/[^"]+/)"' % _slug, _section.group(0))
  if not _hrefs or len(_hrefs) > 12:
    bad.append(("seo", _slug, "camp links", len(_hrefs)))
  _state_camps = [c for c in feed["camps"] if f"/{_slug}/camp/" in (c.get("url") or "")]
  _closed_urls = {c["url"].replace("https://campconditions.au", "") for c in _state_camps if c.get("status") == "closed"}
  if _closed_urls:
    if _section.group(1) != "closed" or any(href not in _closed_urls for href in _hrefs):
      bad.append(("seo", _slug, "closed list", _section.group(1), len(_hrefs), len(_closed_urls)))
    _labels = [html.unescape(part) for part in re.findall(r'<a href="/%s/camp/[^"]+/">([^<]+)</a>' % _slug, _section.group(0))]
    if _labels != sorted(_labels, key=str.casefold):
      bad.append(("seo", _slug, "closed order"))
  elif _section.group(1) != "sample" or len(_hrefs) > 8:
    bad.append(("seo", _slug, "sample list", _section.group(1), len(_hrefs)))
  _types = [b.get("@type") for b in _ld_blocks(_hub)]
  for _need in ("WebSite", "Organization", "FAQPage"):
    if _need not in _types:
      bad.append(("seo", _slug, "json-ld", _need, _types))
  _faq = next((b for b in _ld_blocks(_hub) if b.get("@type") == "FAQPage"), {})
  _questions = _faq.get("mainEntity") or []
  if not _questions or any(not q.get("name") or not ((q.get("acceptedAnswer") or {}).get("text")) for q in _questions):
    bad.append(("seo", _slug, "faq"))
  if 'id="camp-map"' not in _hub:
    bad.append(("seo", _slug, "map"))
  if _slug in ("sa", "tas"):
    _state_name = "South Australia" if _slug == "sa" else "Tasmania"
    for _h3 in re.findall(r"<h3[^>]*>(.*?)</h3>", _hub, re.S):
      _text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", _h3))).strip()
      if _text == _state_name:
        bad.append(("seo", _slug, "redundant h3"))
  _check_crumbs(f"/{_slug}/", _hub, bad)
_closed_seen = 0
for _camp in feed["camps"]:
  _url = _camp.get("url") or ""
  if "/camp/" not in _url:
    continue
  _parts = _url.split("/")
  _state = _parts[3] if len(_parts) > 3 else ""
  if _camp.get("status") != "closed" and _state not in ("sa", "tas"):
    continue
  _rel = _url.split("campconditions.au", 1)[-1].strip("/")
  _fp = os.path.join(D, _rel, "index.html")
  if not os.path.isfile(_fp):
    bad.append(("seo", "missing camp", _rel))
    continue
  _page = open(_fp, encoding="utf-8").read()
  _meta_m = re.search(r'<meta name="description" content="([^"]*)"', _page)
  _title_m = re.search(r"<title>(.*?)</title>", _page)
  if not _meta_m:
    bad.append(("seo", "meta", _rel))
    continue
  _meta = html.unescape(_meta_m.group(1))
  _title = html.unescape(_title_m.group(1)) if _title_m else ""
  if _camp.get("status") == "closed":
    _closed_seen += 1
    if _DISCLAIMER in _meta or not re.search(r"\bis closed\b", _meta) or "is it open?" in _title or "No Rating" in _meta:
      bad.append(("seo", "closed meta", _rel, _title, _meta[:240]))
      break
  elif _DISCLAIMER not in _meta or _meta.find(_DISCLAIMER) < 2 or _meta[_meta.find(_DISCLAIMER) - 2:_meta.find(_DISCLAIMER)] != ". ":
    bad.append(("seo", "check meta", _rel, _meta[:240]))
    break
if _closed_seen < 1:
  bad.append(("seo", "no closed camp pages checked"))
_open = next((c for c in feed["camps"] if c.get("status") == "open" and "/vic/camp/" in (c.get("url") or "")), None)
if _open:
  _open_rel = _open["url"].split("campconditions.au", 1)[-1].strip("/")
  _open_html = open(os.path.join(D, _open_rel, "index.html"), encoding="utf-8").read()
  _open_meta = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', _open_html).group(1))
  if _DISCLAIMER in _open_meta or not _open_meta.endswith(".") or "  " in _open_meta:
    bad.append(("seo", "open meta", _open.get("slug"), _open_meta[:240]))
_headers_txt = open(os.path.join(D, "_headers"), encoding="utf-8").read()
if re.search(r"(?i)noindex|x-robots-tag", _headers_txt):
  bad.append(("seo", "_headers robots"))
if not os.path.isfile(os.path.join(root, "functions", "_middleware.js")):
  bad.append(("seo", "middleware missing"))
_crumb_n = 0
_crumb_failed = False
for _dirpath, _dirnames, _filenames in os.walk(D):
  if _crumb_failed:
    break
  for _filename in _filenames:
    if _filename != "index.html":
      continue
    _fp = os.path.join(_dirpath, _filename)
    with open(_fp, encoding="utf-8") as _handle:
      _html_text = _handle.read()
    if "BreadcrumbList" not in _html_text:
      continue
    _rel = "/" + os.path.relpath(_fp, D).replace(os.sep, "/")
    if _rel.endswith("/index.html"):
      _rel = _rel[: -len("index.html")]
    _before = len(bad)
    _check_crumbs(_rel, _html_text, bad)
    if len(bad) != _before:
      _crumb_failed = True
      break
    _crumb_n += 1
if _crumb_n < 100:
  bad.append(("seo", "breadcrumb pages", _crumb_n))
check_npws_reserves_budget(bad)
# A problem with one camp (for example an override that clashes with the feed) is a warning:
# that camp should not hold back every other update. Site-wide problems still block, and so do
# camp problems past the quarantine threshold (see the end of this file), which point to a
# broken source or template.

# Camp <title> shape: "{Name}, near {Town} ST" or "{Name}, {Region} ST", clipped, unique.
_TITLE_BRAND = " | CampConditions.au"
_TITLE_ABBREV = {"vic": "VIC", "nsw": "NSW", "qld": "QLD", "sa": "SA", "tas": "TAS"}
_title_all = []
_title_paths = []
_CAMP_WORD_RE = re.compile(r"\b(camps?|campgrounds?|camping|campsites?)\b", re.I)
# City and town names from the files the build uses for title_town.
_title_towns = set()
_title_localities = set()
for _st, _fname, _is_places in (
    ("vic", "vic-towns.json", False),
    ("nsw", "nsw-place-points.json", True),
    ("qld", "qld-place-points.json", True),
    ("sa", "sa-towns.json", False),
    ("tas", "tas-towns.json", False),
):
    _path = os.path.join(D, _fname)
    if not os.path.isfile(_path):
        # Build copies towns/places into dist when present.
        continue
    for _row in json.load(open(_path, encoding="utf-8")):
        _nm = (_row.get("name") or "").strip()
        _pl = (_row.get("place") or "").strip().lower()
        if not _nm:
            continue
        if _pl in ("city", "town"):
            _title_towns.add(_nm)
        elif _pl:
            _title_localities.add(_nm)
_near_re = re.compile(r", near ([^,]+)(?:, .+)? (VIC|NSW|QLD|SA|TAS)(?: \| CampConditions\.au)?$")
_camp_dirs = []
for _st in ("vic", "nsw", "qld", "sa", "tas"):
    _dir = os.path.join(D, _st, "camp")
    if not os.path.isdir(_dir):
        bad.append(("titles", "missing state", _st))
        continue
    _camp_dirs.append(_st)
    for _slug in os.listdir(_dir):
        _page = os.path.join(_dir, _slug, "index.html")
        if not os.path.isfile(_page):
            continue
        _html = open(_page, encoding="utf-8").read()
        _tm = re.search(r"<title>(.*?)</title>", _html)
        _hm = re.search(r"<h1>(.*?)</h1>", _html)
        if not _tm:
            bad.append((_st + "/camp/" + _slug, "no title"))
            continue
        _title = html.unescape(_tm.group(1))
        _h1 = html.unescape(_hm.group(1)) if _hm else ""
        _title_all.append(_title)
        _title_paths.append((_st, _slug, _title, _h1))
        # Titles over 60 characters drop only the brand suffix (SEO quick win).
        if _title.endswith(_TITLE_BRAND) and len(_title) > 60:
            bad.append((_st + "/camp/" + _slug, "title over 60 with brand", _title))
        if not _title.endswith(_TITLE_BRAND):
            if len(_title + _TITLE_BRAND) <= 60:
                bad.append((_st + "/camp/" + _slug, "title brand", _title))
        _abbr = _TITLE_ABBREV[_st]
        if _abbr not in _title:
            bad.append((_st + "/camp/" + _slug, "title state", _title))
        # og/twitter titles should match <title> on camp pages.
        _og = html.unescape(re.search(r'property="og:title" content="([^"]*)"', _html).group(1)) if re.search(r'property="og:title"', _html) else ""
        _tw = html.unescape(re.search(r'name="twitter:title" content="([^"]*)"', _html).group(1)) if re.search(r'name="twitter:title"', _html) else ""
        if _og != _title or _tw != _title:
            bad.append((_st + "/camp/" + _slug, "og title", _og, _tw, _title))
            break
        if _h1 and _h1 not in _title:
            bad.append((_st + "/camp/" + _slug, "title drops name", _h1, _title))
        _near = _near_re.search(_title)
        if _near:
            _place = _near.group(1).strip()
            # A ", near" clause that is already in the H1 is part of the official
            # display name and must stay. Other near-clauses must be a city or town.
            if _place not in _h1:
                if _title_towns and _place not in _title_towns:
                    bad.append((_st + "/camp/" + _slug, "near not a city/town", _place, _title))
                if _place in _title_localities and _place not in _title_towns:
                    bad.append((_st + "/camp/" + _slug, "near locality", _place, _title))
        # Don't add "camping" when the visible name already has Camp / Campground / Camping.
        _core = _title[: -len(_TITLE_BRAND)] if _title.endswith(_TITLE_BRAND) else _title
        if _core.endswith(" camping"):
            _head = _core[: -len(" camping")]
            # ", SA camping" / ", TAS camping" — the name is before the last comma+state.
            _name_bit = re.sub(r", (SA|TAS)$", "", _head)
            if _CAMP_WORD_RE.search(_name_bit):
                bad.append((_st + "/camp/" + _slug, "extra camping", _title))
for _off in ("act",):
    if os.path.isdir(os.path.join(D, _off)):
        bad.append(("titles", "disabled state built", _off))
if len(_title_all) < 1000:
    bad.append(("titles", "too few camp titles", len(_title_all)))
else:
    _over = sum(1 for t in _title_all if len(t) > 65)
    _share = 1 - (_over / len(_title_all))
    if _share < 0.70:
        bad.append(("titles", "length share", round(_share, 3), "over 65", _over, "of", len(_title_all)))
    # Official names are never clipped, so a handful of titles may exceed 120.
    # Fail only if a title is implausibly long (runaway interpolation).
    _too_long = [t for t in _title_all if len(t) > 300]
    if _too_long:
        bad.append(("titles", "over 300", len(_too_long), _too_long[0], len(_too_long[0])))
    _dups = [t for t, n in __import__("collections").Counter(_title_all).items() if n > 1]
    if _dups:
        bad.append(("titles", "duplicates", len(_dups), _dups[:5]))


# Fact-only summaries live in the existing lead/About slot, never above the fold,
# and only on VIC/NSW/QLD pages with no real description.
_SUMMARY_EXPECTED = (650, 1300)
_summary_pages = []
_summary_bad_state = []
_summary_with_prose = []
_summary_above = []
_summary_banned = []
_summary_re = re.compile(r'<p class="fact-summary">(.*?)</p>', re.S)
for _st in ("vic", "nsw", "qld", "sa", "tas"):
    _dir = os.path.join(D, _st, "camp")
    if not os.path.isdir(_dir):
        continue
    for _slug in os.listdir(_dir):
        _page = os.path.join(_dir, _slug, "index.html")
        if not os.path.isfile(_page):
            continue
        _html = open(_page, encoding="utf-8").read()
        _found = _summary_re.findall(_html)
        if not _found:
            continue
        if _st in ("sa", "tas"):
            _summary_bad_state.append(_st + "/camp/" + _slug)
        _plain = html.unescape(re.sub(r"<[^>]+>", " ", _found[0]))
        if re.search(r"\b(No Rating| km\b|kilometre|kilometer)\b", _plain, re.I):
            _summary_banned.append((_st + "/camp/" + _slug, _plain))
        _hm = re.search(r"<h1>(.*?)</h1>", _html)
        _h1_text = html.unescape(_hm.group(1)).strip() if _hm else ""
        _h1_name = re.sub(r",\s*near\s+.*$", "", _h1_text).strip() if _h1_text else ""
        if _h1_name and _h1_name not in _plain:
            bad.append((_st + "/camp/" + _slug, "summary drops name", _h1_name, _plain))
        _type_m = re.search(r"<p>Type: (.*?)</p>", _html)
        _type = html.unescape(_type_m.group(1)).strip() if _type_m else ""
        _fee_lab = ""
        for _fm in re.finditer(r"<p><strong>([^<]*)</strong></p>", _html):
            _lab = html.unescape(_fm.group(1)).strip()
            if _lab.lower() in ("free", "donation") or _lab.lower().startswith("paid"):
                _fee_lab = _lab
                break
        _is_don = _type == "Donation" or _fee_lab == "Donation"
        if _is_don and ("donation camping area" not in _plain.lower() or "free camping area" in _plain.lower()):
            bad.append((_st + "/camp/" + _slug, "summary fee", _type, _fee_lab, _plain))
        if (not _is_don) and _fee_lab.lower().startswith("paid") and "free camping area" in _plain.lower():
            bad.append((_st + "/camp/" + _slug, "summary fee", _type, _fee_lab, _plain))
        _about = re.search(r"<h2>About</h2>\s*<p>(.*?)</p>", _html, re.S)
        if _about and "fact-summary" not in _about.group(0):
            _about_text = html.unescape(re.sub(r"<[^>]+>", "", _about.group(1))).strip()
            if _about_text:
                _summary_with_prose.append(_st + "/camp/" + _slug)
        _h1_pos = _html.find("<h1>")
        _map = _html.find('id="camp-map"')
        if _map < 0:
            _map = _html.find("Directions in Google Maps")
        _pos = _html.find('<p class="fact-summary">')
        if _h1_pos >= 0 and _pos >= 0 and _pos < _h1_pos:
            _summary_above.append(_st + "/camp/" + _slug)
        elif _map >= 0 and _pos >= 0 and _pos < _map:
            _summary_above.append(_st + "/camp/" + _slug)
        _summary_pages.append((_st, _slug, _plain))
# NPWS/QPWS pages say Source: NPWS / QPWS or official layer — they must not get a summary.
for _st, _slug, _plain in _summary_pages:
    _html = open(os.path.join(D, _st, "camp", _slug, "index.html"), encoding="utf-8").read()
    if "Source: NPWS Visitor Area layer" in _html or "QSpatial tourist points layer" in _html or "Source: NPWS" in _html:
        # QPWS official pages include QSpatial; skip flagging if it's only in a footer of an OSM page? OSM uses osm_source_line.
        if "Visitor Area layer (camping areas)" in _html or "QSpatial tourist points layer" in _html:
            bad.append((_st + "/camp/" + _slug, "summary on official npws/qpws page"))
            break
if _summary_bad_state:
    bad.append(("summaries", "sa/tas", _summary_bad_state[:5]))
if _summary_banned:
    bad.append(("summaries", "invented", _summary_banned[:3]))
if _summary_with_prose:
    bad.append(("summaries", "on page with about", _summary_with_prose[:5]))
if _summary_above:
    bad.append(("summaries", "above the fold", _summary_above[:5]))
if not (_SUMMARY_EXPECTED[0] <= len(_summary_pages) <= _SUMMARY_EXPECTED[1]):
    bad.append(("summaries", "count", len(_summary_pages), "expected", _SUMMARY_EXPECTED[0], "to", _SUMMARY_EXPECTED[1]))
else:
    print(f"Fact summaries: {len(_summary_pages)}")


# SA manual closures (data/sa/sa-closures.csv): each active row shows on the camp page, the list row and the status feed.
sys.path.insert(0, os.path.join(root, "scripts"))
import sa_closures as _sac
for _row in _sac.active_rows(_sac.load_rows()):
  _hits = [c for c in feed["camps"] if c.get("name") == _row["camp_name"] and "/sa/camp/" in str(c.get("url"))]
  if len(_hits) != 1:
    bad.append(("sa manual closure", _row["camp_id"], "camp not in status feed"))
    continue
  _c = _hits[0]
  _cl = _c.get("closure") or {}
  if _c.get("status") != "closed" or not _cl.get("manual") or _cl.get("desc") != _sac.wording(_row) or _cl.get("source_url") != _row["source_url"]:
    bad.append(("sa manual closure", _row["camp_id"], "feed record"))
  _page = open(os.path.join(D, "sa", "camp", _c["slug"], "index.html"), encoding="utf-8").read()
  _want = '<strong>Closed until %s</strong> (source: <a href="%s"' % (_row["until_label"], html.escape(_row["source_url"], quote=True))
  if _want not in _page or "checked %s)" % _sac.shown_day(_row["checked"]) not in _page:
    bad.append(("sa manual closure", _row["camp_id"], "camp page notice"))
  # Nearby-camp badges can say "No current notice" for other camps, so only this camp's own notice counts.
  _own = _page.split('<h2>Nearby camps</h2>')[0]
  if ">No current notice<" in _own or "No current closure notice applies" in _own:
    bad.append(("sa manual closure", _row["camp_id"], "page still says no current notice"))
  _list = open(os.path.join(D, "sa", _c["region"], "index.html"), encoding="utf-8").read()
  _m = re.search(r'<tr data-slug="%s"[^>]*data-status="closed".*?</tr>' % re.escape(_c["slug"]), _list, re.S)
  if not _m or html.escape(_sac.wording(_row)) not in _m.group(0):
    bad.append(("sa manual closure", _row["camp_id"], "list row"))
  # The camp name on the page and in the list matches the operator's own spelling.
  if _c.get("name") != _row["camp_name"]:
    bad.append(("sa manual closure", _row["camp_id"], "display name"))
  if "<h1>%s" % html.escape(_row["camp_name"]) not in _page:
    bad.append(("sa manual closure", _row["camp_id"], "camp page heading"))
  if "<title>%s," % html.escape(_row["camp_name"]) not in _page and "<title>%s " % html.escape(_row["camp_name"]) not in _page:
    bad.append(("sa manual closure", _row["camp_id"], "camp page title"))
  if html.escape(_row["camp_name"]) not in _m.group(0):
    bad.append(("sa manual closure", _row["camp_id"], "list name"))
  if re.fullmatch(r"\d{4}-\d{2}-\d{2}", _row["closed_until"]):
    _end = _row["ends"]
    _reopen = "Reopens %s %d %s" % (_end.strftime("%A"), _end.day, _end.strftime("%B %Y"))
    if _cl.get("reopen") != _end.isoformat():
      bad.append(("sa manual closure", _row["camp_id"], "feed reopening date"))
    _weekend = open(os.path.join(D, "closures-this-weekend", "index.html"), encoding="utf-8").read()
    _items = [li for li in re.findall(r"<li>.*?</li>", _weekend, re.S) if '<a href="/sa/camp/%s/"' % _c["slug"] in li]
    if len(_items) != 1 or _reopen not in _items[0] or "No reopening date recorded" in _items[0]:
      bad.append(("sa manual closure", _row["camp_id"], "weekend reopening date"))
# Council rescan 2027-Q1: new camps with an approximate location must say so.
_approx_note = "Approximate location — check with the council for the exact spot"
_approx_expected = {
    "qld/garden-island-campground",
    "qld/hervey-bay-information-centre-rv-stop",
    "nsw/lake-brewster-weir-campground",
    "qld/connolly-dam-camping-ground",
    "sa/tom-bott-campground",
    "sa/duncan-park-farrell-flat",
    "tas/deloraine-rv-park",
    "tas/queenstown-recreation-ground",
}
_approx_seen = set()
for _ac in feed["camps"]:
    _am = re.search(r"campconditions\.au/([a-z]+)/camp/([^/]+)/", _ac.get("url") or "")
    if not _am:
        continue
    _akey = _am.group(1) + "/" + _am.group(2)
    _apath = os.path.join(D, _am.group(1), "camp", _am.group(2), "index.html")
    if not os.path.isfile(_apath):
        continue
    with open(_apath, encoding="utf-8") as _ah:
        _ahtml = html.unescape(_ah.read())
    if _akey in _approx_expected:
        _approx_seen.add(_akey)
        if _approx_note not in _ahtml:
            bad.append((_akey, "approximate location note missing"))
        if (">Directions in Google Maps (approximate location)</a>" not in _ahtml
                or 'aria-label="Approximate map of ' not in _ahtml
                or "Approximate location: " not in _ahtml):
            bad.append((_akey, "approximate map or directions not marked"))
    elif _approx_note in _ahtml or "(approximate location)</a>" in _ahtml:
        bad.append((_akey, "approximate location note on an unflagged camp"))
    if _akey == "qld/bigriggen-park-rathdowney":
        bad.append((_akey, "commercial park should not be published"))
for _akey in sorted(_approx_expected - _approx_seen):
    bad.append((_akey, "approximate location camp missing"))

_rescan_added = {"vic": 0, "nsw": 0, "qld": 0, "sa": 0, "tas": 0}
for _rst, _rfile in (("vic", "manual-corrections.json"), ("nsw", "manual-corrections-nsw.json"), ("qld", "manual-corrections-qld.json")):
    with open(os.path.join(root, "data", _rfile), encoding="utf-8") as _rh:
        for _rk, _rv in json.load(_rh).items():
            if isinstance(_rv, dict) and str(_rv.get("source_note") or "").startswith("Council rescan 2027-Q1 new camp"):
                _rescan_added[_rst] += 1
import csv as _rcsv
with open(os.path.join(root, "data", "act-sa", "inventory", "council", "batch8.csv"), encoding="utf-8", newline="") as _rh:
    _rescan_added["sa"] = sum(1 for _r in _rcsv.DictReader(_rh) if _r.get("decision") == "eligible")
with open(os.path.join(root, "data", "tas", "tas-inventory.v6.csv"), encoding="utf-8", newline="") as _rh:
    _rescan_added["tas"] = sum(1 for _r in _rcsv.DictReader(_rh)
                               if _r.get("decision") == "eligible" and _r.get("reason", "").startswith("Council rescan 2027-Q1: confirmed"))
if _rescan_added != {"vic": 3, "nsw": 6, "qld": 18, "sa": 7, "tas": 19}:
    bad.append(("council rescan 2027-Q1", "added camps", _rescan_added))

# Quarantine threshold (scripts/quarantine.py), applied to the camps the build quarantined
# and, separately, to the camps with a per-camp test problem (about 20 standing warnings are
# normal, so the two are not added together). More than 25 camps, or more than 5% of one
# state's camps (at least 3), points to a broken source or template and blocks the deploy.
import quarantine as _qmod
_state_of = {}
_state_totals = {}
for _c in feed["camps"]:
  _m = re.search(r"campconditions\.au/([a-z]+)/", _c.get("url") or "")
  _st = _m.group(1) if _m else ""
  _state_totals[_st] = _state_totals.get(_st, 0) + 1
  for _k in (_c.get("slug"), _c.get("name")):
    if _k: _state_of.setdefault(_k, _st)
_camp_keys = set(_state_of)
_camp_bad = [b for b in bad if isinstance(b, tuple) and b and isinstance(b[0], str) and b[0] in _camp_keys]
_blocked = _qmod.blocking(_quarantine, _state_totals)
_blocked += ["per-camp test problems: " + _r for _r in
             _qmod.blocking([{"state": _state_of.get(b[0], ""), "slug": b[0]} for b in _camp_bad], _state_totals)]
if len(feed["camps"]) < 1000:
  bad.append(("status.json", f"only {len(feed['camps'])} camps"))
elif _blocked:
  bad.extend(("quarantine", _r) for _r in _blocked)
elif _camp_bad:
  bad = [b for b in bad if b not in _camp_bad]
  warnings.extend(("camp",) + tuple(b) for b in _camp_bad)
for _q in _quarantine:
  warnings.append(("quarantine", _q.get("state"), _q.get("id"), _q.get("name"), _q.get("status"), _q.get("reason")))
_qmod.write_summary(_qmod.summary_markdown(_quarantine, _camp_bad, _blocked))
# A5/A7/A10: sitemap index, state hub A to Z lists, duplicate region canonicals, repeated camp word.
_idx = open(os.path.join(D, "sitemap.xml"), encoding="utf-8").read()
if "<sitemapindex" not in _idx: bad.append(("sitemap.xml", "not a sitemap index"))
_children = re.findall(r"<loc>https://campconditions.au/(sitemap-[a-z]+\.xml)</loc>", _idx)
_child_urls = []
for _child in _children:
    if not os.path.isfile(os.path.join(D, _child)): bad.append((_child, "missing")); continue
    _child_urls += re.findall(r"<loc>https://campconditions.au(.*?)</loc>", open(os.path.join(D, _child), encoding="utf-8").read())
if sorted(_child_urls) != sorted(sm) or len(_child_urls) != len(set(_child_urls)): bad.append(("sitemap index", "child sitemaps do not match the full URL list"))
if "Sitemap: https://campconditions.au/sitemap.xml" not in open(os.path.join(D, "robots.txt"), encoding="utf-8").read(): bad.append(("robots.txt", "sitemap"))
for _st, _region in (("nt", "northern-territory"), ("sa", "south-australia"), ("tas", "tasmania"), ("wa", "western-australia")):
    _hub = os.path.join(D, _st, "index.html")
    if not os.path.isfile(_hub): continue
    _hub_links = set(re.findall(r'href="(/' + _st + r'/camp/[^"]+)"', open(_hub, encoding="utf-8").read()))
    _camps = {"/" + os.path.relpath(os.path.join(D, _st, "camp", _c), D) + "/" for _c in os.listdir(os.path.join(D, _st, "camp"))}
    if not _camps <= _hub_links: bad.append(("/" + _st + "/", "state hub does not link every camp", len(_camps - _hub_links)))
    _rp = os.path.join(D, _st, _region, "index.html")
    if os.path.isfile(_rp) and f'<link rel="canonical" href="https://campconditions.au/{_st}/">' not in open(_rp, encoding="utf-8").read():
        bad.append((f"/{_st}/{_region}/", "duplicate region hub canonical should be the state page"))
_mr = os.path.join(D, "wa", "main-roads-rest-areas", "index.html")
if os.path.isfile(_mr) and '<link rel="canonical" href="https://campconditions.au/wa/main-roads-rest-areas/">' not in open(_mr, encoding="utf-8").read():
    bad.append(("/wa/main-roads-rest-areas/", "canonical changed"))
for _r, _, _fs in os.walk(D):
    for _f in _fs:
        if _f.endswith(".html") and re.search(r"\bcampground campground\b", open(os.path.join(_r, _f), encoding="utf-8").read(), re.I):
            bad.append((os.path.join(_r, _f)[len(D):], "campground campground"))
print(f"{n} pages, {ldn} JSON-LD blocks valid, {len(sm)} sitemap URLs, {len(home_pts)} map points, {len(bad)} broken, {len(warnings)} warnings")
for item in warnings: print("WARN", item)
for item in bad[:20]: print(item)
sys.exit(1 if bad else 0)
