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

// existing: null for a new contact, else
// { property, opted: [slugs], propertyShape: "string" | "object" | "none" } for an existing one.
// Resend's POST /contacts is an upsert: for an existing email it answers 201 with the existing id,
// not 409 (seen in the Resend API log on 6 Dec 2026). That is the default here. opts.create409 keeps
// the older 409 answer so both shapes stay covered. The properties in a create body are never applied
// by the fake, as with Resend: only the PATCH writes `states`.
function fakeResend(existing, opts = {}) {
  const calls = [];
  let getCount = 0;
  const fetch = async (url, init = {}) => {
    const call = { url: String(url), method: init.method || "GET", body: init.body };
    calls.push(call);
    const u = call.url.replace("https://api.resend.com", "");
    if (call.method === "POST" && u === "/contacts") {
      if (opts.create422First && !calls.some((c) => c !== call && c.method === "POST" && c.url.endsWith("/contacts"))) {
        return new Response(JSON.stringify({ name: "validation_error", message: "One or more properties do not exist" }), { status: 422 });
      }
      if (existing && opts.create409) return new Response("{}", { status: 409 });
      return new Response(JSON.stringify({ id: "c1", object: "contact" }), { status: 201 });
    }
    if (call.method === "PATCH" && opts.patch429 && u === "/contacts/" + encodeURIComponent(email) && String(call.body || "").includes('"states"') && opts.patch429.n-- > 0) {
      return new Response("{}", { status: 429 });
    }
    if (call.method === "GET" && u.includes("/topics")) {
      if (!existing) return new Response("{}", { status: 404 });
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
      if (!existing) return new Response(JSON.stringify({ name: "not_found" }), { status: 404 });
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
  const result = await confirmSubscription((opts && opts.env) || env, email, fake.fetch, want, true);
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

// 2. New contact: the lookup is a 404, so exactly the chosen states are stored.
{
  const r = await confirm(null, ["wa"]);
  check(r.result.ok, "new contact: confirms");
  check(r.stored === "wa", "new contact stores wa (got " + r.stored + ")");
  check(r.gets === 1, "new contact reads the contact once (404) and does not list topics (gets " + r.gets + ")");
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

// 11. Create returns 201 (an upsert) for an existing contact, the live Resend behaviour of 6 Dec 2026:
// the seed contact held nsw,nt,qld,sa,tas,wa with all seven topics opted in, and a VIC-only confirm
// must end with every state. Same with the property behind the topics, and with a 409 create.
for (const mode of [{}, { create409: true }]) {
  const tag = mode.create409 ? " (create 409)" : " (create 201 upsert)";
  const seed = { property: "nsw,nt,qld,sa,tas,wa", opted: ["vic", "nsw", "nt", "qld", "sa", "tas", "wa"] };
  let r = await confirm(seed, ["vic"], mode);
  check(r.result.ok, "seed + vic confirms" + tag);
  check(r.stored === "vic,nsw,nt,qld,sa,tas,wa", "seed nsw,nt,qld,sa,tas,wa + vic stores all seven (got " + r.stored + ")" + tag);
  r = await confirm({ property: "vic", opted: ["vic", "nsw", "qld", "sa", "tas", "wa"] }, ["nsw", "nt", "qld", "sa", "tas", "wa"], { ...mode, env: { ...env, SIGNUP_OPEN_NT: "1" } });
  check(r.stored === "vic,nsw,nt,qld,sa,tas,wa", "vic kept when the six others are chosen (got " + r.stored + ")" + tag);
  r = await confirm({ property: "vic,nsw", opted: ["vic", "nsw"] }, ["wa"], mode);
  check(r.stored === "vic,nsw,wa", "vic,nsw + wa" + tag + " (got " + r.stored + ")");
  r = await confirm({ propertyShape: "none", opted: ["vic", "nsw", "qld"] }, ["wa"], mode);
  check(r.stored === "vic,nsw,qld,wa", "restored contact: no property, topics vic,nsw,qld + wa (got " + r.stored + ")" + tag);
  r = await confirm({ property: "vic,nsw", opted: ["vic", "nsw"] }, ["wa"], { ...mode, getAlways: 503 });
  check(r.stored === null && r.result.ok, "failed lookup writes no states, signup still ok" + tag);
}

// 12. No create body ever carries `states`, so the upsert cannot overwrite it with the new value.
{
  for (const existing of [null, { property: "vic,nsw", opted: ["vic", "nsw"] }]) {
    for (const mode of [{}, { create422First: true }]) {
      const r = await confirm(existing, ["wa"], mode);
      const creates = r.calls.filter((call) => call.method === "POST" && call.url.endsWith("/contacts"));
      check(creates.length >= 1, "a create call is made");
      check(creates.every((call) => !String(call.body || "").includes("states")), "create body has no states property" + (existing ? " (existing)" : " (new)"));
      if (mode.create422First) check(creates.length === 2, "422 on the first create is retried once (got " + creates.length + ")");
    }
  }
}

// 13. Per-confirm call count, so the extra reads stay inside Resend's rate limit. The first create
// is a 422 in production (the unsubscribe_token property does not exist), so that case is counted too.
{
  const wa = await confirm({ property: "vic,nsw", opted: ["vic", "nsw"] }, ["wa"], { create422First: true });
  const nsw = await confirm({ property: "vic", opted: ["vic"] }, ["nsw"], { create422First: true });
  const fresh = await confirm(null, ["wa"], { create422First: true });
  console.log("calls per confirm: existing+wa " + wa.calls.length + ", existing+nsw " + nsw.calls.length + ", new+wa " + fresh.calls.length);
  check(wa.calls.length <= 8 && nsw.calls.length <= 8 && fresh.calls.length <= 8, "a confirm makes at most 8 Resend calls");
  const reads = (r) => r.calls.filter((call) => call.method === "GET").length;
  check(reads(wa) === 2 && reads(fresh) === 1, "reads: 2 for an existing contact (contact, topics), 1 for a new one (got " + reads(wa) + " and " + reads(fresh) + ")");
}

// 14. A 429 on the states write is retried, and the retry carries the same merged value.
{
  const r = await confirm({ property: "vic,nsw", opted: ["vic", "nsw"] }, ["wa"], { patch429: { n: 1 } });
  const writes = r.calls.filter((call) => call.method === "PATCH" && String(call.body || "").includes('"states"'));
  check(writes.length === 2 && writes.every((call) => JSON.parse(call.body).properties.states === "vic,nsw,wa"), "states write retried after a 429 with the same value (writes " + writes.length + ")");
}

// 15. Topic list failed and there is no stored property: skip the write, do not store the new choice alone.
{
  const r = await confirm({ propertyShape: "none", opted: ["vic"] }, ["wa"], { topicsFail: true });
  check(r.result.ok && r.stored === null, "no property and no topic list: no states write (got " + r.stored + ")");
}

if (failures.length) {
  for (const label of failures) console.error("FAIL: " + label);
  process.exit(1);
}
console.log("states merge checks passed");
