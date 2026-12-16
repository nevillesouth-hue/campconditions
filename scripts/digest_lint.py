#!/usr/bin/env python3
"""Pre-send check for the Thursday digest drafts.

    python3 scripts/digest_lint.py OUT_DIR --status status.json --date 2026-12-17

OUT_DIR holds {state}-{date}.html and .txt plus any *-meta.json files with subjects.
Exits 1 and lists the problems when any check fails. Read-only: nothing is sent.
Each check is a problem from a past review, so a failing draft repeats a known mistake.
"""
import argparse, datetime as dt, difflib, glob, html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import digest_kit as K

STATES = ("vic", "nsw", "qld", "sa", "tas", "wa", "nt")
NOT_OPEN = re.compile(r"(?:isn[’']t|is not|not)\s+(?:confirmed open|the same as open)", re.I)


def sections(txt):
    """{HEADING: body} from the plain-text draft (headings are upper-case lines)."""
    out, cur = {}, None
    for line in txt.splitlines():
        if re.fullmatch(r"[A-Z0-9 ’'&?,.-]{4,}", line.strip()) and line.strip() == line.strip().upper():
            cur = line.strip(); out[cur] = []
        elif cur:
            out[cur].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def check_state(state, html_doc, txt, status, subject, date, holidays):
    probs = []
    add = probs.append
    friday = date + dt.timedelta(days=(4 - date.weekday()) % 7 or 7) if date.weekday() != 4 else date
    # 13 footer links
    for m in re.finditer(r'<a [^>]*style="([^"]*)"[^>]*>(Privacy|Unsubscribe from this digest)</a>', html_doc):
        size = re.search(r"font-size:(\d+)px", m.group(1))
        if not size or int(size.group(1)) < 14 or "padding" not in m.group(1):
            add(f"footer link '{m.group(2)}' is under 14px or has no tap padding")
    sec = sections(txt)
    # 4 / 11 empty sections
    # an empty section is one whose body is only "None this week." / "None." / "None confirmed this week."
    empty_body = re.compile(r"None(?: confirmed)?(?: this week)?\.?", re.I)
    nones = [h for h in ("NEWLY CLOSED", "REOPENED", "CLOSED BY REGION") if h in sec and empty_body.fullmatch(sec[h].strip())]
    present = [h for h in ("NEWLY CLOSED", "REOPENED", "CLOSED BY REGION") if h in sec]
    loose = [h for h in ("NEWLY CLOSED", "REOPENED", "CLOSED BY REGION") if h in sec and sec[h].startswith("None")]
    if len(loose) == 3 or (len(loose) >= 2 and "CLOSED BY REGION" not in sec and "NEWLY CLOSED" in sec):
        add("empty Newly closed / Reopened / Closed by region sections: use one quiet-week line")
    elif nones:
        for h in nones:
            add(f"empty '{h.title()}' section ('{sec[h].strip()}'): leave that section out")
    if "If no road closure is listed here" in txt:
        add("'If no road closure is listed here' caveat without a road list")
    if re.search(r"None (confirmed )?closed in: (the rest|Northern Territory|Western Australia)", txt):
        add("clumsy 'None closed in:' line for the whole state")
    # 11 repeated warning
    if len(NOT_OPEN.findall(txt)) > 1:
        add("'not confirmed open' warning appears %d times (say it once)" % len(NOT_OPEN.findall(txt)))
    # 7 news links
    for url in sorted(set(re.findall(r'href="([^"]+)"', html_doc))):
        try:
            K.safe_link(html.unescape(url))
        except ValueError as exc:
            add(str(exc))
    # 1 counts
    counts = K.state_counts(status, state)
    for m in re.finditer(r"(?:out of|\(0 of|We list|of the) (\d+)\b", txt):
        n = int(m.group(1))
        if n != counts["total"] and n > 20:
            add(f"count {n} does not match status.json ({counts['total']} {state.upper()} places)")
    # 8 camp link names match the camp page
    idx = K.CampIndex(status, state, official=[])
    shared_index = K.CampIndex(status, state) if state == "sa" else None
    for url, text in re.findall(r'<a href="https://campconditions\.au/%s/camp/([^/"]+)/"[^>]*>(.*?)</a>' % state, html_doc):
        camp = idx.by_slug.get(url)
        if not camp:
            add(f"camp link to missing page {url}")
            continue
        shown = K.norm_name(re.sub(r"<[^>]+>", "", html.unescape(text)))
        page_name = K.norm_name(re.sub(r"\s-\s.*$|\([^)]*\)", "", camp["name"]))
        if shown != page_name and not set(shown.split()) <= set(K.norm_name(camp["name"]).split()) \
                and difflib.SequenceMatcher(None, shown, page_name).ratio() >= 0.8:
            add(f"link text '{html.unescape(text)}' is spelt differently from the camp page '{camp['name']}'")
        if shared_index and shared_index.is_shared(text):
            park = shared_index.park_of(camp)
            line = next((l for l in txt.splitlines() if f"/camp/{url}/" in l), "")
            if not park or K.norm_park(park) not in K.norm_park(line):
                add(f"'{html.unescape(text)}' is a shared name; the link goes to the one in {park or 'an unknown park'}, which this line doesn't name")
    # 8 passed until dates
    for m in re.finditer(r"until (?:about )?((?:early|mid|late)-[A-Z][a-z]+|(?:[A-Z][a-z]+day )?\d{1,2} [A-Z][a-z]+(?: \d{4})?)", txt):
        when = K.parse_until(m.group(1), date.year)
        if when and when < date:
            add(f"stated end '{m.group(0)}' has passed; say it's still closed with no new date")
    # 9
    if re.search(r"\d{4}, listed below\.|, listed below\.", txt):
        add("dangling ', listed below.'")
    if subject is not None and re.search(r"(Fire[^:\n]*:[^\n]*(?<!no )\b(Extreme|Catastrophic)\b(?! ratings)|\b(Extreme|Catastrophic) fire danger)", txt) \
            and not re.search(r"(Extreme|Catastrophic) fire danger", subject):
        add(f"Extreme fire danger is forecast but not in the subject: {subject}")
    # 10 alert without hazard
    for line in txt.splitlines():
        if re.search(r":\s*applies from [^.]*\.\s*$", line, re.I):
            add(f"park alert gives no hazard: {line.strip()[:90]}")
    # 12 holidays in the next three weeks
    st = holidays["states"].get(state)
    if st and ("COMING UP" in sec):
        horizon = (date + dt.timedelta(days=21)).isoformat()
        for h in st["holidays"]:
            if date.isoformat() < h["date"] <= horizon:
                d = dt.date.fromisoformat(h["date"])
                day = d.strftime("%A ") + str(d.day) + d.strftime(" %B")
                if day not in txt and (d.strftime("%A ") + str(d.day)) not in txt:
                    add(f"holiday missing from Coming up: {h['name']} {day}")
    # (a) regions in 'None closed in' must have no listed closure
    m = re.search(r"None closed in: ([^.\n]+)\.", txt)
    if m:
        named = [r.strip() for r in re.split(r",| and ", m.group(1).replace("&amp;", "&")) if r.strip()]
        region_lines = set(l.strip() for l in sec.get("CLOSED BY REGION", "").splitlines())
        for r in named:
            if r in region_lines:
                add(f"region '{r}' is in 'None closed in' but has a listed closure")
        listed_regions = {c.get("region") for c in K.state_camps(status, state) if c.get("status") == "closed"}
        for r in named:
            slug = re.sub(r"[^a-z0-9]+", "-", r.lower()).strip("-")
            if any(slug and (slug == (lr or "") or (lr or "").startswith(slug + "-")) for lr in listed_regions):
                add(f"region '{r}' has closed camps on the site")
    # rest line: "No closure notice for N of the T ..." N must be T minus the closures the email lists
    for m in re.finditer(r"No closure notice for (?:the other )?(\d+)\b([^\n]*)", txt):
        if not m.group(2).lstrip().startswith("of the"):
            add(f"rest line says 'the other {m.group(1)}', which reads as other than the closures listed above; "
                f"use 'N of the T ... on our list' with N based on the closures the email lists")
            continue
        n = int(m.group(1))
        t = re.match(r"of the (\d+)\b", m.group(2).lstrip())
        total = int(t.group(1)) if t else None
        if total is not None and total != counts["total"]:
            add(f"rest line total {total} does not match status.json ({counts['total']} {state.upper()} places)")
        listed = listed_closures(txt)
        if listed is not None and total is not None and n != total - listed:
            add(f"rest line says {n} of the {total}, but the email lists {listed} closure(s), so it should be {total - listed}")
    # WA subject vs road list: mention road closures only when the email lists a road closure
    if state == "wa" and subject is not None:
        says = bool(WA_SUBJECT_ROADS.search(subject))
        lists = wa_lists_road_closure(txt, sec)
        if says and not lists:
            add(f"WA subject mentions road closures but the email lists none: {subject}")
        if lists and not says:
            add(f"WA email lists a road closure but the subject doesn't mention it: {subject}")
    return probs


