#!/usr/bin/env python3
"""Parks SA freshness warning: rendered HTML and the browser script, fresh and stale."""
import ast
import datetime as dt
from html.parser import HTMLParser
import html
import json
import os
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import parks_sa

TZ = ZoneInfo("Australia/Melbourne")
BUILT = dt.datetime(2027, 1, 2, 13, 38, 25, 146626, tzinfo=TZ)
failures = []


def expect(condition, label):
    if not condition:
        failures.append(label)


class Fragment(HTMLParser):
    def __init__(self, fragment):
        super().__init__()
        self.line = {}
        self.warning = {}
        self.feed(fragment)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if "alerts-updated" in classes:
            self.line = attrs
        if "alerts-stale" in classes:
            self.warning = attrs


with open(os.path.join(ROOT, "scripts", "build.py"), encoding="utf-8") as handle:
    tree = ast.parse(handle.read())
function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "alerts_line")
code = compile(ast.Module(body=[function], type_ignores=[]), "build.py", "exec")


def render(checked, built=BUILT):
    info = parks_sa.stamp({"ok": True, "fetched": checked.isoformat()})
    env = {"ALERTS_UPDATED": {"sa": info}, "ALERTS_STALE_DAYS": 2, "NOW": built,
           "TZ": TZ, "dt": dt, "html": html}
    exec(code, env)
    return env["alerts_line"]("sa")


NODE = r"""
const fs = require('fs');
const vm = require('vm');
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const out = cases.map(c => {
  const p = {getAttribute(name) { return Object.hasOwn(c.line, name) ? c.line[name] : null; }};
  const w = {hidden: Object.hasOwn(c.warning, 'hidden'), previousElementSibling: p};
  const s = {previousElementSibling: w};
  const now = Date.parse(c.now);
  class Clock extends Date {
    constructor(...args) { super(...(args.length ? args : [now])); }
    static now() { return now; }
  }
  vm.runInNewContext(c.script, {Date: Clock, document: {currentScript: s}});
  return w.hidden;
});
process.stdout.write(JSON.stringify(out));
"""

cases = []
labels = []


def add(label, checked, viewed, initially_hidden, finally_hidden):
    fragment = render(checked)
    parsed = Fragment(fragment)
    scripts = re.findall(r"<script>(.*?)<\/script>", fragment, re.S)
    expect(bool(parsed.line) and bool(parsed.warning) and len(scripts) == 1, label + ": rendered warning")
    expect(("hidden" in parsed.warning) == initially_hidden, label + ": initial visibility")
    cases.append({"line": parsed.line, "warning": parsed.warning,
                  "script": scripts[0] if scripts else "", "now": viewed.isoformat()})
    labels.append((label, finally_hidden))


hours = lambda n: dt.timedelta(hours=n)
add("fresh", BUILT, BUILT, True, True)
add("fresh after one day", BUILT, BUILT + hours(24), True, True)
add("exactly two days", BUILT, BUILT + hours(48), True, True)
add("stale in browser after two days", BUILT, BUILT + hours(48) + dt.timedelta(seconds=1), True, False)
add("stale in browser after three days", BUILT, BUILT + hours(72), True, False)
add("stale when built", BUILT - hours(72), BUILT, False, False)

for tz in ("Australia/Melbourne", "Australia/Adelaide", "UTC", "America/Los_Angeles"):
    run = subprocess.run(["node", "-e", NODE], input=json.dumps(cases), text=True,
                         capture_output=True, env=dict(os.environ, TZ=tz))
    if run.returncode:
        failures.append(tz + ": " + run.stderr)
        continue
    result = json.loads(run.stdout)
    expect(len(result) == len(labels), tz + ": result count")
    for (label, want), hidden in zip(labels, result):
        expect(hidden == want, tz + ": " + label + ": browser visibility")

if failures:
    print("FAIL test_parks_sa_warning:")
    for failure in failures:
        print("  -", failure)
    sys.exit(1)
print("OK test_parks_sa_warning: fresh and stale checks in four time zones")
