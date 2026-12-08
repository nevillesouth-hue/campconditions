"""Unit tests for scripts/quarantine.py. Fixtures only: a throwaway git repo, no network, no build."""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quarantine as q

ALLOWED = {"free", "donation", "showground", "council_park", "council_park_leased", "rest_area"}
valid = lambda v: v in ALLOWED
bad = []


def git(root, *args, date=None):
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    subprocess.run(["git", "-C", root, *args], check=True, capture_output=True, env=env)


def commit(root, rel, doc, message, date):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(doc, handle)
    git(root, "add", rel)
    git(root, "commit", "-q", "-m", message, date=date)


def site(osm_id, name, category):
    row = {"osm_id": osm_id, "name": name, "lat": -36.0, "lon": 141.8}
    if category is not None:
        row["category"] = category
    return row


with tempfile.TemporaryDirectory() as root:
    git(root, "init", "-q")
    rel = "data/osm-camps-vic.json"
    corr = "data/manual-corrections.json"
    good = [site("n1", "Schulzes Beach Camping Area", "free"), site("n2", "Other Camp", "rest_area")]
    commit(root, rel, {"sites": good}, "good", "2026-12-01T09:00:00+11:00")
    commit(root, corr, {"n1": {"needs_review": True}}, "corrections", "2026-12-02T09:00:00+11:00")
    lost = [site("n1", "Schulzes Beach Camping Area", None), site("n2", "Other Camp", "rest_area"),
            site("n9", "Brand New Camp", None)]
    commit(root, rel, {"sites": lost}, "refresh drops a category", "2026-12-08T17:33:00+11:00")

    # 1. One camp loses its category: the last committed value is kept and logged.
    value, entry = q.resolve_field(root, [rel, corr], "vic", lost[0], "category", valid, "2026-12-09")
    if value != "free": bad.append(("carry forward value", value))
    if not entry or entry["status"] != q.PUBLISHED: bad.append(("carry forward status", entry))
    if entry and entry["value_carried_forward"] != "free": bad.append(("carry forward logged value", entry))
    if entry and entry["first_seen"] != "2026-12-08": bad.append(("first seen is the commit that lost it", entry))
    if entry and (entry["id"] != "n1" or entry["state"] != "vic" or entry["field"] != "category"):
        bad.append(("entry fields", entry))
    # ...and one quarantined camp does not block the deploy.
    if q.blocking([entry], {"vic": 1691}): bad.append(("one camp blocks", q.blocking([entry], {"vic": 1691})))

    # A good value passes through untouched and is not logged.
    value, entry2 = q.resolve_field(root, [rel, corr], "vic", lost[1], "category", valid, "2026-12-09")
    if value != "rest_area" or entry2 is not None: bad.append(("good value", value, entry2))

    # An invalid (not just missing) value is also replaced by the last good one, never guessed.
    odd = site("n2", "Other Camp", "caravan_park")
    value, entry3 = q.resolve_field(root, [rel, corr], "vic", odd, "category", valid, "2026-12-09")
    if value != "rest_area" or entry3["status"] != q.PUBLISHED: bad.append(("invalid value", value, entry3))

    # 4. A brand-new camp with no category is pending: not published, logged with today's date.
    value, entry4 = q.resolve_field(root, [rel, corr], "vic", lost[2], "category", valid, "2026-12-09")
    if value is not None: bad.append(("new camp published", value))
    if not entry4 or entry4["status"] != q.PENDING or entry4["value_carried_forward"] is not None:
        bad.append(("new camp entry", entry4))
    if entry4 and entry4["first_seen"] != "2026-12-09": bad.append(("new camp first seen", entry4))

    # The last good value can also come from the corrections file history.
    commit(root, corr, {"n1": {"needs_review": True}, "new:x": {"name": "Extra", "category": "donation"}},
           "corrections with a category", "2026-12-03T09:00:00+11:00")
    commit(root, corr, {"n1": {"needs_review": True}, "new:x": {"name": "Extra"}},
           "corrections lose it", "2026-12-09T07:00:00+11:00")
    got = q.last_good(root, [rel, corr], "new:x", "category", valid)
    if not got or got["value"] != "donation": bad.append(("corrections history", got))

    # No git (or not a repo): nothing is carried forward, the camp is pending.
    with tempfile.TemporaryDirectory() as empty:
        value, entry5 = q.resolve_field(empty, [rel], "vic", lost[0], "category", valid, "2026-12-09")
        if value is not None or entry5["status"] != q.PENDING: bad.append(("no history", value, entry5))

    # Log file and status.json block.
    log_path = os.path.join(root, "out", "quarantine.json")
    doc = q.write_log(log_path, [entry, entry4], "2026-12-09T09:00:00+11:00")
    on_disk = json.load(open(log_path, encoding="utf-8"))
    if on_disk["count"] != 2 or on_disk["published"] != 1 or on_disk["pending"] != 1 or doc != on_disk:
        bad.append(("log file", on_disk))
    block = q.feed_block([entry, entry4])
    if block["count"] != 2 or block["camps"][0]["value_carried_forward"] != "free":
        bad.append(("feed block", block))
    md = q.summary_markdown([entry, entry4])
    if "Schulzes Beach Camping Area" not in md or "Brand New Camp" not in md or "| vic |" not in md:
        bad.append(("summary", md))


def many(n, state="vic"):
    return [{"id": f"n{i}", "state": state, "status": q.PUBLISHED} for i in range(n)]

# 3. Thresholds: 25 camps spread over big states publish; 26 block.
spread = many(9, "vic") + many(8, "nsw") + many(8, "qld")
for row in spread:
    row["id"] = row["state"] + row["id"]
totals = {"vic": 1691, "nsw": 1686, "qld": 1417, "tas": 178, "nt": 97}
if q.blocking(spread, totals): bad.append(("25 camps blocked", q.blocking(spread, totals)))
spread26 = spread + [{"id": "vic-extra", "state": "vic"}]
if not q.blocking(spread26, totals): bad.append(("26 camps not blocked",))
# The same camp logged twice counts once.
if q.blocking(spread + [dict(spread[0])], totals): bad.append(("duplicate counted twice",))

# State share: more than 5% of one state, with at least 3 camps.
if not q.blocking(many(10, "tas"), totals): bad.append(("tas 10 of 178 not blocked",))  # 5.6%
if q.blocking(many(8, "tas"), totals): bad.append(("tas 8 of 178 blocked",))  # 4.5%
if q.blocking(many(2, "small"), {"small": 20}): bad.append(("2 of 20 blocked (under minimum)",))
if not q.blocking(many(3, "small"), {"small": 20}): bad.append(("3 of 20 not blocked",))
if q.blocking(many(3, "vic"), totals): bad.append(("3 of 1691 blocked",))

for item in bad:
    print(item)
print("quarantine checks passed" if not bad else f"quarantine checks failed: {len(bad)}")
sys.exit(1 if bad else 0)
