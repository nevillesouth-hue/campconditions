# Weekly digest kit (from the 17 Dec 2026 review)

The Thursday per-state digests are built by the week's scripts in `/workspace/cc/digest-MMDD/` (`base.py`, `build_vnq.py`, `build_sat.py`, `build_wn.py`). Those scripts are copied forward each week, so fixed numbers and one-off wording used to come back. They now import `scripts/digest_kit.py` and must pass `scripts/digest_lint.py` before drafts go to Micky.

Start each week from the latest fixed folder (first: `/workspace/cc/digest-fixes-1217/`), not from an older `digest-MMDD` copy.

```
python3 scripts/digest_lint.py /workspace/cc/digest-MMDD/out --status /workspace/cc/digest-MMDD/status.json --date YYYY-MM-DD
```

| Review item | Kit helper | Lint check |
| --- | --- | --- |
| Counts (WA "0 of 73") | `state_counts(status, state)` | count vs status.json |
| WA road closures in subject and body | `wa_road_items`, `dedupe_road_events` | WA subject vs road list: the subject mentions road closures only when the email lists a closed road (a Main Roads item ending ": closed"), and must mention them when it does; fails otherwise |
| Duplicate Main Roads rows (site and email) | `wa_inventory.dedupe_events` | test_wa / test_digest_kit |
| Three "None" sections, road caveat | `closures_block(..., quiet_line=)` | empty sections (all three), caveat |
| A single empty Newly closed / Reopened / Closed by region section ("None this week.") | `closures_block` leaves out any section with no content | single empty section |
| Same-name camps (The Gums) | `CampIndex.find(name, park=)`, `same_name_audit` | shared-name link without its park |
| Park groups wording | `group_by_park`, `rest_line(state, total, listed_closed, url, link)`: "No closure notice for N of the T ... on our list", N = T minus the closures the email lists | "None closed in: the rest"; old "the other N" rest line; rest line N not equal to T minus the listed closures; rest line total vs status.json |
| News-page links | `safe_link` (base.a wraps it) | news links |
| Camp names, passed end dates | `CampIndex.name(slug)`, `until_text` | spelling vs page, passed "until" |
| Extreme fire danger in subject | `parse_cfa_ratings`, `fire_subject` | Extreme in body but not subject |
| Alert hazard (Palana) | `parse_pws_alerts`, `alert_hazard` | "applies from" only |
| NT warning once, no empty sections | `closures_block(h2, p)` with no quiet line | repeated "not confirmed open" |
| Holidays (NT, QLD and SA part-days) | `holiday_bullet`, `data/digest/holidays-2026-27.json` | holiday in the next 3 weeks missing |
| "None closed in" with long-term closures | `none_closed_regions(all, listed, status, state)` | region with a closure |
| Footer link size | `footer_links_row` (15px, tap padding) | under 14px |

The holiday file covers Christmas and New Year 2026/27 only. Add the next season from each state's official page before December 2027.
