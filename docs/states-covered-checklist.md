# States-covered checklist

Every place that lists the states CampConditions.au covers. When a state goes live (NT and WA did, ACT may), each of these places has to name it. Miss one and a page, a picture or an email quietly says "Victoria, New South Wales and Queensland" long after the site covers seven states.

## How it works

- **Live states** are never typed into this checklist. They come from `scripts/states.py` (`enabled()`: `config/states/*.json` with `enabled` true and its release gates passing). Sign-up places use `signup_states()`. ACT is off today and is not checked. If ACT is ever enabled the test starts requiring it everywhere, with no edit to the test.
- **The list of places** is `data/states-covered-places.json`. One entry per place: where it lives (`file`), how to find the list inside it (`pattern`), and how a state is recognised there (`match`: full name, abbreviation, slug, link, sitemap URL, form tick box).
- **The test** is `scripts/test_states_covered.py`. `scripts/test.py` runs it after the build, so a stale place fails CI before deploy. It reads the built pages in `dist/`, the source files, and the PDFs (with `pdftotext`, skipped with a note if it is not installed). It can be run alone: `python3 scripts/test_states_covered.py`.
- **Known gaps** are listed in `KNOWN_GAPS` at the top of the test. They are places that were already missing a state when this checklist was added. They keep CI green and are reported so each fix can be approved as its own copy change. Delete a line when its gap is fixed. A line for a gap that is already fixed only prints a note, so a copy fix never blocks a deploy.
- The test also checks itself: it adds a pretend live state and requires every automatic place to notice it is missing.

## When a state goes live (or a place is added)