WA_SUBJECT_ROADS = re.compile(r"\broads?\s+(?:is\s+|are\s+)?clos(?:ed|ures?)\b|\bclos(?:ed|ures?)\s+(?:of\s+)?roads?\b", re.I)


def listed_closures(txt):
    """Closures the email lists: the glance line ('N confirmed [camp] closure(s)'), else '(N)' after 'Confirmed closures'."""
    m = re.search(r"Closures:\s*(\d+)\s+confirmed\s+(?:camp\s+)?closures?\b", txt)
    if m:
        return int(m.group(1))
    m = re.search(r"Confirmed closures in place this weekend \((\d+)\)", txt)
    return int(m.group(1)) if m else None


def wa_lists_road_closure(txt, sec):
    """True when the email lists at least one closed road (Main Roads section item ending ': closed.')."""
    body = sec.get("MAIN ROADS CLOSURES AND RESTRICTIONS", "")
    if any(re.search(r":\s*closed\b", l) for l in body.splitlines() if l.strip().startswith("-")):
        return True
    m = re.search(r"Main Roads lists (\d+) roads? closed", txt)
    return bool(m and int(m.group(1)) > 0)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--status", required=True)
    ap.add_argument("--date", required=True)
    args = ap.parse_args(argv)
    date = dt.date.fromisoformat(args.date)
    status = K.load_status(args.status)
    holidays = K.load_holidays()
    subjects = {}
    for meta in glob.glob(os.path.join(args.out, "*meta.json")):
        for k, v in json.load(open(meta, encoding="utf-8")).items():
            if isinstance(v, dict) and v.get("subject"):
                subjects[k] = v["subject"]
    total = 0
    for state in STATES:
        base = os.path.join(args.out, f"{state}-{args.date}")
        if not os.path.exists(base + ".html"):
            continue
        doc = open(base + ".html", encoding="utf-8").read()
        txt = open(base + ".txt", encoding="utf-8").read()
        probs = check_state(state, doc, txt, status, subjects.get(state), date, holidays)
        total += len(probs)
        print(f"{state}: {'ok' if not probs else str(len(probs)) + ' problem(s)'}")
        for p in probs:
            print("  -", p)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
