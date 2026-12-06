// Confirm must merge the new state into the contact's stored `states`, never replace it.
// No network: Resend is a fake fetch. Run: node scripts/test_states_merge.mjs
import { confirmSubscription, mergeStates } from "../functions/api/confirm.js";

const failures = [];
function check(cond, label) {
  if (!cond) failures.push(label);
}

const email = "reader@example.com";
const TOPICS = { vic: "t-vic", nsw: "t-nsw", nt: "t-nt", qld: "t-qld", sa: "t-sa", tas: "t-tas", wa: "t-wa" };
const env = {
  RESEND_API_KEY: "test",
  CONFIRM_SECRET: "test-secret",
  FROM_EMAIL: "CampConditions.au <digest@mail.campconditions.au>",
  SITE_URL: "https://campconditions.au",
  RESEND_SEGMENT_ID: "seg-vic",
  RESEND_SEGMENT_ALL_ID: "seg-all",
  ONE_LIST_MODE: "1",
  RESEND_TOPIC_VIC_ID: TOPICS.vic,
  RESEND_TOPIC_NSW_ID: TOPICS.nsw,
  RESEND_TOPIC_QLD_ID: TOPICS.qld,
  RESEND_TOPIC_SA_ID: TOPICS.sa,
  RESEND_TOPIC_TAS_ID: TOPICS.tas,
  RESEND_TOPIC_WA_ID: TOPICS.wa,
  RESEND_TOPIC_NT_ID: TOPICS.nt,
  SIGNUP_OPEN_WA: "1",
  SIGNUP_OPEN_SA: "1",
  SIGNUP_OPEN_TAS: "1",
};

// existing: null for a new contact (POST /contacts succeeds), else
// { property, opted: [slugs], propertyShape: "string" | "object" | "none" } for a 409 contact.
function fakeResend(existing, opts = {}) {
  const calls = [];
  let getCount = 0;
  const fetch = async (url, init = {}) => {
    const call = { url: String(url), method: init.method || "GET", body: init.body };
    calls.push(call);
    const u = call.url.replace("https://api.resend.com", "");
    if (call.method === "POST" && u === "/contacts") {
      return existing ? new Response("{}", { status: 409 }) : new Response(JSON.stringify({ id: "c1" }), { status: 201 });
    }
    if (call.method === "GET" && u.includes("/topics")) {
      if (opts.topicsFail) return new Response("{}", { status: 500 });
      const rows = Object.entries(TOPICS).map(([slug, id]) => ({ id, name: slug, subscription: (existing.opted || []).includes(slug) ? "opt_in" : "opt_out" }));
      return new Response(JSON.stringify({ object: "list", data: rows, has_more: false }), { status: 200 });
    }
    if (call.method === "GET" && u.startsWith("/contacts/")) {
      getCount += 1;
      if (opts.getStatuses && opts.getStatuses.length) {
        const status = opts.getStatuses.shift();
        if (status !== 200) return new Response("{}", { status });
      }
      if (opts.getAlways) return new Response("{}", { status: opts.getAlways });
      const props = {};
      if (existing.propertyShape === "object") props.states = { type: "string", value: existing.property };
      else if (existing.propertyShape !== "none") props.states = existing.property;
      return new Response(JSON.stringify({ id: "c1", email, properties: props }), { status: 200 });
    }
    return new Response("{}", { status: 200 });
  };
  return { calls, fetch, getCount: () => getCount };
}

function storedStates(calls) {
  const patch = calls.filter((call) => call.method === "PATCH" && call.body && call.body.includes('"states"'));
  if (!patch.length) return null;
  return JSON.parse(patch[patch.length - 1].body).properties.states;
}

async function confirm(existing, want, opts) {
  const fake = fakeResend(existing, opts);
  const result = await confirmSubscription(env, email, fake.fetch, want, true);
  return { result, calls: fake.calls, stored: storedStates(fake.calls), gets: fake.getCount() };
}

// Pure merge: dedupe, stable order, nothing removed.
check(mergeStates(["vic", "nsw"], ["wa"]).join(",") === "vic,nsw,wa", "merge: vic,nsw + wa");
check(mergeStates("wa", ["vic"]).join(",") === "vic,wa", "merge: order is the fixed state order, not arrival order");
check(mergeStates("vic,nsw,wa", "wa").join(",") === "vic,nsw,wa", "merge: duplicate state stays once");
check(mergeStates(" VIC , nsw ,,wa ").join(",") === "vic,nsw,wa", "merge: case, spaces and blanks");
check(mergeStates("vic,legacyx", "wa").join(",") === "vic,wa,legacyx", "merge: an unknown slug is kept, after the known ones");
check(mergeStates(undefined, null, "").length === 0, "merge: nothing in, nothing out");