1. Enable the state in `config/states/<slug>.json` the normal way. Most places below update on their own, because `build.py` builds them from the enabled states.
2. Run `python3 scripts/test.py` after a build. Every place that still lacks the state is listed by id.
3. Fix each place. Places marked "hand-written" in the table are not generated and need a copy or code edit (with Nev's approval where the wording is disclaimer, legal, sender or pricing text).
4. Do the manual checks at the bottom. The test cannot read pictures or outside systems.
5. New place that names the states? Add it to `data/states-covered-places.json` and to the table below (the test fails if an id is missing from this file).

To look for places the list does not know about:

```
grep -rIlE "New South Wales" --exclude-dir=data --exclude-dir=dist --exclude-dir=.git . | sort
grep -rIlE "VIC, NSW|VIC and NSW" --exclude-dir=data --exclude-dir=dist --exclude-dir=.git .
```

and in a fresh build: `grep -rlE "Victoria, New South Wales" dist | grep -v "/camp/"`.

## Places checked by the test


### Built pages (read from dist/)

| Id | Place | File | How to check by hand |
|---|---|---|---|
| `nav-state-menu` | State menu in the top nav (home, 404, About, Trip Check, privacy, fire season) | `index.html (+5 more)` | Open the home page, click All in the nav. Every live state is listed. Built from config/states by build.py. |
| `home-signup-checkboxes` | State tick boxes on the home page digest form | `index.html` | Home page, Free digest form: one tick box per state that has signup open (states.signup_states()). |
| `home-browse-by-state` | Browse by state list on the home page | `index.html` | Home page, Browse by state: one line per live state. |
| `home-meta-description` | Home page meta description (also og and twitter) | `index.html` | View source of the home page and search for 'Closures and camp conditions for'. |
| `home-jsonld-descriptions` | Home page JSON-LD descriptions (WebSite and dataset) | `index.html` | View source of the home page and search for 'ld+json'. Both descriptions list every live state. |
| `home-map-aria-label` | Home page map label (screen readers) | `index.html` | View source of the home page, search for 'Map of'. |
| `map-state-name-tables` | State name tables inside every map script (popup state label) | `map-home.js (+7 more)` | Open the map on any state page and click a camp from another state on the home map. The popup names the state. Source: scripts/build.py (stateName). |
| `home-og-image-file` | Social preview (og:image) file name must list every live state | `index.html` | View source of the home page, find og:image. The file name is og-image-<slugs>.png. Also do the manual image check below. |
| `home-og-image-alt` | Social preview alt text lists every live state | `index.html` | View source of the home page, find og:image:alt. |
| `about-lead-meta` | About page title, meta description, og and twitter text | `about/index.html` | View source of /about/ and search for 'free digest of campground conditions'. |
| `about-lead-h1` | About page heading sentence (visible) | `about/index.html` | Open /about/. The heading sentence lists every live state. |
| `about-data-sections` | About page source sections and JSON-LD description | `about/index.html` | View source of /about/ and search for 'Machine-readable campground status'. |
| `about-the-data-meta` | About the data meta description (also og and twitter) | `about-the-data/index.html` | View source of /about-the-data/. |
| `about-the-data-intro` | About the data intro sentence | `about-the-data/index.html` | Open /about-the-data/. The first paragraph lists every live state. |
| `about-the-data-table` | About the data coverage table (one row per state) | `about-the-data/index.html` | Open /about-the-data/. The coverage table has a row for every live state. |
| `about-the-data-source-sections` | About the data per-state source sections | `about-the-data/index.html` | Open /about-the-data/. Each live state has its own source section (anchor id is the state slug). |
| `about-the-data-jsonld-coverage` | About the data JSON-LD dataset coverage and description | `about-the-data/index.html` | View source of /about-the-data/ and search for 'status and closures for'. |
| `faq-what-is-it` | FAQ answer: what is CampConditions.au | `faq/index.html` | Open /faq/, first question. |
| `faq-sources` | FAQ answer: where does the information come from (a Name: line per state) | `faq/index.html` | Open /faq/, 'Where does the information come from?'. Each live state has a line. |
| `faq-warnings` | FAQ answer: which official warning source to check in each state | `faq/index.html` | Open /faq/, 'Does CampConditions.au show bushfire, flood or other emergency warnings?'. |
| `privacy-who` | Privacy page: who we are and which digests we publish | `privacy/index.html` | Open /privacy/, first section. Wording changes here need Nev's approval (privacy). |
| `closures-weekend-description` | Closures this weekend meta/og/twitter description | `closures-this-weekend/index.html` | View source of /closures-this-weekend/. |
| `trip-check-coverage` | Trip Check waitlist: states it would cover | `trip-check/index.html` | Open /trip-check/. The coverage sentence lists every live state. |
| `trip-check-checkboxes` | Trip Check waitlist state tick boxes | `trip-check/index.html` | Open /trip-check/. One tick box per live state. Source: scripts/build.py and TRIP_STATES in functions/_lib/trip-check.js. |
| `summer-header` | Summer Camp Check Kit page: state line under the title | `summer/index.html` | Open /summer/. The line under the title lists every live state. |
| `summer-email-line` | Summer Camp Check Kit page: which states the Thursday email covers | `summer/index.html` | Open /summer/, bottom box. build.py rewrites this line from the enabled states. |
| `summer-campcheck-abbrevs` | Summer Camp Check Kit page: 'across VIC, NSW...' line | `summer/index.html` | Open /summer/, bottom box. Static text in assets/summer/index.html. |
| `fire-season-meta-description` | Fire season page meta description | `fire-season/index.html` | View source of /fire-season/. Source: fire_season_page() in scripts/build.py. |
| `fire-season-intro` | Fire season page intro sentence | `fire-season/index.html` | Open /fire-season/, first paragraph. |
| `fire-season-state-sections` | Fire season page per-state sections (h3 headings) | `fire-season/index.html` | Open /fire-season/, 'Total Fire Bans and camping'. One heading per live state. |
| `llms-intro` | llms.txt intro line | `llms.txt` | Open /llms.txt. |
| `llms-key-pages` | llms.txt key pages list (one link per state) | `llms.txt` | Open /llms.txt, Key pages. |
| `status-json-region` | status.json region field | `status.json` | Open /status.json, field region. |
| `sitemap-state-hubs` | Sitemap: a /<state>/ hub URL for every live state | `sitemap.xml` | Open /sitemap.xml and search for each state hub, for example https://campconditions.au/wa/. |
| `state-hub-pages-exist` | Every live state has a built hub page | `{slug}/index.html` | Open /<slug>/ for each live state. It must return 200 and not be empty. |

### Source files (read from the repo)

| Id | Place | File | How to check by hand |
|---|---|---|---|
| `signup-slugs-states-py` | SIGNUP_SLUGS: states that can be offered on the digest form | `scripts/states.py` | scripts/states.py SIGNUP_SLUGS includes every state that is live. |
| `token-state-order` | STATE_ORDER in the signup/confirm token code | `functions/_lib/token.js` | functions/_lib/token.js STATE_ORDER lists every live state slug. |
| `token-state-labels` | STATE_LABELS (names used in the confirmation email and confirm page) | `functions/_lib/token.js` | functions/_lib/token.js STATE_LABELS has a name for every live state. |
| `token-topic-env` | TOPIC_ENV: Resend topic id variable per state (token.js) | `functions/_lib/token.js` | functions/_lib/token.js TOPIC_ENV has a RESEND_TOPIC_<STATE>_ID name for every live state. The Resend topics and Cloudflare variables themselves are set outside the repo (manual item below). |
| `broadcast-topic-env` | TOPIC_ENV in the digest broadcast planner | `scripts/broadcast_plan.py` | scripts/broadcast_plan.py TOPIC_ENV has every live state. |
| `subscribe-pick-state-message` | Sign-up error text that tells people which states to choose | `functions/api/subscribe.js` | functions/api/subscribe.js basePickStateMessage and pickStateMessage name every live state in their longest message. |
| `trip-check-states` | TRIP_STATES in the Trip Check waitlist code | `functions/_lib/trip-check.js` | functions/_lib/trip-check.js TRIP_STATES lists every live state. |
| `confirm-page-summer-line` | Confirm page link to the Summer Camp Check Kit (lists state abbreviations) | `functions/api/confirm.js` | functions/api/confirm.js, search for 'official links for'. Shown after someone confirms their email. |
| `build-state-name-dict` | State name dictionary used for map points | `scripts/build.py` | scripts/build.py, search for 'pt["stateName"]'. |
| `state-config-files` | State config file exists and carries the fields every page needs | `config/states/{slug}.json` | config/states/<slug>.json has name, abbrev, adjective, credit, safety_html and copy. Digest copy is checked in the state's own test (test_wa.py, test_nt.py and so on). |

### PDFs (text read with pdftotext)

| Id | Place | File | How to check by hand |
|---|---|---|---|
| `summer-kit-pdf-title` | Summer Camp Check Kit PDF: state line on page 1 | `assets/summer-camp-check-kit.pdf` | Open /summer-camp-check-kit.pdf. The state line under the title lists every live state. |
| `summer-kit-pdf-across-line` | Summer Camp Check Kit PDF: 'across VIC, NSW...' line | `assets/summer-camp-check-kit.pdf` | Open the PDF, bottom box. |
| `summer-kit-pdf-email-line` | Summer Camp Check Kit PDF: which states the Thursday email covers | `assets/summer-camp-check-kit.pdf` | Open the PDF, bottom box: '(The email covers ...)'. |
| `summer-kit-pdf-official-sources` | Summer Camp Check Kit PDF: official sources by state (whole document) | `assets/summer-camp-check-kit.pdf` | Open the PDF, section 2. Every live state has a block of official links. |
| `supporter-pack-official-sources` | Supporter Pack PDF: official sources by state (whole document) | `functions/_lib/supporter-pack.bin` | Download the Supporter Pack (or open functions/_lib/supporter-pack.bin as a PDF). Every live state has a block of official links. |

### Manual checks (the test cannot read these)

| Id | Place | File | How to check by hand |
|---|---|---|---|
| `og-image-pixels` | Social preview picture itself (assets/brand/og-image-<slugs>.png) | `assets/brand/` | Open the PNG named by home-og-image-file. The picture must show every live state. Text inside the picture cannot be read by the test. Facebook, X and LinkedIn cache preview cards, so bump the ?v= value in scripts/build.py when the image changes. |
| `pdf-images-and-layout` | PDF look (summer-camp-check-kit.pdf and supporter-pack.bin) | `assets/summer-camp-check-kit.pdf` | Text is checked above. Layout, logos and any state picture or map inside the PDFs need a human look. |
| `resend-topics-and-segments` | Resend topics and segments, one per state (outside the repo) | `Resend dashboard` | Resend: each live state has a topic, and the RESEND_TOPIC_<STATE>_ID variable is set in Cloudflare Pages. Needs Nev's approval to change. |
| `cloudflare-signup-flags` | Cloudflare Pages variables SIGNUP_OPEN_<STATE> (outside the repo) | `Cloudflare Pages` | Cloudflare Pages: SIGNUP_OPEN_<STATE> is on for each state whose digest is live. Needs Nev's approval to change. |
| `social-profiles-and-templates` | Social profile bios and post templates (outside the repo, plus docs/tfb-day-post-template.md) | `docs/tfb-day-post-template.md` | Facebook Page and X bios and pinned posts, YouTube channel description, and docs/tfb-day-post-template.md ({state} list is the states that use the term Total Fire Ban, not the covered list). |
| `search-console-and-sitemaps` | Search Console properties and sitemap submissions (read only) | `Google Search Console` | Sitemap lists every live state hub (checked above). Search Console is read only for us. |
| `osm-refresh-workflow` | Weekly OpenStreetMap refresh covers VIC, NSW and QLD only | `.github/workflows/refresh-osm.yml` | Not a covered-states list. WA, NT, SA and TAS camps come from their own inventories, not this refresh. Revisit only if a new state uses OpenStreetMap camps. |

## Notes

- Pages that are built from `config/states` or from `build.py`'s `_enabled_names()` (home, About, FAQ, About the data, closures this weekend, llms.txt, status.json, privacy) update on their own when a state is enabled. Hand-written or static places need an edit: the Trip Check coverage sentence, `/fire-season/`, the Summer Camp Check Kit (`assets/summer/index.html`, rewritten by `build.py`, plus the PDF), `functions/_lib/token.js`, `functions/_lib/trip-check.js`, `functions/api/subscribe.js`, `functions/api/confirm.js`, `scripts/broadcast_plan.py`, `scripts/states.py` (`SIGNUP_SLUGS`) and the social preview image.
- Changes to the privacy page, disclaimer, legal, sender or pricing wording need Nev's approval.
- Do not edit this list to "make the test pass". Fix the place, or (only for a gap Nev has not approved a fix for) add a commented `KNOWN_GAPS` line.
