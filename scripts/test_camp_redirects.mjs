// Recorded camp redirects served by functions/_middleware.js when the static site returns 404.
import { readFileSync, existsSync } from "node:fs";
import { onRequest, campRedirectFor } from "../functions/_middleware.js";
import { CAMP_REDIRECTS } from "../functions/_lib/camp-redirects.js";

const fails = [];
const expect = (cond, label) => { if (!cond) { fails.push(label); console.log(" FAIL", label); } };

const dist = new URL("../dist/", import.meta.url);
const redirects = readFileSync(new URL("_redirects", dist), "utf8").split("\n");
const rules = redirects.map((l) => l.trim().split(/\s+/)).filter((p) => p.length === 3 && p[2] === "301" && !p[0].includes("*"));

// Every mapped source is a recorded 301 to the same camp page, and the target page exists.
for (const [from, to] of Object.entries(CAMP_REDIRECTS)) {
  const rule = rules.find((p) => p[0] === from);
  expect(rule && rule[1] === to, "recorded rule " + from);
  expect(/^\/[a-z]+\/camp\/[^/]+\/$/.test(to), "target is a camp page " + from + " -> " + to);
  expect(existsSync(new URL("." + to + "index.html", dist)), "target exists " + to);
  expect(!existsSync(new URL("." + from.replace(/\/$/, "") + "/index.html", dist)), "source is not a live page " + from);
}

// The recorded redirects that returned 404, plus the two Bing NSW showgrounds with a recorded rename.
const expected = {
  "/nsw/camp/sunnyside-beach-gwydir-river-camps/": "/nsw/camp/sunnyside-beach-river-camping/",
  "/nsw/camp/honeymoon-gwydir-river-camps/": "/nsw/camp/honeymoon-river-camping/",
  "/nsw/camp/turon-gates-campground/": "/nsw/camp/turon-gates/",
  "/qld/camp/carter-creek-camping-area-n8084810873/": "/qld/camp/carter-creek-camping-area/",
  "/nsw/camp/muswellbrook-showground/": "/nsw/camp/muswellbrook-showground-camping/",
  "/nsw/camp/ganmain-showground/": "/nsw/camp/ganmain-showground-camping/",
  "/nsw/camp/dubbo-showground-wingewarra-st/": "/nsw/camp/dubbo-showground/",
  "/nsw/camp/uralla-showground/": "/nsw/camp/uralla-showground-camping/",
  "/nsw/camp/wattle-flat-heritage-lands-northern-section-camping-area/": "/nsw/camp/wattle-flat-heritage-lands-northern-reserve-camping/",
  "/nsw/camp/ungarie-showground/": "/nsw/camp/ungarie-showground-camping/",
  "/nsw/camp/sunnyside-gwydir-river-camps/": "/nsw/camp/sunnyside-river-camping/",
  "/nsw/camp/yarrowyck-crossing/": "/nsw/camp/yarrowyck-crossing-reserve/",
  "/nsw/camp/merriwa-showground/": "/nsw/camp/merriwa-caravan-park/",
  "/nsw/camp/cowra-showgrounds/": "/nsw/camp/cowra-showground-caravan-park/",
  "/nsw/camp/weethalle-showgrounds/": "/nsw/camp/weethalle-showground-camping/",
  "/nsw/camp/cumnock-showground/": "/nsw/camp/cumnock-showgrounds/",
  "/nsw/camp/weethalle-showground-events/": "/nsw/camp/weethalle-showground-camping/",
  "/nsw/camp/stroud-showground-camping-area/": "/nsw/camp/stroud-showground-camping/",
  "/nsw/camp/bendemeer-showground-rest-area/": "/nsw/camp/bendemeer-camping-area/",
};

async function run(path, status, method = "GET") {
  const context = {
    request: new Request("https://campconditions.au" + path, { method }),
    next: async () => new Response(status === 404 ? "missing" : "ok", { status }),
  };
  return onRequest(context);
}

for (const [from, to] of Object.entries(expected)) {
  for (const path of [from, from.replace(/\/$/, "")]) {
    for (const method of ["GET", "HEAD"]) {
      const res = await run(path, 404, method);
      expect(res.status === 301 && res.headers.get("Location") === "https://campconditions.au" + to,
        method + " " + path + " -> " + res.status + " " + res.headers.get("Location"));
    }
  }
}

// Left as 404 on purpose: recorded target is the QLD state hub, or no equivalent camp.
for (const path of ["/qld/camp/cobb-co-caravan-park/", "/nsw/camp/bulli-showground/", "/nsw/camp/newcastle-showground/",
  "/nsw/camp/hawkesbury-showground/", "/nsw/camp/lake-mannus/", "/report/?camp=acacia"]) {
  const res = await run(path, 404);
  expect(res.status === 404, path + " stays 404, got " + res.status);
}
// Never redirect to the homepage or a hub.
for (const to of Object.values(CAMP_REDIRECTS)) expect(to !== "/" && !/^\/[a-z]+\/$/.test(to), "no hub target " + to);
// A live page is never redirected.
const live = await run("/nsw/camp/turon-gates/", 200);
expect(live.status === 200, "live page untouched");
expect(campRedirectFor("/nowhere/") === "", "unknown path");

if (fails.length) { console.log("FAIL test_camp_redirects: " + fails.length); process.exit(1); }
console.log("OK test_camp_redirects (" + Object.keys(CAMP_REDIRECTS).length + " mapped paths)");