// 1. Existing [vic,nsw] + new wa -> [vic,nsw,wa].
{
  const r = await confirm({ property: "vic,nsw", opted: ["vic", "nsw"] }, ["wa"]);
  check(r.result.ok, "existing + wa: confirms");
  check(r.stored === "vic,nsw,wa", "existing vic,nsw + wa stores vic,nsw,wa (got " + r.stored + ")");
}

// 2. New contact: exactly the chosen states, no lookup.
{
  const r = await confirm(null, ["wa"]);
  check(r.result.ok, "new contact: confirms");
  check(r.stored === "wa", "new contact stores wa (got " + r.stored + ")");
  check(r.gets === 0, "new contact makes no lookup");
  const r2 = await confirm(null, ["nsw", "vic"]);
  check(r2.stored === "vic,nsw", "new contact with two states is stored in fixed order (got " + r2.stored + ")");
}

// 3. Duplicate state: no change.
{
  const r = await confirm({ property: "vic,nsw,wa", opted: ["vic", "nsw", "wa"] }, ["wa"]);
  check(r.stored === "vic,nsw,wa", "duplicate wa stays vic,nsw,wa (got " + r.stored + ")");
}

// 4. Legacy contact: no states property at all, opted in to Victoria. Topics supply the history.
{
  const r = await confirm({ propertyShape: "none", opted: ["vic"] }, ["wa"]);
  check(r.stored === "vic,wa", "no property, vic topic + wa stores vic,wa (got " + r.stored + ")");
}

// 5. Property is behind the topics (the state found in Resend on 6 Dec): topics still count.
{
  const r = await confirm({ property: "qld", opted: ["vic", "nsw", "qld"] }, ["wa"]);
  check(r.stored === "vic,nsw,qld,wa", "property qld, topics vic,nsw,qld + wa stores vic,nsw,qld,wa (got " + r.stored + ")");
}

// 6. Property object shape {type,value} and a closed state (nt is off here) is not dropped.
{
  const r = await confirm({ propertyShape: "object", property: "vic,nt", opted: ["vic"] }, ["wa"]);
  check(r.stored === "vic,nt,wa", "closed nt is kept when adding wa (got " + r.stored + ")");
}

// 7. Rate limit on the lookup: retried, then merged. Not treated as "no states".
{
  const r = await confirm({ property: "vic,nsw", opted: ["vic", "nsw"] }, ["wa"], { getStatuses: [429] });
  check(r.stored === "vic,nsw,wa", "a 429 on the lookup is retried and still merges (got " + r.stored + ")");
}

// 8. Lookup that keeps failing: do not write a states property built from the new choice alone.
{
  const r = await confirm({ property: "vic,nsw", opted: ["vic", "nsw"] }, ["wa"], { getAlways: 503 });
  check(r.result.ok, "failed lookup still confirms the signup");
  check(r.stored === null, "failed lookup writes no states property (got " + r.stored + ")");
  const topicPatch = r.calls.find((call) => call.method === "PATCH" && call.url.endsWith("/topics"));
  check(topicPatch && JSON.parse(topicPatch.body).some((row) => row.id === TOPICS.wa && row.subscription === "opt_in"), "failed lookup still opts in to the new topic");
}

// 9. Topic list unavailable: the stored property is still kept and extended.
{
  const r = await confirm({ property: "vic,nsw", opted: ["vic", "nsw"] }, ["wa"], { topicsFail: true });
  check(r.stored === "vic,nsw,wa", "topic list failure still keeps the stored property (got " + r.stored + ")");
}

// 10. Subscribing never opts out of anything.
{
  const r = await confirm({ property: "vic,nsw", opted: ["vic", "nsw"] }, ["wa"]);
  check(r.calls.every((call) => !String(call.body || "").includes("opt_out")), "no opt_out is ever sent");
}

if (failures.length) {
  for (const label of failures) console.error("FAIL: " + label);
  process.exit(1);
}
console.log("states merge checks passed");
